"""Step 2: write both scripts. The long video is written chapter by chapter so every request
stays small enough for free-tier limits (and so one failure only costs one chapter)."""
import json

import config

TEMPLATES = ["title", "art", "fact", "list", "compare", "timeline", "quote", "myth_fact",
             "chapter", "outro"]
FIELDS = {"heading": "", "subheading": "", "big_value": "", "items": [], "art_id": "", "chapter": ""}

SCENE = {
    "type": "object",
    "properties": {
        "template": {"type": "string", "enum": TEMPLATES},
        "narration": {"type": "string", "minLength": 3},
        "heading": {"type": "string"}, "subheading": {"type": "string"},
        "big_value": {"type": "string"}, "items": {"type": "array", "items": {"type": "string"}},
        "art_id": {"type": "string"},
    },
    "required": ["template", "narration", "heading", "subheading", "big_value", "items", "art_id"],
}
ART = {"type": "object", "properties": {"id": {"type": "string"}, "description": {"type": "string"}},
       "required": ["id", "description"]}

OUTLINE_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"}, "description": {"type": "string"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "thumbnail_text": {"type": "string"}, "pinned_comment": {"type": "string"},
        "art_pool": {"type": "array", "items": ART, "minItems": 6},
        "chapters": {"type": "array", "minItems": 4, "items": {
            "type": "object",
            "properties": {"name": {"type": "string"}, "summary": {"type": "string"},
                           "scenes": {"type": "integer"}},
            "required": ["name", "summary", "scenes"]}},
    },
    "required": ["title", "description", "tags", "thumbnail_text", "pinned_comment", "art_pool",
                 "chapters"],
}
SCENES_SCHEMA = {"type": "object", "properties": {"scenes": {"type": "array", "items": SCENE,
                                                             "minItems": 3}},
                 "required": ["scenes"]}
SHORT_SCHEMA = {
    "type": "object",
    "properties": {"title": {"type": "string"}, "description": {"type": "string"},
                   "tags": {"type": "array", "items": {"type": "string"}},
                   "scenes": {"type": "array", "items": SCENE, "minItems": 5}},
    "required": ["title", "description", "tags", "scenes"],
}

SYSTEM = """You are the head writer of an animated explainer YouTube channel known for
high-retention, accurate, fun videos. You write narration plus on-screen layouts.

SCENE TEMPLATES (fields a template doesn't use must be "" or []):
- title:     heading (hook, max 6 words), subheading (max 8 words), art_id
- art:       art_id (a big illustration), heading (short label, max 5 words)
- fact:      big_value (a number/short stat like "11,000 m" or "93%"), heading (what it
             measures, max 6 words), art_id optional
- list:      heading, items (3-4 items, each max 5 words) - revealed one by one
- compare:   heading, items = [left label, right label] (max 3 words each),
             subheading = verdict, art_id optional
- timeline:  heading, items = 3-5 entries "DATE | event" (event max 5 words)
- quote:     heading = the quote (max 22 words), subheading = "Author, Work"
- myth_fact: items = [myth (max 10 words), fact (max 12 words)]
- chapter:   heading = chapter title (max 5 words), subheading = "Chapter N"
- outro:     heading = comment question (max 8 words), subheading = call to action (max 6 words)
On-screen text ADDS to the narration (key word, number, label); never paste the narration.
Vary templates; never 3 of the same in a row.

STYLE: conversational, vivid, short sentences, talk to "you". Never say "in this video" or
"welcome back". Write numbers the way a narrator says them. Only use the research facts given;
if something is uncertain, say so. Niche accuracy rules: {rules}"""

OUTLINE_PROMPT = """Plan a ~5 minute video for the niche "{name}".

Research:
{research}

Return:
- title: max 60 characters, curiosity-driven, honest (no clickbait lies)
- description: 2 short paragraphs (no hashtags, no links)
- tags: 10-15 search tags
- thumbnail_text: 2-4 punchy words
- pinned_comment: a question that sparks replies
- art_pool: 12-16 illustrations with ids "a1", "a2", ... Each description says what to draw as
  a flat vector spot illustration and which parts gently move (e.g. "a lighthouse on rocks,
  beam sweeping, waves bobbing"). Concrete, drawable subjects, no text in the pictures.
- chapters: exactly 6 entries in order: "Intro" (the hook, 4-5 scenes), then 4 main chapters
  (6-8 scenes each), then "Ending" (answer the hook question + outro, 4-5 scenes).
  summary = what this chapter covers and which facts it uses. The twist lands in chapter 3 or 4.
  scenes = number of scenes in it. Total about 36-40 scenes."""

CHAPTER_PROMPT = """Write the scenes for chapter {n} of 6: "{chapter}".
What it covers: {summary}
Number of scenes: {count}. Narration for this chapter: about {words} words in total
(each scene 14-30 words).
{position}

Whole video plan (for context):
{outline}

Research facts:
{facts}

Narration so far ends with:
{previous}

Illustrations you may use (art_id, each at most 3 times in the whole video, "" for none):
{art}

Return {{"scenes": [...]}}."""

POSITIONS = {
    "first": 'This is the opening. Scene 1 must be a "title" scene with a hook that lands in the '
             "first 5 seconds and asks the hook question. Do NOT answer it yet. No chapter scene.",
    "middle": 'Start with one "chapter" scene (subheading "Chapter {k}"). Include at least one '
              "surprising moment (fact, myth_fact or quote).",
    "last": "Answer the hook question clearly, then the final scene must be an \"outro\" with an "
            "easy comment question and a subscribe call to action. No chapter scene.",
}

SHORT_PROMPT = """Now write the SHORT (vertical, 30-40 seconds) on the same topic. It must work
alone AND make viewers want the full video.

Long video title: {title}
Key facts: {facts}
Illustrations you may reuse (art_id): {art}

Requirements:
- 7-9 scenes, each 8-14 words of narration, {lo}-{hi} words in total.
- Scene 1 hook must land in under 2 seconds (start mid-action, a bold claim or a question).
- Build to the twist; the last scene is an "outro" asking a one-word comment question and
  saying the full story is in the linked video.
- Allowed templates: title, art, fact, list, compare, myth_fact, quote, outro (no chapter).
- title: max 55 characters, ending with " #shorts". tags: 8-12."""


def _norm_scenes(data, art_ids):
    """Fill in fields small models forget, fix unknown templates/art ids."""
    for sc in data.get("scenes", []):
        for k, v in FIELDS.items():
            if sc.get(k) is None:
                sc[k] = v.copy() if isinstance(v, list) else v
        if sc.get("template") not in TEMPLATES:
            sc["template"] = "art" if sc.get("art_id") else "fact"
        if sc["art_id"] not in art_ids:
            sc["art_id"] = ""
        sc["items"] = [str(x) for x in sc["items"] if str(x).strip()][:5]
        for k in ("heading", "subheading", "big_value", "narration"):
            sc[k] = str(sc.get(k) or "")
        if sc["template"] in ("art",) and not sc["art_id"] and art_ids:
            sc["template"] = "title"
    return data


def _words(scenes):
    return sum(len(s["narration"].split()) for s in scenes)


def write_scripts(llm, niche, research):
    system = SYSTEM.format(rules=niche["rules"])
    facts = json.dumps({k: research.get(k) for k in ("topic", "angle", "hook_question", "twist",
                                                      "facts", "caveats")}, ensure_ascii=False)

    def fix_outline(d):
        d.setdefault("pinned_comment", "")
        d.setdefault("thumbnail_text", d.get("title", "")[:24])
        for i, a in enumerate(d.get("art_pool", [])):
            a["id"] = str(a.get("id") or f"a{i + 1}")
        for c in d.get("chapters", []):
            c["scenes"] = max(3, min(9, int(c.get("scenes") or 6)))
            c.setdefault("summary", c.get("name", ""))
        return d

    outline = llm.json("outline", system, OUTLINE_PROMPT.format(name=niche["name"], research=facts),
                       OUTLINE_SCHEMA, fix=fix_outline)
    art_ids = {a["id"] for a in outline["art_pool"]}
    art_list = "\n".join(f'{a["id"]}: {a["description"]}' for a in outline["art_pool"])
    brief = json.dumps({"title": outline["title"],
                        "chapters": [{"name": c["name"], "summary": c["summary"]}
                                     for c in outline["chapters"]]}, ensure_ascii=False)
    chapters = outline["chapters"]
    total_scenes = sum(c["scenes"] for c in chapters)
    target = sum(config.LONG_TARGET_WORDS) / 2

    scenes = []
    for n, ch in enumerate(chapters, 1):
        pos = "first" if n == 1 else "last" if n == len(chapters) else "middle"
        words = round(target * ch["scenes"] / total_scenes)
        prev = " ".join(s["narration"] for s in scenes[-3:]) or "(this is the start)"
        prompt = CHAPTER_PROMPT.format(
            n=n, chapter=ch["name"], summary=ch["summary"], count=ch["scenes"], words=words,
            position=POSITIONS[pos].format(k=n - 1), outline=brief, facts=facts, previous=prev,
            art=art_list)
        part = llm.json(f"chapter {n}", system, prompt, SCENES_SCHEMA,
                        fix=lambda d: _norm_scenes(d, art_ids))
        if _words(part["scenes"]) < words * 0.6:   # too thin: ask once more
            part = llm.json(f"chapter {n} (longer)", system,
                            prompt + f"\n\nIMPORTANT: write about {words} words of narration in total.",
                            SCENES_SCHEMA, fix=lambda d: _norm_scenes(d, art_ids))
        for sc in part["scenes"]:
            sc["chapter"] = "Intro" if pos == "first" else ch["name"]
            if sc["template"] == "chapter" and pos != "middle":
                sc["template"] = "title"
        scenes += part["scenes"]
    if scenes[-1]["template"] != "outro":
        scenes[-1]["template"] = "outro"
        scenes[-1]["heading"] = scenes[-1]["heading"] or outline["pinned_comment"][:60]
        scenes[-1]["subheading"] = scenes[-1]["subheading"] or "Subscribe for more"
    for i, sc in enumerate(scenes, 1):
        sc["id"] = f"L{i:02d}"
    long_plan = {k: outline[k] for k in ("title", "description", "tags", "thumbnail_text",
                                         "pinned_comment", "art_pool")}
    long_plan["scenes"] = scenes

    lo, hi = config.SHORT_TARGET_WORDS
    short_plan = llm.json("short", system, SHORT_PROMPT.format(
        title=outline["title"], facts=facts, art=art_list, lo=lo, hi=hi), SHORT_SCHEMA,
        fix=lambda d: _norm_scenes(d, art_ids))
    for i, sc in enumerate(short_plan["scenes"], 1):
        sc["id"], sc["chapter"] = f"S{i:02d}", ""
        if sc["template"] == "chapter":
            sc["template"] = "title"
    if short_plan["scenes"][-1]["template"] != "outro":
        short_plan["scenes"][-1]["template"] = "outro"
    if "#shorts" not in short_plan["title"].lower():
        short_plan["title"] = short_plan["title"][:52] + " #shorts"
    print(f"  [writer] long: {len(scenes)} scenes, {_words(scenes)} words | "
          f"short: {len(short_plan['scenes'])} scenes, {_words(short_plan['scenes'])} words")
    return long_plan, short_plan
