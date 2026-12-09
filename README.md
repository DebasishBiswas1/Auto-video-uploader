# Auto Build Video: free daily YouTube videos

Every day this makes **two animated videos on the same topic**, renders them **at the same time**, and uploads them **at the same time**:

| Video | Format | Length |
|---|---|---|
| Long | 1920×1080, 24 fps, chapters, thumbnail, sources in the description | ~5 min |
| Short | 1080×1920, 30 fps, big captions, progress bar | 30–40 s |

After both uploads finish, their descriptions are updated so the long video links to the Short and the Short links to the long video.

Niches rotate daily, so each one comes back every 10 days: space, deep ocean, ancient civilizations, human body, psychology, earth & weather, dinosaurs, philosophy/stoicism, personal finance, mythology.

## Cost: ₹0

| Part | Tool | Cost |
|---|---|---|
| Research, scripts, SVG art, visual check | **Gemini** free tier first. Backups: **Groq**, **OpenRouter** free models, **GitHub Models** (free OpenAI GPT-4.1 / 4o-mini) | Free |
| Voice | Kokoro (open source, runs on the runner) | Free |
| Music | Generated in code | Free |
| Animation + rendering | Chromium + FFmpeg | Free |
| Daily run | GitHub Actions (about 30–45 min a day) | Free |
| Upload | YouTube Data API | Free |

### How the AI fallback works

```
Gemini 3.8 Flash → 3.6 Flash → flash-latest → 3.5 Flash-Lite → 3.1 Flash-Lite
   → Groq gpt-oss-120b → qwen3.8-27b → gpt-oss-20b
   → OpenRouter (free router)
   → GitHub Models gpt-4.1 → gpt-4o-mini
```
- If a model hits its free limit, the run skips that model for the rest of the day and the next model continues from the same step. Nothing is lost.
- Research uses models that can search the web (Gemini with Google Search, then Groq gpt-oss with browser search). Other models are used only if both of those are out.
- The long script is written **chapter by chapter**, and art is drawn **2 illustrations per request**. This keeps every request small enough for free-tier limits.
- `llm_log.json` in each run's files shows which model did each step and which ones ran out.
- Model names change over time. To use a different list, set the `LLM_CHAIN` variable (comma-separated `provider:model`).

## Setup (one time)

**1. Get the free keys**

| Key | Where | Needed? |
|---|---|---|
| `GEMINI_API_KEY` | aistudio.google.com → Get API key | **Required** |
| `GROQ_API_KEY` | console.groq.com → API Keys | Recommended (backup) |
| `OPENROUTER_API_KEY` | openrouter.ai → Keys | Recommended (backup) |
| GitHub Models | Nothing to do. The workflow uses its own built-in token | Automatic |

None of these need a credit card. **Don't add billing** to the Gemini project, or the free limits stop applying.

**2. Put this folder in a GitHub repo.** On GitHub, use **Add file → Upload files** and drag in everything inside this folder **except `demo`**. Turn on hidden files first so the `.github` folder is included.

**3. Add secrets.** In the repo, go to Settings → Secrets and variables → Actions → New repository secret:
`GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`
(The YouTube values are the same ones you use in Curiosity-Facts. You can also run `python auth_once.py` to get a new token that can also post the pinned comment.)

Optional variables, under the Variables tab: `CHANNEL_NAME` (shown on the videos) and `PRIVACY` (`public` by default).

**4. Test.** Go to Actions → **Daily videos (free AI)** → **Run workflow**, untick **Upload**, then Run. Download both videos from the run page (Artifacts) and watch them.

**5. Go live.** After that it runs every day at about 4:47 PM IST. You can also press **Run workflow** with **Upload** ticked.

## ⚠️ Public uploads need an audited Google API project

YouTube locks videos uploaded through an **unaudited** Google Cloud project to *private*, whatever `PRIVACY` says. To get public uploads:
1. Submit the **YouTube API Services – Audit and Quota Extension Form** for your project.
2. Until it's approved, switch each pair of videos to Public in YouTube Studio by hand.

## Local test (no keys needed)

```
pip install -r requirements.txt
python -m playwright install chromium
python pipeline.py --sample        # renders samples/ into out/
```

## Files

```
pipeline.py            main script (--no-upload --niche X --force --sample --only long|short)
config.py              all settings (AI model chain, sizes, fps, privacy)
auth_once.py           get a YouTube refresh token
history.json           what was published (topics never repeat)
src/llm.py             free AI layer: Gemini → Groq → OpenRouter → GitHub Models
src/niches.py          the 10 niches: colours, voice, topics, accuracy rules
src/research.py        step 1  topic + web-checked facts
src/writer.py          step 2  outline → chapters → Short
src/visuals.py         step 3  animated SVG art (+ safety cleaner and backup art)
src/qa.py              step 5  an AI looks at frames and redraws broken art
src/voice.py, music.py narration, caption timing, background music
src/renderer/          runtime.html (animation engine) + render.py (Chromium → FFmpeg)
src/uploader.py        YouTube upload + cross-linking
samples/               example scripts and art for the offline test
```

## Good to know

- Free models are less reliable than paid ones. On a day when every model is out of quota, the run fails and nothing is uploaded. Press **Run workflow** again later (Gemini's daily limits reset at 1:30 PM IST).
- Watch the first few days' videos. YouTube penalises channels that look mass-produced, so vary topics and add your own touch now and then.
