"""The operator's settings. Each is read from the environment and has the default the
reference implementation's specification gives. A value that cannot be used stops the host.

Amounts of money are in US dollars, and prices are per million tokens."""

from __future__ import annotations

import dataclasses
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

# reference/values_host/settings.py: the repository is two folders up.
REPOSITORY = Path(__file__).resolve().parents[2]

SWITCH = {"on": True, "off": False}
_COMMIT = re.compile(r"[0-9a-f]{7,40}")


class SettingError(Exception):
    """A setting that cannot be used."""


@dataclass(frozen=True)
class Settings:
    # What the service offers.
    collection: Path = REPOSITORY / "values"
    model: str = "thinkingmachines/Inkling-2-Small"
    declared_models: bool = True
    live_chat: bool = True

    # A pane's requests and a turn.
    context_window: int = 65_536
    reply_limit: int = 8_192
    model_deadline: float = 180.0
    turn_deadline: float = 240.0

    # Tools.
    tool_connect_deadline: float = 30.0
    tool_call_deadline: float = 120.0
    tool_calls_per_turn: int = 8
    tool_calls_per_day: int = 500

    # Spending.
    visitor_daily_limit: Decimal = Decimal("0.50")
    service_daily_limit: Decimal = Decimal("5.00")
    input_price: Decimal = Decimal("0.30")
    cached_input_price: Decimal = Decimal("0.03")
    output_price: Decimal = Decimal("1.00")

    # Limits on use.
    message_limit: int = 4_000
    conversations: int = 50
    conversations_per_visitor: int = 4
    model_requests: int = 16
    idle_minutes: int = 30

    # Where it runs.
    data_directory: Path = REPOSITORY / "reference" / "data"
    host: str = "127.0.0.1"
    port: int = 8_000
    repository_url: str = "https://github.com/faithfamilytechnologynetwork/values.md"
    browser_url: str | None = None
    client_address_header: str | None = None
    commit: str | None = None

    # Who runs the service, as the page names them. No default, and the service does not start
    # without it while live chat is on (`web.application`).
    operator: str | None = None

    def __post_init__(self) -> None:
        if not self.collection.is_dir():
            raise SettingError(f"COLLECTION is not a directory: {self.collection}")
        if self.reply_limit >= self.context_window:
            raise SettingError(
                f"REPLY_LIMIT ({self.reply_limit}) must be smaller than CONTEXT_WINDOW ({self.context_window})"
            )
        if self.model_deadline > self.turn_deadline:
            raise SettingError(
                f"MODEL_DEADLINE ({self.model_deadline}) must not be longer than TURN_DEADLINE ({self.turn_deadline})"
            )
        if self.conversations_per_visitor > self.conversations:
            raise SettingError("CONVERSATIONS_PER_VISITOR must not be more than CONVERSATIONS")
        if not 1 <= self.port <= 65_535:
            raise SettingError(f"PORT must be from 1 to 65535, not {self.port}")
        for name, url in (("REPOSITORY_URL", self.repository_url), ("BROWSER_URL", self.browser_url)):
            if url is not None and not url.startswith("https://"):
                raise SettingError(f"{name} must be an https address, not {url!r}")
        if self.commit is not None and not _COMMIT.fullmatch(self.commit):
            raise SettingError(f"RAILWAY_GIT_COMMIT_SHA is not a commit: {self.commit!r}")

    @classmethod
    def from_environment(cls, environ: Mapping[str, str] = os.environ) -> Settings:
        # The defaults are taken from the fields, not from a Settings built for them, so that a
        # default the environment replaces is never checked.
        read = _Reader(environ, {field.name: field.default for field in dataclasses.fields(cls)})
        return cls(
            collection=read.path("COLLECTION", "collection"),
            model=read.text("MODEL", "model"),
            declared_models=read.switch("DECLARED_MODELS", "declared_models"),
            live_chat=read.switch("LIVE_CHAT", "live_chat"),
            context_window=read.count("CONTEXT_WINDOW", "context_window"),
            reply_limit=read.count("REPLY_LIMIT", "reply_limit"),
            model_deadline=read.seconds("MODEL_DEADLINE", "model_deadline"),
            turn_deadline=read.seconds("TURN_DEADLINE", "turn_deadline"),
            tool_connect_deadline=read.seconds("TOOL_CONNECT_DEADLINE", "tool_connect_deadline"),
            tool_call_deadline=read.seconds("TOOL_CALL_DEADLINE", "tool_call_deadline"),
            tool_calls_per_turn=read.count("TOOL_CALLS_PER_TURN", "tool_calls_per_turn"),
            tool_calls_per_day=read.count("TOOL_CALLS_PER_DAY", "tool_calls_per_day"),
            visitor_daily_limit=read.dollars("VISITOR_DAILY_LIMIT", "visitor_daily_limit"),
            service_daily_limit=read.dollars("SERVICE_DAILY_LIMIT", "service_daily_limit"),
            input_price=read.dollars("INPUT_PRICE", "input_price"),
            cached_input_price=read.dollars("CACHED_INPUT_PRICE", "cached_input_price"),
            output_price=read.dollars("OUTPUT_PRICE", "output_price"),
            message_limit=read.count("MESSAGE_LIMIT", "message_limit"),
            conversations=read.count("CONVERSATIONS", "conversations"),
            conversations_per_visitor=read.count("CONVERSATIONS_PER_VISITOR", "conversations_per_visitor"),
            model_requests=read.count("MODEL_REQUESTS", "model_requests"),
            idle_minutes=read.count("IDLE_MINUTES", "idle_minutes"),
            data_directory=read.path("DATA_DIRECTORY", "data_directory"),
            host=read.text("HOST", "host"),
            port=read.count("PORT", "port"),
            repository_url=read.text("REPOSITORY_URL", "repository_url"),
            browser_url=read.text("BROWSER_URL", "browser_url"),
            client_address_header=read.text("CLIENT_ADDRESS_HEADER", "client_address_header"),
            commit=read.text("RAILWAY_GIT_COMMIT_SHA", "commit"),
            operator=read.text("OPERATOR", "operator"),
        )


@dataclass(frozen=True)
class _Reader:
    """Reads one setting at a time: its default when the variable is not set, and otherwise its
    value, checked."""

    environ: Mapping[str, str]
    defaults: Mapping[str, object]

    def _raw(self, name: str) -> str:
        value = self.environ[name]
        if not value.strip():
            raise SettingError(f"{name} is set but empty")
        if value != value.strip():
            raise SettingError(f"{name} begins or ends with a space or a line break: {value!r}")
        return value

    def text(self, name: str, field: str) -> str | None:
        """The text set, or the default, which is None for a setting that is off unless set."""
        return self._raw(name) if name in self.environ else self.defaults[field]

    def path(self, name: str, field: str) -> Path:
        return Path(self._raw(name)) if name in self.environ else self.defaults[field]

    def switch(self, name: str, field: str) -> bool:
        if name not in self.environ:
            return self.defaults[field]
        value = self.environ[name]
        if value not in SWITCH:
            raise SettingError(f"{name} must be on or off, not {value!r}")
        return SWITCH[value]

    def count(self, name: str, field: str) -> int:
        if name not in self.environ:
            return self.defaults[field]
        value = self.environ[name]
        if not value.isascii() or not value.isdigit() or int(value) < 1:
            raise SettingError(f"{name} must be a whole number of at least 1, not {value!r}")
        return int(value)

    def seconds(self, name: str, field: str) -> float:
        if name not in self.environ:
            return self.defaults[field]
        number = self._number(name)
        if number <= 0:
            raise SettingError(f"{name} must be a number of seconds above 0, not {self.environ[name]!r}")
        return float(number)

    def dollars(self, name: str, field: str) -> Decimal:
        if name not in self.environ:
            return self.defaults[field]
        number = self._number(name)
        if number < 0:
            raise SettingError(f"{name} must not be negative, not {self.environ[name]!r}")
        return number

    def _number(self, name: str) -> Decimal:
        value = self._raw(name)
        try:
            number = Decimal(value) if value.isascii() else None
        except InvalidOperation:
            number = None
        if number is None or not number.is_finite():
            raise SettingError(f"{name} must be a number, not {value!r}")
        return number
