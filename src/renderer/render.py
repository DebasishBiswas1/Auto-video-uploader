"""Turns a render plan into an MP4: headless Chromium draws every frame of runtime.html,
frames are piped into FFmpeg, several browsers work in parallel on different time ranges."""
import io
import json
import math
import multiprocessing as mp
import subprocess
from pathlib import Path

import config

RUNTIME = (Path(__file__).parent / "runtime.html").resolve().as_uri()


def _open(p, w, h, plan):
    kw = {"executable_path": config.CHROME_PATH} if config.CHROME_PATH else {}
    browser = p.chromium.launch(args=["--disable-web-security", "--allow-file-access-from-files",
                                      "--force-color-profile=srgb", "--hide-scrollbars"], **kw)
    page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(RUNTIME)
    page.evaluate("""Promise.all(['500','700','800'].map(w => document.fonts.load(w + ' 64px Pop')))
                     .then(() => document.fonts.ready).then(() => true)""")
    page.evaluate("p => init(p)", plan)
    if errors:
        raise RuntimeError("runtime error: " + "; ".join(errors))
    return browser, page


def _segment(args):
    plan, f0, f1, path = args
    from playwright.sync_api import sync_playwright
    w, h, fps = plan["w"], plan["h"], plan["fps"]
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps),
         "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
         "-pix_fmt", "yuv420p", "-r", str(fps), path], stdin=subprocess.PIPE)
    with sync_playwright() as p:
        browser, page = _open(p, w, h, plan)
        for f in range(f0, f1):
            page.evaluate("t => renderAt(t)", f / fps)
            ff.stdin.write(page.screenshot(type="jpeg", quality=90))
            if (f - f0) % (fps * 20) == 0:
                print(f"    frames {f}/{f1}", flush=True)
        browser.close()
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg failed on segment " + path)
    return path


def render_video(plan, audio_path, out_path, workers=None):
    workers = workers or config.RENDER_WORKERS
    out_path = Path(out_path)
    total = math.ceil(plan["total"] * plan["fps"])
    per = math.ceil(total / workers)
    jobs = [(plan, i * per, min(total, (i + 1) * per), str(out_path.with_suffix(f".part{i}.mp4")))
            for i in range(workers) if i * per < total]
    print(f"  [render] {out_path.name}: {total} frames, {len(jobs)} workers")
    if len(jobs) == 1:
        parts = [_segment(jobs[0])]
    else:
        with mp.get_context("spawn").Pool(len(jobs)) as pool:
            parts = pool.map(_segment, jobs)
    lst = out_path.with_suffix(".txt")
    lst.write_text("".join(f"file '{Path(x).resolve().as_posix()}'\n" for x in parts))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-i", str(audio_path), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", str(out_path)], check=True)
    for x in parts:
        Path(x).unlink(missing_ok=True)
    lst.unlink(missing_ok=True)
    return out_path


def render_stills(plan, times, max_width=None, quality=85):
    """Render single frames (for Claude's visual QA and for thumbnails). Returns JPEG bytes."""
    from PIL import Image
    from playwright.sync_api import sync_playwright
    out = []
    with sync_playwright() as p:
        browser, page = _open(p, plan["w"], plan["h"], plan)
        for t in times:
            page.evaluate("t => renderAt(t)", t)
            img = page.screenshot(type="jpeg", quality=95)
            if max_width and plan["w"] > max_width:
                im = Image.open(io.BytesIO(img))
                im = im.resize((max_width, round(im.height * max_width / im.width)), Image.LANCZOS)
                buf = io.BytesIO()
                im.convert("RGB").save(buf, "JPEG", quality=quality)
                img = buf.getvalue()
            out.append(img)
        browser.close()
    return out


if __name__ == "__main__":  # debug: python -m src.renderer.render plan.json audio.wav out.mp4
    import sys
    render_video(json.loads(Path(sys.argv[1]).read_text()), sys.argv[2], sys.argv[3])
