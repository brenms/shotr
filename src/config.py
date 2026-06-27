import os
import sys
import json
from pathlib import Path

# Load .env from project root if it exists
_env_file = Path(__file__).parent.parent / ".env"
if _env_file.exists():
    for line in _env_file.read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip())

# Base directory
APP_NAME = "Shotr"
HOME_DIR = Path.home()
APP_DATA_DIR = HOME_DIR / f".{APP_NAME.lower()}"

# Ensure it exists
APP_DATA_DIR.mkdir(parents=True, exist_ok=True)

# Default save locations
DEFAULT_SCREENSHOT_DIR = HOME_DIR / "Pictures" / "Shotr"
DEFAULT_VIDEO_DIR = HOME_DIR / "Downloads" / "Shotr"

DEFAULT_SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
DEFAULT_VIDEO_DIR.mkdir(parents=True, exist_ok=True)

# Hotkeys
HOTKEY_SCREENSHOT = "ctrl+shift+s"

# Settings
SETTINGS_PATH = APP_DATA_DIR / "settings.json"

DEFAULT_SETTINGS = {
    "provider": "Google Gemini",
    "gemini_api_key": os.environ.get("GEMINI_API_KEY", ""),
    "gemini_model": "gemini-3.1-flash-image",
}

def load_settings():
    if SETTINGS_PATH.exists():
        try:
            with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {**DEFAULT_SETTINGS, **data}
        except Exception:
            pass
    return DEFAULT_SETTINGS.copy()

def save_settings(settings):
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=4)

SETTINGS = load_settings()

GEMINI_API_KEY = SETTINGS["gemini_api_key"]
ACTIVE_PROVIDER = SETTINGS["provider"]
GEMINI_MODEL = SETTINGS["gemini_model"]

def reload_keys():
    global SETTINGS, GEMINI_API_KEY, ACTIVE_PROVIDER, GEMINI_MODEL
    SETTINGS = load_settings()
    GEMINI_API_KEY = SETTINGS["gemini_api_key"]
    ACTIVE_PROVIDER = SETTINGS["provider"]
    GEMINI_MODEL = SETTINGS["gemini_model"]
