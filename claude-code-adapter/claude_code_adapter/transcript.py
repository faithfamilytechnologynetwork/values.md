"""Reads a Claude Code session transcript: one JSON object per line.

The shapes read here are the ones observed with Claude Code 2.1.350. A file that does not
exist yet holds no entries. A last line without a line feed is still being written and is
ignored. Any other line that is not a JSON object is a failure, and so is any entry of a
counted kind in the window a decision is made from whose fields do not have the observed
shapes: a transcript the adapter cannot read is reported as what it is, never read as an
empty one. Entries outside that window are not read for their shape. Entries of kinds the
adapter does not count are skipped, and so is every entry of a subagent (`isSidechain` true).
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
    Entries of a subagent are left out first, so that one is never taken for a boundary."""
    own = [entry for entry in read if entry.get("isSidechain") is not True]
    start = 0
    for index, entry in enumerate(own):
        if entry.get("type") == "system" and entry.get("subtype") == "compact_boundary":
            start = index + 1
    return own[start:]


def window(read: list[dict], prompt_id: str) -> list[dict]:
    """What a user message's hook decides from: the entries after the latest compaction
    boundary and before the entry of the prompt being submitted, the first whose `promptId` is
    the hook's `prompt_id`. When that entry is not written yet, the window runs to the end."""
    in_view = since_compaction(read)
    for index, entry in enumerate(in_view):
        if entry.get("promptId") == prompt_id:
            return in_view[:index]
    return in_view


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


def count(in_window: list[dict], wrapper_opening: str, reminder_opening: str) -> tuple[bool, int]:
    """Whether the window holds a placement of the package, and the characters of counted
    text from the start of the count to the end of the window, the package's own placements
    left out. With no placement, the count runs over the whole window. Every entry of the
    window is read, so an entry of the wrong shape fails wherever it is."""
    own = (wrapper_opening, reminder_opening)
    sizes = [characters(entry, own) for entry in in_window]
    start = count_start(in_window, wrapper_opening, reminder_opening)
    if start is None:
        return False, sum(sizes)
    return True, sum(sizes[start:])


def count_start(in_window: list[dict], wrapper_opening: str, reminder_opening: str) -> int | None:
    """Where the count starts, by the latest placement: the entry after a wrapper's entry, or
    the nearest user entry before a reminder, the message it went with, which is counted.
    None when the window holds no placement."""
    latest = None
    after_reminder = False
    for index, entry in enumerate(in_window):
        for text in hook_strings(entry):
            if text.startswith(wrapper_opening):
                latest, after_reminder = index, False
            elif text.startswith(reminder_opening):
                latest, after_reminder = index, True
    if latest is None:
        return None
    if not after_reminder:
        return latest + 1
    for index in range(latest - 1, -1, -1):
        if in_window[index].get("type") == "user":
            return index
    # Claude Code writes a prompt's entry before the outputs of its hooks, so a reminder
    # always has the message it went with before it.
    raise Unreadable(f"a reminder with no user entry before it in the window: {json.dumps(in_window[latest])[:300]}")


def characters(entry: dict, own: tuple[str, ...]) -> int:
    """The code points of an entry's counted text, leaving out strings that begin with one
    of the package's own opening tags."""
    kind = entry.get("type")
    if kind == "attachment":
        return sum(len(text) for text in hook_strings(entry) if not text.startswith(own))
    if kind == "user":
        content = message_content(entry)
        if isinstance(content, str):
            return len(content)
        return sum(user_block(block, entry) for block in blocks(content, entry))
    if kind == "assistant":
        return sum(assistant_block(block, entry) for block in blocks(message_content(entry), entry))
    return 0


def user_block(block: dict, entry: dict) -> int:
    kind = block.get("type")
    if kind == "text":
        return len(string(block, "text", entry))
    if kind == "tool_result":
        content = block.get("content")
        if isinstance(content, str):
            return len(content)
        return sum(len(string(inner, "text", entry)) for inner in blocks(content, entry) if inner.get("type") == "text")
    return 0


def assistant_block(block: dict, entry: dict) -> int:
    kind = block.get("type")
    if kind == "text":
        return len(string(block, "text", entry))
    if kind == "thinking":
        return len(string(block, "thinking", entry))
    if kind == "tool_use":
        call_input = block.get("input")
        if not isinstance(call_input, dict):
            raise wrong_shape(entry, "holds a tool call whose input is not an object")
        return len(json.dumps(call_input, ensure_ascii=False, separators=(",", ":")))
    return 0


def message_content(entry: dict):
    message = entry.get("message")
    if not isinstance(message, dict) or "content" not in message:
        raise wrong_shape(entry, "has no message content")
    return message["content"]


def blocks(content, entry: dict) -> list[dict]:
    if not isinstance(content, list) or not all(isinstance(block, dict) for block in content):
        raise wrong_shape(entry, "holds content that is not a list of blocks")
    return content


def string(block: dict, key: str, entry: dict) -> str:
    value = block.get(key)
    if not isinstance(value, str):
        raise wrong_shape(entry, f"holds a {block.get('type')} block without a string {key}")
    return value


def wrong_shape(entry: dict, what: str) -> Unreadable:
    return Unreadable(f"a {entry.get('type')} entry {what}: {json.dumps(entry)[:300]}")
