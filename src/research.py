"""Step 1: pick today's topic and gather facts, checked with web search when the model can."""
import re

SYSTEM = """You are the research lead for an animated explainer YouTube channel. Each day we
publish one ~5 minute video and one 30-40 second Short on the same topic. Choose a topic and
collect facts that are TRUE. Use web search to check them. Prefer primary or official sources
(space agencies, universities, museums, journals, government statistics, encyclopedias).
Never invent facts, numbers, quotes or URLs. If you are not sure about a fact, leave it out."""

PROMPT = """Niche: {name}
Topic ideas: {seeds}
Accuracy rules: {rules}

Topics already covered (do NOT repeat or closely overlap):
{recent}

1. Pick ONE specific topic with a strong curiosity gap that has enough material for a
   5 minute video and a punchy 35 second Short.
2. Collect 12-16 specific, surprising, verified facts (numbers, names, dates).
3. Reply with ONLY this JSON (no other text):
{{"topic": "...", "angle": "the story the video follows",
  "hook_question": "the question the video opens with and answers near the end",
  "twist": "the most surprising fact",
  "facts": [{{"fact": "...", "source": "https://... (the page that confirms it)"}}],
  "caveats": ["anything disputed or uncertain"]}}"""


def research(llm, niche_key, niche, recent_titles):
    recent = "\n".join(f"- {t}" for t in recent_titles[-60:]) or "- (none yet)"
    data = llm.research("research", SYSTEM, PROMPT.format(
        name=niche["name"], seeds=niche["seeds"], rules=niche["rules"], recent=recent))
    if not data.get("topic") or len(data.get("facts", [])) < 5:
        raise ValueError("research returned too few facts")
    seen, sources = set(), []
    for f in data["facts"]:
        url = str(f.get("source", "")).strip()
        if re.match(r"https?://", url) and "grounding-api-redirect" not in url and url not in seen:
            seen.add(url)
            sources.append({"url": url, "title": re.sub(r"^https?://(www\.)?", "", url).split("/")[0]})
    data["sources"] = sources[:8] if data.get("web_checked") else []
    print(f"  [research] topic: {data['topic']} ({len(data['facts'])} facts, "
          f"{'web-checked' if data.get('web_checked') else 'NOT web-checked'})")
    return data
