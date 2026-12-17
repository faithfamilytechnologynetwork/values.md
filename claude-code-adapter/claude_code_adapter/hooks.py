"""What `hook` answers to a hook input from Claude Code.

The answer is the JSON the hooks reference defines: `hookSpecificOutput` with
`hookEventName` and `additionalContext` for the text, and `systemMessage` for anything the
user is told. None means the hook emits nothing. A refusal is an answer, given with exit code
0, so that it never blocks the user's prompt. Input the adapter cannot use is a failure.
"""

from __future__ import annotations

import json

from claude_code_adapter import messages, package, transcript

SESSION_START = "SessionStart"
USER_PROMPT_SUBMIT = "UserPromptSubmit"

PLACED_ALWAYS = ("startup", "clear", "compact")  # the conversation that held the wrapper is gone
PLACED_IF_ABSENT = ("resume", "fork")

CHARACTERS_PER_TOKEN = 4  # part 5, for a host with no tokenizer


class BadInput(Exception):
    """The hook input is not a JSON object, or lacks a field the adapter needs."""


def parse(raw: bytes) -> dict:
    try:
        data = json.loads(raw)
    except ValueError as error:
        raise BadInput(f"the hook input is not JSON ({error})") from None
    if not isinstance(data, dict):
        raise BadInput("the hook input is not a JSON object")
    field(data, "hook_event_name")
    return data


def field(data: dict, name: str) -> str:
    value = data.get(name)
    if not isinstance(value, str):
        raise BadInput(f"the hook input has no string {name}")
    return value


def answer(event: str, text: str | None = None, message: str | None = None) -> dict | None:
    if text is None and message is None:
        return None
    result: dict = {}
    if text is not None:  # measured by `place`, the only caller that passes a text
        result["hookSpecificOutput"] = {"hookEventName": event, "additionalContext": text}
    if message is not None:
        result["systemMessage"] = messages.measured(message)
    return result


def place(event: str, name: str, which: str, text: str, message: str | None) -> dict:
    """The text, or its refusal when it is over the cap."""
    units = messages.utf16_units(text)
    if units > messages.CAP:
        return answer(event, message=messages.refusal(name, messages.over_cap(which, units)))
    return answer(event, text=text, message=message)


def hook(package_path: str, raw: bytes) -> dict | None:
    data = parse(raw)
    event = data["hook_event_name"]
    if event == SESSION_START:
        source = field(data, "source")
        transcript_path = field(data, "transcript_path")
    elif event == USER_PROMPT_SUBMIT:
        prompt_id = field(data, "prompt_id")
        transcript_path = field(data, "transcript_path")

    found = package.read(package_path)
    if isinstance(found, package.Refused):
        return answer(event, message=messages.refusal(found.label, found.reason))
    if event == SESSION_START:
        return session_start(found, source, transcript_path)
    if event == USER_PROMPT_SUBMIT:
        return user_prompt_submit(found, prompt_id, transcript_path)
    return answer(event, message=messages.refusal(found.name, messages.UNHANDLED_EVENT))


def session_start(found: package.Package, source: str, transcript_path: str) -> dict | None:
    if source in PLACED_IF_ABSENT:
        in_view = transcript.since_compaction(transcript.entries(transcript_path))
        if transcript.holds(in_view, found.wrapper_opening):
            return None
    elif source not in PLACED_ALWAYS:
        return answer(SESSION_START, message=messages.refusal(found.name, messages.UNKNOWN_SOURCE))
    notice = messages.notice(found.name, found.steward, found.claim, found.path)
    return place(SESSION_START, found.name, "wrapper", found.wrapper, notice)


def user_prompt_submit(found: package.Package, prompt_id: str, transcript_path: str) -> dict | None:
    """The reminder once the count reaches four times the interval. With no placement in the
    window, never a reminder: the warning once one would have been due, and nothing before."""
    in_window = transcript.window(transcript.entries(transcript_path), prompt_id)
    placed, counted = transcript.count(in_window, found.wrapper_opening, found.reminder_opening)
    if counted < CHARACTERS_PER_TOKEN * found.interval:
        return None
    if not placed:
        return answer(USER_PROMPT_SUBMIT, message=messages.no_placement(found.name))
    return place(USER_PROMPT_SUBMIT, found.name, "reminder", found.reminder, None)
