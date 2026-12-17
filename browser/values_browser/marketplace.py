"""The collection's Claude Code marketplace file, `.claude-plugin/marketplace.json`.

Its entries are the standard's checker's own, from the checker's marketplace mapping, so this
program writes no second mapping. The file is all of the collection or none of it: the
collection rules run first, and when any package is refused, or the collection could not be
judged, no document is made and nothing is written.

The entries' paths are written from the collection's parent, as the checker's own
`marketplace` command writes them by default. So the file belongs in `.claude-plugin/` in that
directory, which for `values/` is the root of the repository.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from values_checker import fixtures as checker_fixtures
from values_checker import marketplace as checker_marketplace

from values_browser import collection as collection_module
from values_browser.settings import Settings


class Unwritable(Exception):
    """No marketplace document can be made or written: the collection holds no package, or
    the file has nowhere to go."""


def document(collection: Path, settings: Settings) -> tuple[collection_module.Verdict, dict | None]:
    """The marketplace document for a collection, with the collection's verdict. The document
    is None unless the verdict accepts every package."""
    checker_fixtures.block_network()
    verdict = collection_module.judge(collection, settings)
    if not verdict.accepted:
        return verdict, None
    if not verdict.packages:
        raise Unwritable(f"{collection} holds no package folders")
    reports = {folder: judgement.report for folder, judgement in verdict.packages.items()}
    root = Path(os.path.abspath(collection)).parent
    return verdict, {
        "name": settings.marketplace_name,
        "owner": {"name": settings.marketplace_owner},
        "description": settings.marketplace_description,
        "plugins": checker_marketplace.entries(reports, collection, root),
    }


def text(made: dict) -> str:
    """The document as the file holds it: JSON indented two spaces, with non-ASCII letters
    kept as they are, and a final line feed."""
    return json.dumps(made, indent=2, ensure_ascii=False) + "\n"


def check_target(path: Path) -> None:
    """Refuses a path the file cannot be written to: one whose directory does not exist, or
    one that is itself a directory."""
    if not path.parent.is_dir():
        raise Unwritable(f"{path.parent}, which would hold {path.name}, is not a directory")
    if path.is_dir():
        raise Unwritable(f"{path} is a directory")


def write(made: dict, path: Path) -> None:
    """Writes the document to `path` through a temporary file beside it, which then replaces
    the file in one step. The file is always either the old one or the new one, and a write
    that fails leaves no temporary file behind."""
    check_target(path)
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(text(made).encode("utf-8"))
        os.chmod(temporary, 0o644)  # mkstemp makes it private to its owner, and the file is for reading
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise
