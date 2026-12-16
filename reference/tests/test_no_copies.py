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
    found = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        found += [f"{path}: {line[:50]}..." for line in protected if line in text]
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
    planted = tmp_path / "planted.py"
    islam_line = next(line for line in protected if "Ansari tool" in line)
    wrapper_line = next(line for line in protected if line.startswith("1. When a question touches"))
    planted.write_text(f'TEXT = """{islam_line}\n{wrapper_line}"""\n', encoding="utf-8")
    assert len(copies_in([planted], protected)) == 2
