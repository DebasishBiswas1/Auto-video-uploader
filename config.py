"""All settings in one place. Most can be overridden with environment variables."""
import os
from pathlib import Path

ROOT = Path(__file__).parent
OUT_DIR = ROOT / "out"
MODELS_DIR = ROOT / "models"
FONTS_DIR = ROOT / "fonts"
HISTORY_FILE = ROOT / "history.json"


def _env(name, default):
    return os.environ.get(name) or default   # empty GitHub variables count as "not set"


# ---------------------------------------------------------------- Free AI models
GEMINI_API_KEY = _env("GEMINI_API_KEY", "")          # aistudio.google.com  (main)
GROQ_API_KEY = _env("GROQ_API_KEY", "")              # console.groq.com     (backup 1)
OPENROUTER_API_KEY = _env("OPENROUTER_API_KEY", "")  # openrouter.ai        (backup 2)
GITHUB_TOKEN = _env("GITHUB_TOKEN", "")              # automatic inside GitHub Actions (backup 3)

# Tried in this order; a model that hits its free limit is skipped for the rest of the run.
# Override with the LLM_CHAIN variable (comma separated "provider:model").
LLM_CHAIN = [m.strip() for m in _env("LLM_CHAIN", ",".join([
    "gemini:gemini-3.8-flash",
    "gemini:gemini-3.6-flash",
    "gemini:gemini-flash-latest",
    "gemini:gemini-3.5-flash-lite",
    "gemini:gemini-3.1-flash-lite",
    "groq:openai/gpt-oss-120b",
    "groq:qwen/qwen3.8-27b",
    "groq:openai/gpt-oss-20b",
    "openrouter:openrouter/free",
    "github:openai/gpt-4.1",
    "github:openai/gpt-4o-mini",
])).split(",") if m.strip()]

ART_PER_CALL = 2                 # SVG illustrations per request (small = fits free limits)

# --------------------------------------------------------------- Channel
CHANNEL_NAME = _env("CHANNEL_NAME", "Curiosity Facts")
PRIVACY = _env("PRIVACY", "public")              # public | unlisted | private
LONG_TARGET_WORDS = (700, 780)                   # ~5 minutes of narration
SHORT_TARGET_WORDS = (80, 100)                   # ~30-40 seconds

# --------------------------------------------------------------- Video
LONG_SIZE = (1920, 1080)
SHORT_SIZE = (1080, 1920)
LONG_FPS = int(_env("LONG_FPS", "24"))
SHORT_FPS = int(_env("SHORT_FPS", "30"))
RENDER_WORKERS = int(_env("RENDER_WORKERS", "4"))  # browsers in total; long+short render at the same time
CHROME_PATH = _env("CHROME_PATH", "")              # empty = Playwright's own Chromium

# --------------------------------------------------------------- Voice (Kokoro, free, runs locally)
KOKORO_MODEL = MODELS_DIR / "kokoro-v1.0.onnx"
KOKORO_VOICES = MODELS_DIR / "voices-v1.0.bin"
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
LONG_SPEED = 1.0
SHORT_SPEED = 1.08
SCENE_GAP = 0.25                 # seconds of silence between scenes

# --------------------------------------------------------------- YouTube
YT_CLIENT_ID = _env("YT_CLIENT_ID", "")
YT_CLIENT_SECRET = _env("YT_CLIENT_SECRET", "")
YT_REFRESH_TOKEN = _env("YT_REFRESH_TOKEN", "")
