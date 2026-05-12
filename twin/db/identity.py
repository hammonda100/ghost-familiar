"""Identity/personality graph stored in identity.json."""

import json
from datetime import datetime, timezone
from pathlib import Path

from twin.config import get_identity_path, load_config

DEFAULT_IDENTITY = {
    "version": 1,
    "bootstrapped_at": None,
    "traits": {
        "visual_vs_textual": 0.5,
        "calm_vs_restless": 0.5,
        "depth_vs_breadth": 0.5,
        "methodical_vs_exploratory": 0.5,
        "abstract_vs_concrete": 0.5,
        "solitary_vs_collaborative": 0.5,
    },
    "visual_form": "breathing_glyph",
    "visual_params": {
        "speed": 0.5,
        "density": 0.5,
        "color_temperature": 0.5,
        "complexity": 0.5,
    },
    "top_concepts": [],
    "confidence": 0.0,
}


def load_identity() -> dict:
    path = get_identity_path()
    if path.exists():
        with open(path) as f:
            return json.load(f)
    return dict(DEFAULT_IDENTITY)


def save_identity(identity: dict) -> None:
    path = get_identity_path()
    identity["bootstrapped_at"] = datetime.now(timezone.utc).isoformat()
    with open(path, "w") as f:
        json.dump(identity, f, indent=2)


def set_default_identity() -> None:
    """Write default identity if none exists."""
    identity = load_identity()
    if identity["bootstrapped_at"] is None:
        save_identity(dict(DEFAULT_IDENTITY))