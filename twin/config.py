"""Configuration loader/writer for ~/.twin/config.json."""

import json
import os
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("TWIN_DIR", Path.home() / ".twin"))
CONFIG_PATH = CONFIG_DIR / "config.json"

DEFAULT_CONFIG = {
    "vault_path": None,
    "llm": {
        "provider": "ollama",
        "model": "llama3",
        "api_key": None,
        "base_url": "http://localhost:11434",
    },
    "screen_observation": False,
    "setup_complete": False,
    "port": 7842,
}


def ensure_config_dir() -> Path:
    """Create ~/.twin/ if it doesn't exist."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    return CONFIG_DIR


def load_config() -> dict:
    """Load config from disk, merging with defaults."""
    ensure_config_dir()
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r") as f:
            stored = json.load(f)
    else:
        stored = {}

    # Deep merge defaults with stored
    config = dict(DEFAULT_CONFIG)
    for key, value in stored.items():
        if isinstance(value, dict) and isinstance(config.get(key), dict):
            merged = dict(config[key])
            merged.update(value)
            config[key] = merged
        else:
            config[key] = value
    return config


def save_config(config: dict) -> None:
    """Write config to disk."""
    ensure_config_dir()
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=2)


def get_db_path() -> Path:
    ensure_config_dir()
    return CONFIG_DIR / "events.db"


def get_chroma_path() -> Path:
    ensure_config_dir()
    return CONFIG_DIR / "chroma"


def get_identity_path() -> Path:
    ensure_config_dir()
    return CONFIG_DIR / "identity.json"