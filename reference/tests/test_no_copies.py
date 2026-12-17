"""`reference/` holds no copy of a package, the schema or a normative text: the host reads them
from `values/` and `spec/`."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from conftest import COLLECTION

from values_host.settings import REPOSITORY

REFERENCE = REPOSITORY / "reference"

# Lines shorter than this are too common to show that a text was copied.
SHORTEST = 60


def _schema_descriptions(value) -> list[str]:
    if isinstance(value, dict):
        found = [value["description"]] if isinstance(value.get("description"), str) else []
        return found + [text for item in value.values() for text in _schema_descriptions(item)]
    if isinstance(value, list):
        return [text for item in value for text in _schema_descriptions(item)]
    return []


def protected_lines() -> set[str]:
    """Lines that only a copy of a normative text, a package or a schema would contain."""
    lines = set()
    for template in (REPOSITORY / "spec" / "prompts").glob("*.txt"):
        lines |= {line for line in template.read_text(encoding="utf-8").splitlines() if "{" not in line}
    for package in COLLECTION.glob("*/VALUES.md"):
        lines |= set(package.read_text(encoding="utf-8").split("\n---\n", 1)[1].splitlines())
    for schema in (REPOSITORY / "spec" / "schema").glob("*.json"):
        lines |= set(_schema_descriptions(json.loads(schema.read_text(encoding="utf-8"))))
    return {line.strip() for line in lines if len(line.strip()) >= SHORTEST}


def copies_in(files: list[Path], protected: set[str]) -> list[str]:
    """Files are searched as bytes, so a file that is not text is searched too."""
    found = []
    for path in files:
        content = path.read_bytes()
        found += [f"{path}: {line[:50]}..." for line in protected if line.encode("utf-8") in content]
    return found


def reference_files() -> list[Path]:
    """The files under `reference/` that git tracks or would track: committed, staged, or new
    and not ignored."""
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--", "."],
        cwd=REFERENCE,
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8")
    return [REFERENCE / name for name in listed.split("\0") if name]


def test_reference_holds_no_copy_of_a_package_schema_or_normative_text():
    files = reference_files()
    assert REFERENCE / "pyproject.toml" in files
    assert not any(".venv" in path.parts for path in files)
    assert copies_in(files, protected_lines()) == []


def test_a_copy_would_be_found(tmp_path):
    protected = protected_lines()
    assert len(protected) > 50
    planted = tmp_path / "planted.bin"
    # One line of the wrapper and one of example-islam's body. If either text changes, pick
    # another line of it here.
    wrapper_line = next((line for line in protected if line.startswith("1. When a question touches")), None)
    body_line = next((line for line in protected if "Ansari tool" in line), None)
    assert wrapper_line is not None, "the wrapper has no line starting '1. When a question touches'"
    assert body_line is not None, "example-islam's body has no line naming the Ansari tool"
    planted.write_bytes(b"\xfd\x00" + wrapper_line.encode("utf-8") + b"\xfe" + body_line.encode("utf-8"))
    assert len(copies_in([planted], protected)) == 2
