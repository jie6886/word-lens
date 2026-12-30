"""Configuration management for Word Lens."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

# When packaged as an .exe (PyInstaller), keep data/ next to the executable
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
CONFIG_PATH = DATA_DIR / "config.json"


@dataclass
class AppConfig:
    provider: str = "free"  # "free" | "gemini" | "openai" | "mdx"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openai_base_url: str = "https://api.deepseek.com/v1"
    openai_api_key: str = ""
    openai_model: str = "deepseek-chat"
    mdx_dir: str = ""
    proxy_url: str = ""  # e.g. "http://127.0.0.1:7890"
    use_proxy_for_free: bool = False
    use_proxy_for_gemini: bool = True
    use_proxy_for_openai: bool = False
    fallback_to_free: bool = True
    always_on_top: bool = True
    clipboard_enabled: bool = True
    clipboard_max_len: int = 120
    timeout_sec: int = 15
    ui_scale: float = 1.0
    content_scale: float = 1.0
    theme_mode: str = "system"  # "system" | "light" | "dark"


def load_config() -> AppConfig:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not CONFIG_PATH.exists():
        cfg = AppConfig()
        save_config(cfg)
        return cfg
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return AppConfig()
    valid = AppConfig()
    for field_name in asdict(valid):
        if field_name in raw:
            setattr(valid, field_name, raw[field_name])
    return valid


def save_config(cfg: AppConfig) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(
        json.dumps(asdict(cfg), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
