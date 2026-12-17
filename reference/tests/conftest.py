"""Shared helpers. Every test runs with network sockets disabled (see pyproject.toml), except
those marked `live`, which run only with `-m live`."""

from __future__ import annotations

import contextlib
import inspect
import io
import json
import os
import re
import shutil
import socket
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from values_host import collection, provider
from values_host.ledger import Ledger
from values_host.limits import Limits
from values_host.log import Log
from values_host.settings import REPOSITORY, Settings

FIXTURES = REPOSITORY / "spec" / "fixtures"
COLLECTION = REPOSITORY / "values"

# Every environment variable the host reads.
HOST_VARIABLES = frozenset(
    re.findall(r'read\.\w+\(\s*"([A-Z_]+)"', inspect.getsource(Settings.from_environment))
) | {provider.KEY_VARIABLE}


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if item.get_closest_marker("live"):
            item.add_marker(pytest.mark.enable_socket)


@pytest.fixture(autouse=True)
def no_name_lookups(request, monkeypatch) -> None:
    """pytest-socket stops a test opening a network socket, but not asking the system's resolver,
    which can reach the network by itself. So outside the live tests a lookup fails."""
    if request.node.get_closest_marker("live"):
        return

    def refused(*args, **kwargs):
        raise OSError("a name lookup in a test that may not use the network")

    monkeypatch.setattr(socket, "getaddrinfo", refused)


@pytest.fixture(autouse=True)
def no_settings_from_outside(request, monkeypatch) -> None:
    """A test sees the host's defaults, or what it sets itself, and never a variable the shell
    running the suite exports, such as a key, a data directory or the container's HOST. The live
    tests keep the environment, for the key."""
    if request.node.get_closest_marker("live"):
        return
    for name in HOST_VARIABLES:
        monkeypatch.delenv(name, raising=False)


def fixture_entries() -> list[dict]:
    return json.loads((FIXTURES / "fixtures.json").read_text(encoding="utf-8"))["fixtures"]


@contextlib.contextmanager
def built(entry: dict) -> Iterator[Path]:
    """The path a fixture entry names. A fixture that needs symbolic links is copied to a
    temporary place and its links made there, as `fixtures.json` describes."""
    path = FIXTURES / entry["path"]
    if "symlinks" not in entry:
        yield path
        return
    fixture = FIXTURES / "/".join(entry["path"].split("/")[:2])
    with tempfile.TemporaryDirectory() as scratch:
        copy = Path(scratch) / fixture.name
        shutil.copytree(fixture, copy)
        for link, target in entry["symlinks"].items():
            os.symlink(target, copy / link)
        yield copy / path.relative_to(fixture)


def write_package(collection: Path, name: str, frontmatter: str, body: str) -> Path:
    """Writes a package folder named for the package. `frontmatter` is YAML without the
    fences, and must not set `name`."""
    folder = collection / name
    folder.mkdir(parents=True)
    text = f"---\nname: {name}\n{frontmatter.strip()}\n---\n{body}"
    (folder / "VALUES.md").write_text(text, encoding="utf-8", newline="\n")
    return folder


STEWARD = """\
description: A package written by a test.
steward:
  name: A test
  claim: individual
"""


def tool_package(directory: Path, servers: dict, name: str = "a-tool-package") -> collection.Package:
    """A valid package that declares `servers` in its `.mcp.json`."""
    folder = write_package(directory, name, STEWARD, "Use the tool for specifics.\n")
    (folder / ".mcp.json").write_text(json.dumps({"mcpServers": servers}), encoding="utf-8")
    listing = {item.folder: item for item in collection.read(Settings(collection=directory))}[name]
    assert listing.package is not None, listing.rules
    return listing.package


class Clock:
    """The clock the day and the idle limit are read from, set by the test."""

    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


def clock(hour: int = 12, minute: int = 0) -> Clock:
    """A clock at the given time on 16 December 2026, in UTC."""
    return Clock(datetime(2026, 12, 16, hour, minute, tzinfo=UTC))


@dataclass
class Service:
    """The ledger, the limits and the log, as the service holds them, on a clock the test sets.
    `dropped` holds each conversation the limits dropped or closed."""

    settings: Settings
    clock: Clock
    ledger: Ledger
    limits: Limits
    stream: io.StringIO
    dropped: list

    @property
    def lines(self) -> list[dict]:
        """The log's lines, read as JSON."""
        return [json.loads(line) for line in self.stream.getvalue().splitlines()]


@pytest.fixture
def service(tmp_path) -> Iterator[Callable[..., Service]]:
    """Makes the service's parts, with its data directory in `tmp_path / "data"`, and closes the
    ledger when the test ends. Keyword arguments are settings."""
    made: list[Service] = []

    def make(now: Clock | None = None, **changes) -> Service:
        now = now or clock()
        data = tmp_path / "data"
        data.mkdir(exist_ok=True)
        settings = Settings(data_directory=data, **changes)
        book = Ledger(settings, now)
        stream = io.StringIO()
        dropped: list = []
        limits = Limits(settings, book, Log(stream), on_drop=dropped.append, clock=now)
        made.append(Service(settings, now, book, limits, stream, dropped))
        return made[-1]

    yield make
    for each in made:
        each.ledger.close()
