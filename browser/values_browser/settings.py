"""The collection's settings, read from `settings.toml` beside this package."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

SETTINGS_FILE = Path(__file__).resolve().parents[1] / "settings.toml"

# What was seen when a package with nothing Claude Code reads was installed there.
CLAUDE_CODE_OUTCOMES = ("nothing-to-use", "refused", "not-tried")


@dataclass(frozen=True)
class Settings:
    examples: tuple[str, ...]
    licences: tuple[str, ...]
    size_limit_bytes: int
    repository_url: str
    branch: str
    repository: str
    marketplace_name: str
    marketplace_owner: str
    marketplace_description: str
    chatbot_link: str
    claude_code_single_file: str

    def __post_init__(self) -> None:
        if self.claude_code_single_file not in CLAUDE_CODE_OUTCOMES:
            raise ValueError(
                f"claude_code_single_file is {self.claude_code_single_file!r}, not one of {', '.join(CLAUDE_CODE_OUTCOMES)}"
            )
        for key in ("marketplace_name", "marketplace_owner", "marketplace_description"):
            if not getattr(self, key).strip():
                raise ValueError(f"{key} is empty, and the marketplace file needs it")
        if self.chatbot_link and "{name}" not in self.chatbot_link:
            raise ValueError(f"chatbot_link {self.chatbot_link!r} holds no {{name}} for the package's name")


def load(path: Path = SETTINGS_FILE) -> Settings:
    """Reads the settings. A missing or unknown key raises Python's own TypeError, naming it,
    and a value the program cannot use raises ValueError, naming its key."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    for key, value in data.items():
        if isinstance(value, list):
            data[key] = tuple(value)
    return Settings(**data)
