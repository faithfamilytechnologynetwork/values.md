"""The collection's settings, read from `settings.toml` beside this package."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

SETTINGS_FILE = Path(__file__).resolve().parents[1] / "settings.toml"


@dataclass(frozen=True)
class Settings:
    examples: tuple[str, ...]
    licences: tuple[str, ...]
    size_limit_bytes: int


def load(path: Path = SETTINGS_FILE) -> Settings:
    """Reads the settings. A missing or unknown key raises Python's own TypeError, naming it."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    for key, value in data.items():
        if isinstance(value, list):
            data[key] = tuple(value)
    return Settings(**data)
