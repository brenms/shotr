import os
import sys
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

# KIE.ai API
KIE_API_KEY = os.environ.get("KIE_API_KEY", "")
KIE_API_BASE = "https://api.kie.ai"
