"""Shared helpers. Every test runs with network sockets disabled (see pyproject.toml), except
those marked `live`, which run only with `-m live`."""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from values_host.settings import REPOSITORY

FIXTURES = REPOSITORY / "spec" / "fixtures"
COLLECTION = REPOSITORY / "values"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if item.get_closest_marker("live"):
            item.add_marker(pytest.mark.enable_socket)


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
