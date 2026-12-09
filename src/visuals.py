"""Step 3: Claude draws every illustration as an animated SVG (code generation).

Each SVG carries its own CSS @keyframes animations. The renderer pauses and seeks those
animations frame by frame, so the motion is smooth and identical on every render.
"""
import re
import xml.etree.ElementTree as ET

import config

SYSTEM = """You are an expert motion illustrator who hand-writes SVG code. You draw clean,
modern flat-vector spot illustrations (think Kurzgesagt / editorial explainer style) that are
animated with CSS. Your SVGs are embedded in an animated explainer video.

HARD RULES (the renderer rejects SVGs that break them):
1. Root element exactly: <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 800">.
   No width/height attributes.
2. Transparent background. Keep the subject centered inside roughly x 60-740, y 60-740.
   A soft backdrop shape behind the subject (circle/blob at low opacity) is encouraged.
3. Allowed: path, circle, ellipse, rect, polygon, polyline, line, g, defs, linearGradient,
   radialGradient, stop, clipPath, mask, use, style, and at most ONE filter (feGaussianBlur
   for a glow). NOT allowed: script, image, text, tspan, foreignObject, <animate>/<set>/
   <animateTransform> (SMIL), external URLs, event attributes, @import, CSS variables.
4. Animate ONLY with CSS inside one <style> element: @keyframes + the animation property.
   Animate 2-6 elements, infinite, durations 2s-9s, ease-in-out, subtle and loopable
   (float a few px, sway, slow rotate, twinkle opacity, pulse scale 1->1.06, waves,
   stroke-dashoffset drawing). For rotate/scale always set
   transform-box: fill-box; transform-origin: center; on that element.
   Use animation-delay to desync similar elements.
5. Absolutely no letters, words or numbers drawn in the picture.
6. Keep each SVG under 9000 characters. Use paths with rounded joins, 3-6 depth layers,
   highlights and shadow shapes (low-opacity darker shapes) for depth. Avoid tiny details.
7. Use the given palette as the base; you may add tints/shades and 1-2 complementary colors.
   The video background is dark, so make the subject bright and readable against it.
8. Make the subject instantly recognisable at small size (thumbnail test).

OUTPUT FORMAT: for each illustration write a line "=== <id> ===" and then its full SVG code.
Nothing else (no explanations, no markdown fences)."""

PROMPT = """Palette: background {bg1}/{bg2}, accent {accent}, second accent {accent2},
light {text}. Niche: {niche}. Video topic: {topic}.

Draw these illustrations:
{items}"""

_BAD_TAGS = r"script|image|text|tspan|foreignObject|animate|animateTransform|animateMotion|set|iframe|video|audio"


def sanitize(svg):
    """Remove anything unsafe or non-deterministic, then check it parses as XML."""
    s = svg.strip()
    s = s[s.find("<svg"):] if "<svg" in s else s
    s = s[: s.rfind("</svg>") + 6] if "</svg>" in s else s
    s = re.sub(rf"<({_BAD_TAGS})\b[^>]*/>", "", s, flags=re.I)
    s = re.sub(rf"<({_BAD_TAGS})\b.*?</\1\s*>", "", s, flags=re.I | re.S)
    s = re.sub(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", "", s, flags=re.I)
    s = re.sub(r"(href\s*=\s*[\"'])(?!#)[^\"']*([\"'])", r"\1#\2", s, flags=re.I)
    s = re.sub(r"@import[^;]*;", "", s)
    s = re.sub(r"url\((?!\s*['\"]?#)[^)]*\)", "none", s)
    # Root: force the viewBox, drop fixed sizes
    m = re.match(r"<svg\b[^>]*>", s)
    if not m:
        raise ValueError("no <svg> root")
    root = m.group(0)
    new_root = re.sub(r'\s(width|height)\s*=\s*"[^"]*"', "", root)
    if "viewBox" not in new_root:
        new_root = new_root.replace("<svg", '<svg viewBox="0 0 800 800"', 1)
    if "xmlns=" not in new_root:
        new_root = new_root.replace("<svg", '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    s = new_root + s[len(root):]
    ET.fromstring(s)  # raises if broken
    if s.count("<") < 8:
        raise ValueError("svg too simple")
    return s


def fallback_svg(theme, seed=0):
    """Abstract animated orbit art, used only if Claude's SVG fails twice."""
    a, b, t = theme["accent"], theme["accent2"], theme["text"]
    r = 120 + (seed % 3) * 25
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 800">
<style>.o{{transform-box:fill-box;transform-origin:center;animation:sp 14s linear infinite}}
.o2{{animation-duration:9s;animation-direction:reverse}}.c{{transform-box:fill-box;
transform-origin:center;animation:pu 4s ease-in-out infinite}}
@keyframes sp{{to{{transform:rotate(360deg)}}}}@keyframes pu{{50%{{transform:scale(1.07)}}}}</style>
<circle cx="400" cy="400" r="330" fill="{a}" opacity=".08"/>
<g class="o"><circle cx="400" cy="400" r="{r + 140}" fill="none" stroke="{a}" stroke-width="3"
 stroke-dasharray="6 18" opacity=".6"/><circle cx="{400 + r + 140}" cy="400" r="18" fill="{b}"/></g>
<g class="o o2"><circle cx="400" cy="400" r="{r + 70}" fill="none" stroke="{b}" stroke-width="2"
 opacity=".5"/><circle cx="400" cy="{400 - r - 70}" r="12" fill="{t}"/></g>
<circle class="c" cx="400" cy="400" r="{r}" fill="{a}"/>
<circle cx="{400 - r * 0.3:.0f}" cy="{400 - r * 0.3:.0f}" r="{r * 0.35:.0f}" fill="{t}" opacity=".25"/>
</svg>"""


def _parse(text, ids):
    out = {}
    for m in re.finditer(r"===\s*([\w-]+)\s*===\s*(.*?)(?====|\Z)", text, re.S):
        if m.group(1) in ids:
            out[m.group(1)] = m.group(2)
    if not out and len(ids) == 1 and "<svg" in text:
        out[ids[0]] = text
    return out


def make_art(llm, items, theme, niche_name, topic, feedback=None):
    """items: [{id, description}] -> {id: svg}. Never fails: broken art gets a fallback."""
    feedback = feedback or {}
    out = {}

    def draw(batch, label):
        lines = []
        for it in batch:
            line = f'- id "{it["id"]}": {it["description"]}'
            if it["id"] in feedback:
                line += f"\n  (A previous version had this problem, fix it: {feedback[it['id']]})"
            lines.append(line)
        ids = [it["id"] for it in batch]

        def check(text):
            got = _parse(text, ids)
            good = {}
            for i in ids:
                try:
                    good[i] = sanitize(got[i])
                except Exception as e:  # noqa: BLE001
                    print(f"    [art] {i} rejected ({str(e)[:80]})")
            if not good:
                raise ValueError("no usable SVG in reply")
            return good
        prompt = PROMPT.format(niche=niche_name, topic=topic, items="\n".join(lines), **theme)
        try:
            return llm.text(label, SYSTEM, prompt, max_tokens=4000 * len(batch) + 2000, check=check)
        except Exception as e:  # noqa: BLE001
            print(f"  [art] {label} failed everywhere: {str(e)[:120]}")
            return {}

    for i in range(0, len(items), config.ART_PER_CALL):
        batch = items[i:i + config.ART_PER_CALL]
        out.update(draw(batch, "art " + ",".join(x["id"] for x in batch)))
    missing = [it for it in items if it["id"] not in out]
    for it in missing:                       # second chance, one at a time
        out.update(draw([it], f"art {it['id']} (retry)"))
    for n, it in enumerate(items):
        if it["id"] not in out:
            print(f"  [art] {it['id']}: using fallback art")
            out[it["id"]] = fallback_svg(theme, n)
    return out
