"""The operator's settings: their defaults, reading them from the environment, and refusing a
value that cannot be used."""

from __future__ import annotations

import dataclasses
import re
from decimal import Decimal
from pathlib import Path

import pytest

from conftest import HOST_VARIABLES
from values_host.provider import KEY_VARIABLE
from values_host.settings import REPOSITORY, SettingError, Settings

# Every setting, the variable it is read from, a value to set it to, and what that reads as.
VARIABLES = {
    "collection": ("COLLECTION", str(REPOSITORY / "spec" / "fixtures"), REPOSITORY / "spec" / "fixtures"),
    "model": ("MODEL", "someone/another-model", "someone/another-model"),
    "declared_models": ("DECLARED_MODELS", "off", False),
    "live_chat": ("LIVE_CHAT", "off", False),
    "context_window": ("CONTEXT_WINDOW", "32768", 32_768),
    "reply_limit": ("REPLY_LIMIT", "4096", 4_096),
    "model_deadline": ("MODEL_DEADLINE", "0.25", 0.25),
    "turn_deadline": ("TURN_DEADLINE", "300", 300.0),
    "tool_connect_deadline": ("TOOL_CONNECT_DEADLINE", "2", 2.0),
    "tool_call_deadline": ("TOOL_CALL_DEADLINE", "3", 3.0),
    "tool_calls_per_turn": ("TOOL_CALLS_PER_TURN", "2", 2),
    "tool_calls_per_day": ("TOOL_CALLS_PER_DAY", "10", 10),
    "visitor_daily_limit": ("VISITOR_DAILY_LIMIT", "0.05", Decimal("0.05")),
    "service_daily_limit": ("SERVICE_DAILY_LIMIT", "1", Decimal("1")),
    "input_price": ("INPUT_PRICE", "0.4", Decimal("0.4")),
    "cached_input_price": ("CACHED_INPUT_PRICE", "0", Decimal("0")),
    "output_price": ("OUTPUT_PRICE", "2.5", Decimal("2.5")),
    "message_limit": ("MESSAGE_LIMIT", "100", 100),
    "conversations": ("CONVERSATIONS", "5", 5),
    "conversations_per_visitor": ("CONVERSATIONS_PER_VISITOR", "1", 1),
    "model_requests": ("MODEL_REQUESTS", "3", 3),
    "idle_minutes": ("IDLE_MINUTES", "1", 1),
    "data_directory": ("DATA_DIRECTORY", "/var/data", Path("/var/data")),
    "host": ("HOST", "0.0.0.0", "0.0.0.0"),
    "port": ("PORT", "8080", 8_080),
    "repository_url": ("REPOSITORY_URL", "https://example.org/repo", "https://example.org/repo"),
    "browser_url": ("BROWSER_URL", "https://example.org/browse", "https://example.org/browse"),
    "client_address_header": ("CLIENT_ADDRESS_HEADER", "X-Real-IP", "X-Real-IP"),
    "commit": ("RAILWAY_GIT_COMMIT_SHA", "ecffd24" + "0" * 33, "ecffd24" + "0" * 33),
    "operator": ("OPERATOR", "Someone who runs it", "Someone who runs it"),
}


def test_the_defaults_are_the_specifications():
    settings = Settings.from_environment({})
    assert settings == Settings()
    assert settings.collection == REPOSITORY / "values"
    assert settings.model == "thinkingmachines/Inkling-2-Small"
    assert (settings.declared_models, settings.live_chat) == (True, True)
    assert (settings.context_window, settings.reply_limit) == (65_536, 8_192)
    assert (settings.model_deadline, settings.turn_deadline) == (180, 240)
    assert (settings.tool_connect_deadline, settings.tool_call_deadline) == (30, 120)
    assert (settings.tool_calls_per_turn, settings.tool_calls_per_day) == (8, 500)
    assert (settings.visitor_daily_limit, settings.service_daily_limit) == (Decimal("0.50"), Decimal("5.00"))
    assert (settings.input_price, settings.cached_input_price, settings.output_price) == (
        Decimal("0.30"),
        Decimal("0.03"),
        Decimal("1.00"),
    )
    assert (settings.message_limit, settings.conversations, settings.conversations_per_visitor) == (4_000, 50, 4)
    assert (settings.model_requests, settings.idle_minutes) == (16, 30)
    assert (settings.browser_url, settings.client_address_header, settings.commit) == (None, None, None)


def test_every_setting_has_a_variable():
    assert set(VARIABLES) == {field.name for field in dataclasses.fields(Settings)}


@pytest.mark.parametrize("field", sorted(VARIABLES))
def test_each_setting_is_read_from_its_variable(field):
    variable, value, expected = VARIABLES[field]
    settings = Settings.from_environment({variable: value})
    assert getattr(settings, field) == expected
    others = {name: getattr(settings, name) for name in VARIABLES if name != field}
    assert others == {name: getattr(Settings(), name) for name in VARIABLES if name != field}


@pytest.mark.parametrize(
    "environ",
    [
        {"CONTEXT_WINDOW": "x"},
        {"CONTEXT_WINDOW": "0"},
        {"CONTEXT_WINDOW": "-5"},
        {"CONTEXT_WINDOW": "4.5"},
        {"CONTEXT_WINDOW": "٣٢٧٦٨"},  # digits, but not ASCII ones
        {"DECLARED_MODELS": "yes"},
        {"LIVE_CHAT": "On"},
        {"MODEL_DEADLINE": "0"},
        {"MODEL_DEADLINE": "soon"},
        {"MODEL_DEADLINE": "NaN"},
        {"VISITOR_DAILY_LIMIT": "-0.01"},
        {"VISITOR_DAILY_LIMIT": "Infinity"},
        {"MODEL": ""},
        {"MODEL": "   "},
        {"MODEL": " someone/another-model"},
        {"HOST": "0.0.0.0\n"},
        {"COLLECTION": str(REPOSITORY / "values") + " "},
        {"MODEL_DEADLINE": " 1"},
        {"COLLECTION": ""},
        {"COLLECTION": "/no/such/collection"},
        {"REPLY_LIMIT": "65536"},
        {"MODEL_DEADLINE": "300"},
        {"CONVERSATIONS_PER_VISITOR": "51"},
        {"PORT": "70000"},
        {"REPOSITORY_URL": "http://example.org/repo"},
        {"BROWSER_URL": "example.org"},
        {"RAILWAY_GIT_COMMIT_SHA": "main"},
        {"OPERATOR": ""},
        {"OPERATOR": " An operator"},
    ],
    ids=lambda environ: ",".join(f"{name}={value}" for name, value in environ.items()),
)
def test_a_value_that_cannot_be_used_stops_the_host(environ):
    with pytest.raises(SettingError) as raised:
        Settings.from_environment(environ)
    # Stopped for this value, and not for another setting.
    (name,) = environ
    assert name in str(raised.value)


def test_a_default_the_environment_replaces_is_never_checked(tmp_path, monkeypatch):
    """With COLLECTION set, the default collection is not looked at, even if it is missing."""
    is_dir = Path.is_dir
    monkeypatch.setattr(Path, "is_dir", lambda path: path != REPOSITORY / "values" and is_dir(path))
    with pytest.raises(SettingError, match="COLLECTION"):
        Settings.from_environment({})
    assert Settings.from_environment({"COLLECTION": str(tmp_path)}).collection == tmp_path


def _written(default: object) -> str:
    """A default as it would be set in the environment."""
    if isinstance(default, bool):
        return "on" if default else "off"
    if isinstance(default, float):
        return format(default, "g")
    return str(default)


def test_the_operator_s_guide_gives_every_setting_with_its_default():
    text = (REPOSITORY / "reference" / "OPERATING.md").read_text(encoding="utf-8")
    start = text.index("\n## Settings\n")
    table = text[start : text.index("\n## ", start + 1)]
    rows = dict(re.findall(r"^\| `([A-Z_]+)` \| ([^|]+) \|", table, re.MULTILINE))
    assert set(rows) == {variable for variable, _, _ in VARIABLES.values()} | {KEY_VARIABLE}
    assert rows[KEY_VARIABLE] == "unset"
    for field in dataclasses.fields(Settings):
        cell = rows[VARIABLES[field.name][0]].strip()
        if field.default is None:
            assert cell == "unset", field.name
        elif isinstance(field.default, Path):
            assert cell.startswith(f"the repository's `{field.default.relative_to(REPOSITORY).as_posix()}/`"), field.name
        else:
            assert cell.split(";")[0] == f"`{_written(field.default)}`", field.name


def test_the_tests_clear_every_variable_the_host_reads():
    assert HOST_VARIABLES == {variable for variable, _, _ in VARIABLES.values()} | {KEY_VARIABLE}

