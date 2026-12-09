"""Makes today's two videos (5-min long + 30-40 s Short) with FREE AI models and uploads
both at the same time.

    python pipeline.py                  # full run: research -> script -> art -> QA -> render -> upload
    python pipeline.py --no-upload      # everything except uploading
    python pipeline.py --niche ocean    # force a niche
    python pipeline.py --sample         # offline test with samples/ (no API calls, no upload)
    python pipeline.py --force          # run even if today's videos are already uploaded
"""
import argparse
import json
import shutil
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor

import config
from src import music, voice
from src.history import History, today
from src.niches import NICHES
from src.renderer.render import render_stills, render_video


def _ts(sec):
    sec = int(sec)
    return f"{sec // 60}:{sec % 60:02d}"


# ----------------------------------------------------------------------------- building blocks
def make_audio(plan, niche_key, niche, speed, path, short):
    clips = voice.narrate(plan["scenes"], niche["voice"], speed)
    total_guess = sum(len(c) for c in clips) / voice.SR + len(clips) * config.SCENE_GAP + 2
    bed = music.make_music(niche_key, total_guess + 2, volume=0.075 if short else 0.06,
                           energetic=short)
    timings, total = voice.build_track(clips, config.SCENE_GAP, bed, path)
    return timings, total


def render_plan(plan, arts, timings, total, size, fps, niche, short):
    scenes = []
    wpc = 3 if short else 7
    for sc, (start, dur, offset, voiced) in zip(plan["scenes"], timings):
        s = {k: sc[k] for k in ("id", "template", "heading", "subheading", "big_value", "chapter")}
        s["items"] = [x for x in sc["items"] if x.strip()][:5]
        s["art_svg"] = arts.get(sc["art_id"], "") if sc["art_id"] else ""
        s["start"], s["dur"] = start, dur
        caps = voice.captions_for(sc["narration"], voiced, wpc)
        for c in caps:
            c["t0"] += offset
            c["t1"] += offset
        s["captions"] = caps
        scenes.append(s)
    return {"w": size[0], "h": size[1], "fps": fps, "theme": niche["theme"],
            "particles": niche["particles"], "channel": config.CHANNEL_NAME,
            "progress": short, "total": total, "scenes": scenes}


def qa_frames(rplan, plan, art_desc, only=None):
    picks, seen = [], set()
    for sc, rs in zip(plan["scenes"], rplan["scenes"]):
        a = sc["art_id"]
        if a and a in art_desc and a not in seen and (only is None or a in only):
            seen.add(a)
            picks.append((sc["id"], a, rs["start"] + min(rs["dur"] * 0.6, 2.5)))
    if not picks:
        return []
    imgs = render_stills(rplan, [p[2] for p in picks], max_width=768 if rplan["w"] > rplan["h"] else 540)
    return [{"scene_id": s, "art_id": a, "art_description": art_desc[a], "png": img}
            for (s, a, _), img in zip(picks, imgs)]


def thumbnail(long_plan, arts, niche, path):
    hero = next((s["art_id"] for s in long_plan["scenes"] if s["art_id"] in arts), "")
    plan = {"w": 1280, "h": 720, "fps": 30, "theme": niche["theme"], "particles": niche["particles"],
            "channel": "", "progress": False, "total": 5,
            "scenes": [{"id": "T", "template": "title", "heading": long_plan["thumbnail_text"],
                        "subheading": "", "big_value": "", "items": [], "chapter": "",
                        "art_svg": arts.get(hero, ""), "start": 0, "dur": 5, "captions": []}]}
    path.write_bytes(render_stills(plan, [3.0])[0])
    return path


def long_description(plan, rplan, research, niche, short_id=None):
    chapters = [(0.0, "Intro")]
    for sc, rs in zip(plan["scenes"], rplan["scenes"]):
        if sc["template"] == "chapter" and rs["start"] > 10:
            chapters.append((rs["start"], sc["heading"]))
    parts = [plan["description"].strip()]
    if len(chapters) >= 3:
        parts.append("Chapters\n" + "\n".join(f"{_ts(t)} {name}" for t, name in chapters))
    if research.get("sources"):
        parts.append("Sources\n" + "\n".join(f"- {s['title'][:80]}: {s['url']}"
                                            for s in research["sources"][:8]))
    if short_id:
        parts.append(f"Watch the Short: https://youtube.com/shorts/{short_id}")
    if niche["disclaimer"]:
        parts.append(niche["disclaimer"])
    if research.get("sources"):
        parts.append("Script researched and written with AI and checked against the sources above. "
                     "Animation and narration generated automatically.")
    else:
        parts.append("Script written with AI. Animation and narration generated automatically.")
    parts.append(" ".join("#" + t.replace(" ", "") for t in niche["tags"][:3]))
    return "\n\n".join(parts)


def short_description(plan, niche, long_id):
    parts = [plan["description"].strip()]
    if long_id:
        parts.append(f"Full 5-minute video: https://youtu.be/{long_id}")
    if niche["disclaimer"]:
        parts.append(niche["disclaimer"])
    parts.append("#shorts " + " ".join("#" + t.replace(" ", "") for t in niche["tags"][:2]))
    return "\n\n".join(parts)


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--niche", choices=list(NICHES))
    ap.add_argument("--sample", action="store_true", help="offline test using samples/")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", choices=["long", "short"], help="render just one of the two")
    args = ap.parse_args()

    hist = History()
    if hist.done_today() and not (args.force or args.sample or args.no_upload):
        print("Today's videos are already uploaded. Use --force to make another set.")
        return
    niche_key = args.niche or ("space" if args.sample else hist.next_niche())
    niche = NICHES[niche_key]
    work = config.OUT_DIR / f"{today()}_{niche_key}{'_sample' if args.sample else ''}"
    work.mkdir(parents=True, exist_ok=True)
    print(f"[niche] today: {niche['name']}  ->  {work}")

    llm = None
    if args.sample:
        long_plan = json.loads((config.ROOT / "samples/long.json").read_text())
        short_plan = json.loads((config.ROOT / "samples/short.json").read_text())
        research = {"topic": long_plan["title"], "sources": []}
        arts = json.loads((config.ROOT / "samples/art.json").read_text())
        niche_key, niche = long_plan.get("niche", niche_key), NICHES[long_plan.get("niche", niche_key)]
    else:
        from src.llm import LLM
        from src.research import research as do_research
        from src.visuals import make_art
        from src.writer import write_scripts
        llm = LLM()
        print("[1/7] research (web-checked facts)")
        research = do_research(llm, niche_key, niche, hist.recent_titles())
        (work / "research.json").write_text(json.dumps(research, indent=1))
        print("[2/7] scripts (outline, then chapter by chapter, then the Short)")
        long_plan, short_plan = write_scripts(llm, niche, research)
        art_items = long_plan["art_pool"]
        print(f"[3/7] {len(art_items)} animated SVG illustrations")
        arts = make_art(llm, art_items, niche["theme"], niche["name"], research["topic"])
        (work / "art.json").write_text(json.dumps(arts))
    (work / "long_plan.json").write_text(json.dumps(long_plan, indent=1))
    (work / "short_plan.json").write_text(json.dumps(short_plan, indent=1))

    print("[4/7] narration + music")
    lt, ltot = make_audio(long_plan, niche_key, niche, config.LONG_SPEED, work / "long.wav", False)
    st, stot = make_audio(short_plan, niche_key, niche, config.SHORT_SPEED, work / "short.wav", True)
    print(f"  long {_ts(ltot)}  short {stot:.1f}s")

    def plans():
        return (render_plan(long_plan, arts, lt, ltot, config.LONG_SIZE, config.LONG_FPS, niche, False),
                render_plan(short_plan, arts, st, stot, config.SHORT_SIZE, config.SHORT_FPS, niche, True))
    lrp, srp = plans()

    if llm:
        print("[5/7] visual check (an AI looks at a frame of every illustration)")
        from src.qa import review
        art_desc = {a["id"]: a["description"] for a in art_items}
        try:
            frames = qa_frames(lrp, long_plan, art_desc)
            feedback = review(llm, frames)
            if feedback:
                redo = [a for a in art_items if a["id"] in feedback]
                arts.update(make_art(llm, redo, niche["theme"], niche["name"], research["topic"],
                                     feedback=feedback))
                (work / "art.json").write_text(json.dumps(arts))
                lrp, srp = plans()
        except Exception as e:  # noqa: BLE001 - QA is a bonus, never block the video
            print(f"  [qa] skipped: {e}")

    print("[6/7] render the long video and the Short at the same time")
    (work / "long_render.json").write_text(json.dumps(lrp))
    (work / "short_render.json").write_text(json.dumps(srp))
    long_mp4, short_mp4 = work / "long.mp4", work / "short.mp4"
    thumbnail(long_plan, arts, niche, work / "thumbnail.jpg")
    jobs = []
    if args.only != "short":
        jobs.append((lrp, work / "long.wav", long_mp4))
    if args.only != "long":
        jobs.append((srp, work / "short.wav", short_mp4))
    total_w = max(2, config.RENDER_WORKERS)
    if len(jobs) == 2:   # share the CPU by number of frames (the long video gets most)
        lf, sf = lrp["total"] * lrp["fps"], srp["total"] * srp["fps"]
        lw = max(1, min(total_w - 1, round(total_w * lf / (lf + sf))))
        workers = [lw, total_w - lw]
    else:
        workers = [total_w]
    with ThreadPoolExecutor(len(jobs)) as ex:
        futs = [ex.submit(render_video, p, a, o, w) for (p, a, o), w in zip(jobs, workers)]
        for f in futs:
            f.result()

    if llm:
        (work / "llm_log.json").write_text(json.dumps({"dead_models": llm.dead, "calls": llm.log},
                                                      indent=1))

    if args.no_upload or args.sample or args.only:
        print("[7/7] upload skipped. Videos are in", work)
        return

    print(f"[7/7] upload both videos at the same time ({config.PRIVACY})")
    from src.uploader import update_description, upload
    short_title = short_plan["title"] if "#shorts" in short_plan["title"].lower() else short_plan["title"] + " #shorts"
    long_tags, short_tags = long_plan["tags"] + niche["tags"], short_plan["tags"] + niche["tags"]
    with ThreadPoolExecutor(2) as ex:
        fl = ex.submit(upload, long_mp4, long_plan["title"],
                       long_description(long_plan, lrp, research, niche), long_tags,
                       niche["category"], work / "thumbnail.jpg", long_plan.get("pinned_comment"))
        fs = ex.submit(upload, short_mp4, short_title, short_description(short_plan, niche, None),
                       short_tags, niche["category"])
        long_id = short_id = None
        try:
            long_id = fl.result()
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        try:
            short_id = fs.result()
        except Exception:  # noqa: BLE001
            traceback.print_exc()
    # now that both IDs exist, link them to each other
    if long_id and short_id:
        try:
            update_description(long_id, long_plan["title"],
                               long_description(long_plan, lrp, research, niche, short_id),
                               long_tags, niche["category"])
            update_description(short_id, short_title, short_description(short_plan, niche, long_id),
                               short_tags, niche["category"])
            print("  [upload] long video and Short now link to each other")
        except Exception as e:  # noqa: BLE001
            print(f"  [upload] cross-links skipped: {e}")
    if not long_id and not short_id:
        sys.exit("Both uploads failed.")
    hist.add({"niche": niche_key, "topic": research["topic"], "long_title": long_plan["title"],
              "short_title": short_plan["title"], "long_id": long_id, "short_id": short_id})
    shutil.rmtree(work / "frames", ignore_errors=True)
    print("Done.")
    if not (long_id and short_id):
        sys.exit(1)


if __name__ == "__main__":
    main()
