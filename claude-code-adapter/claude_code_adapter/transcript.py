"""Reads a Claude Code session transcript: one JSON object per line.

The shapes read here are the ones observed with Claude Code 2.1.350. A file that does not
exist yet holds no entries. A last line without a line feed is still being written and is
ignored. Any other line that is not a JSON object, and any hook output entry whose strings
are not a list of strings, is a failure: a transcript the adapter cannot read is reported as
what it is, never read as an empty one.
"""

from __future__ import annotations

import json
from pathlib import Path


class Unreadable(Exception):
    """The transcript does not have the shape the adapter reads."""


def entries(path: str) -> list[dict]:
    try:
        data = Path(path).read_bytes()
    except FileNotFoundError:
        return []
    lines = data.split(b"\n")[:-1]  # the last piece is empty, or a line still being written
    read = []
    for number, line in enumerate(lines, start=1):
        try:
            entry = json.loads(line)
        except ValueError as error:
            raise Unreadable(f"{path}, line {number}: not JSON ({error})") from None
        if not isinstance(entry, dict):
            raise Unreadable(f"{path}, line {number}: not a JSON object")
        read.append(entry)
    return read


def since_compaction(read: list[dict]) -> list[dict]:
    """The entries after the latest compaction boundary, or all of them when there is none.
    Entries of a subagent (`isSidechain` true) are left out."""
    start = 0
    for index, entry in enumerate(read):
        if entry.get("type") == "system" and entry.get("subtype") == "compact_boundary":
            start = index + 1
    return [entry for entry in read[start:] if entry.get("isSidechain") is not True]


def hook_strings(entry: dict) -> list[str]:
    """The strings of a hook output entry, and none for an entry of any other kind."""
    if entry.get("type") != "attachment":
        return []
    attachment = entry.get("attachment")
    if not isinstance(attachment, dict) or attachment.get("type") != "hook_additional_context":
        return []
    content = attachment.get("content")
    if not isinstance(content, list) or not all(isinstance(text, str) for text in content):
        raise Unreadable(f"a hook output entry whose content is not a list of strings: {json.dumps(entry)[:300]}")
    return content


def holds(entries_in_view: list[dict], opening: str) -> bool:
    """Whether a hook output entry holds a string that begins with the opening tag."""
    return any(text.startswith(opening) for entry in entries_in_view for text in hook_strings(entry))
