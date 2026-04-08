"""
Central configuration: paths, defaults, and constants.
"""
from pathlib import Path

# --- Paths ---
APP_DIR = Path.home() / ".autosubtitle"
CHECKPOINT_DIR = APP_DIR / "checkpoints"
MODELS_DIR = APP_DIR / "models"
LOG_DIR = APP_DIR / "logs"

for _d in (APP_DIR, CHECKPOINT_DIR, MODELS_DIR, LOG_DIR):
    _d.mkdir(parents=True, exist_ok=True)

DB_PATH = APP_DIR / "jobs.db"

# --- Whisper ---
SUPPORTED_WHISPER_MODELS = ["tiny", "base", "small", "medium", "large-v3"]
DEFAULT_WHISPER_MODEL = "large-v3"
SUPPORTED_LANGUAGES = {"ja": "Japanese", "es": "Spanish", "en": "English"}

# --- Translation ---
TRANSLATION_TARGET_LANG = "Simplified Chinese"
TRANSLATION_BATCH_SIZE = 50   # subtitle segments per API call

SUPPORTED_PROVIDERS = ["claude", "deepseek", "openrouter", "offline"]
DEFAULT_PROVIDER = "claude"

ANTHROPIC_MODEL = "claude-opus-4-6"

DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-chat"

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
OPENROUTER_MODEL = "openai/gpt-4o-mini"  # default
OPENROUTER_MODELS = [
    "openai/gpt-4o-mini",
    "openai/gpt-4o",
    "anthropic/claude-haiku-4-5",
    "anthropic/claude-sonnet-4-5",
    "google/gemini-2.0-flash-001",
    "google/gemini-2.5-pro-preview-03-25",
    "meta-llama/llama-3.3-70b-instruct",
    "deepseek/deepseek-chat",
    "mistralai/mistral-large",
    "qwen/qwen-2.5-72b-instruct",
]

# --- Subtitle ---
DEFAULT_FONT = "Noto Sans SC"
DEFAULT_FONT_SIZE = 24
DEFAULT_FONT_COLOR = "white"
DEFAULT_SUBTITLE_POSITION = "bottom"  # "bottom" | "top"

# --- Processing ---
AUDIO_CHUNK_MINUTES = 30   # split audio into N-minute chunks for VAD/Whisper
VAD_FILTER = True
