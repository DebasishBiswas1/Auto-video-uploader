"""Step 5: an AI model that can see images looks at a still frame of every scene (vision) and flags broken art.

Returned feedback goes back to visuals.make_art so only the bad illustrations are redrawn.
"""

SCHEMA = {
    "type": "object",
    "properties": {"problems": {"type": "array", "items": {
        "type": "object",
        "properties": {"scene_id": {"type": "string"}, "art_id": {"type": "string"},
                       "issue": {"type": "string"}},
        "required": ["art_id"]}}},
    "required": ["problems"],
}

SYSTEM = """You are the quality reviewer for an animated explainer channel. You see still
frames from a video and check the ILLUSTRATIONS (the vector drawings). Report a problem only
when an illustration is clearly bad: blank or nearly empty, garbled/overlapping shapes, the
subject is unrecognisable or does not match its description, it is cut off by the frame,
it contains stray text, or it is too dark to see. Ignore small style preferences. Ignore the
text layout and captions (they are generated automatically). Be strict but fair: most frames
should pass."""


def review(llm, frames):
    """frames: [{scene_id, art_id, art_description, png: bytes}] -> {art_id: issue}"""
    frames = [f for f in frames if f["art_id"]]
    feedback = {}
    for i in range(0, len(frames), 8):          # 8 images per request keeps it small
        chunk = frames[i:i + 8]
        lines = [f"Image {n + 1}: scene {f['scene_id']}, illustration {f['art_id']} should show: "
                 f"{f['art_description']}" for n, f in enumerate(chunk)]
        prompt = ("\n".join(lines) + "\n\nList only the clearly broken illustrations "
                  '(empty list if all are fine). Reply {"problems": [...]}.')
        res = llm.json("visual check", SYSTEM, prompt, SCHEMA, max_tokens=3000,
                       images=[f["png"] for f in chunk])
        for p in res["problems"]:
            if p.get("art_id"):
                feedback[p["art_id"]] = p.get("issue", "looks broken")
    if feedback:
        print(f"  [qa] redraw needed: {feedback}")
    else:
        print("  [qa] all illustrations passed")
    return feedback
