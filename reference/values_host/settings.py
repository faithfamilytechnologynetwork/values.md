"""The operator's settings. Each is read from the environment and has the default the
reference implementation's specification gives. A value that cannot be read stops the host."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

# reference/values_host/settings.py: the repository is two folders up.
REPOSITORY = Path(__file__).resolve().parents[2]

SWITCH = {"on": True, "off": False}


class SettingError(Exception):
    """A setting in the environment that cannot be used."""


@dataclass(frozen=True)
class Settings:
    collection: Path = REPOSITORY / "values"
    model: str = "thinkingmachines/Inkling-2-Small"
    declared_models: bool = True
    context_window: int = 65_536
    reply_limit: int = 8_192

    def __post_init__(self) -> None:
        if self.reply_limit >= self.context_window:
            raise SettingError(
                f"REPLY_LIMIT ({self.reply_limit}) must be smaller than CONTEXT_WINDOW ({self.context_window})"
            )

    @classmethod
    def from_environment(cls, environ: Mapping[str, str] = os.environ) -> Settings:
        defaults = cls()
        return cls(
            collection=Path(environ.get("COLLECTION", defaults.collection)),
            model=_text(environ, "MODEL", defaults.model),
            declared_models=_switch(environ, "DECLARED_MODELS", defaults.declared_models),
            context_window=_count(environ, "CONTEXT_WINDOW", defaults.context_window),
            reply_limit=_count(environ, "REPLY_LIMIT", defaults.reply_limit),
        )


def _text(environ: Mapping[str, str], name: str, default: str) -> str:
    value = environ.get(name, default)
    if not value.strip():
        raise SettingError(f"{name} is empty")
    return value


def _switch(environ: Mapping[str, str], name: str, default: bool) -> bool:
    if name not in environ:
        return default
    if environ[name] not in SWITCH:
        raise SettingError(f"{name} must be on or off, not {environ[name]!r}")
    return SWITCH[environ[name]]


def _count(environ: Mapping[str, str], name: str, default: int) -> int:
    if name not in environ:
        return default
    text = environ[name]
    if not text.isascii() or not text.isdigit() or int(text) < 1:
        raise SettingError(f"{name} must be a whole number of at least 1, not {text!r}")
    return int(text)
