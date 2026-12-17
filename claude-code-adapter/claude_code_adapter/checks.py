"""The adapter's tests, run by `python -m claude_code_adapter test`.

Each check returns the problems it found; none means it passed. The network is blocked in
this process before any check runs. A check that needs a process of its own, for an exit code
or standard output, blocks the network in that process too (`run_module`). A check that runs
the command as Claude Code would run it cannot add that block: it relies on `--offline` and on
the adapter having no network code.

The expected wrapper of a fixture is the fixture's own `expected/wrapper.txt`, never the
adapter's output. The transcripts are built here from the shapes observed with Claude Code
2.1.350, and nothing reads the user's home directory, a real transcript or a setting.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from values_checker import fixtures, render, rules

from claude_code_adapter import configuration, hooks, messages, transcript

ADAPTER_DIR = Path(__file__).resolve().parents[1]
FIXTURES_DIR = rules.SPEC_DIR / "fixtures"
MANIFEST = json.loads((FIXTURES_DIR / "fixtures.json").read_text(encoding="utf-8"))["fixtures"]
PACKAGES = [entry for entry in MANIFEST if entry["scope"] in ("file", "folder")]
SMALLEST = FIXTURES_DIR / "valid" / "smallest" / "VALUES.md"
SMALLEST_WRAPPER = (FIXTURES_DIR / "valid" / "smallest" / "expected" / "wrapper.txt").read_bytes().decode("utf-8")
SMALLEST_NAME = "sample"
TWO_PACKAGES = FIXTURES_DIR / "collections" / "two-packages"
FIRST, SECOND = (TWO_PACKAGES / "values" / name for name in ("first-sample", "second-sample"))
TWO_PREAMBLE = (TWO_PACKAGES / fixtures.EXPECTED / "preamble.txt").read_bytes().decode("utf-8")
SEVERAL_RULES = FIXTURES_DIR / "invalid" / "several-rules" / "VALUES.md"

CHECKER_COMMAND = "uv run --project spec/checker python -m values_checker check"


# Hook inputs and transcripts.


def session_start(source: str, transcript_path: Path) -> bytes:
    return json.dumps(
        {
            "session_id": "session-1",
            "transcript_path": str(transcript_path),
            "cwd": "/",
            "hook_event_name": "SessionStart",
            "source": source,
        }
    ).encode()


def user(content, prompt_id: str = "prompt-1") -> dict:
    return {
        "parentUuid": None,
        "isSidechain": False,
        "promptId": prompt_id,
        "type": "user",
        "message": {"role": "user", "content": content},
        "uuid": "u",
        "timestamp": "2026-12-16T00:00:00.000Z",
    }


def tool_result(content, prompt_id: str = "prompt-1") -> dict:
    return user([{"type": "tool_result", "tool_use_id": "tool-1", "content": content}], prompt_id)


def hook_output(event: str, *texts, sidechain: bool = False) -> dict:
    return {
        "isSidechain": sidechain,
        "attachment": {"type": "hook_additional_context", "content": list(texts), "hookName": event, "hookEvent": event},
        "type": "attachment",
        "uuid": "h",
    }


def boundary() -> dict:
    return {"isSidechain": False, "type": "system", "subtype": "compact_boundary", "content": "Conversation compacted"}


def write_transcript(directory: Path, entries: list, unfinished: str = "", name: str = "transcript.jsonl") -> Path:
    path = directory / name
    lines = [entry if isinstance(entry, str) else json.dumps(entry) for entry in entries]
    path.write_text("".join(line + "\n" for line in lines) + unfinished, encoding="utf-8")
    return path


START = "SessionStart"
PROMPT = "UserPromptSubmit"
NOW = "prompt-now"  # the prompt_id of the prompt being submitted


def user_prompt(transcript_path: Path, prompt_id: str = NOW) -> bytes:
    return json.dumps(
        {
            "session_id": "session-1",
            "transcript_path": str(transcript_path),
            "cwd": "/",
            "permission_mode": "default",
            "hook_event_name": PROMPT,
            "prompt": "go on",
            "prompt_id": prompt_id,
        }
    ).encode()


def assistant(block: dict) -> dict:
    """Claude Code writes one assistant entry for each content block."""
    return {
        "parentUuid": None,
        "isSidechain": False,
        "type": "assistant",
        "message": {"role": "assistant", "content": [block]},
        "uuid": "a",
        "timestamp": "2026-12-16T00:00:00.000Z",
    }


def said(characters: int, letter: str = "x") -> dict:
    """An assistant text block of a known number of characters."""
    return assistant({"type": "text", "text": letter * characters})


# Running the adapter.


def run_hook(package_path: Path | str, raw: bytes) -> dict | None:
    return hooks.hook(str(package_path), raw)


NETWORK_BLOCKED = (
    "from values_checker import fixtures; fixtures.block_network(); from claude_code_adapter.cli import app; app()"
)


def run_module(arguments: list[str], stdin: bytes, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """The adapter's command line in a process of its own, with the network blocked."""
    return subprocess.run(
        [sys.executable, "-B", "-c", NETWORK_BLOCKED, *arguments], input=stdin, capture_output=True, cwd=cwd
    )


def failed_as_a_failure(label: str, done: subprocess.CompletedProcess, error: str) -> list[str]:
    """A failure of the adapter: exit code 1, nothing on standard output, and the named error
    in the traceback on standard error."""
    problems = []
    if done.returncode != 1:
        problems.append(f"{label}: exit code {done.returncode}, expected 1")
    if done.stdout:
        problems.append(f"{label}: wrote to standard output: {done.stdout[:200]!r}")
    if b"Traceback" not in done.stderr or error.encode() not in done.stderr:
        problems.append(f"{label}: no traceback naming {error} on standard error: {done.stderr[-300:]!r}")
    return problems


# Fixtures.


def expected_dir(entry: dict) -> Path:
    path = FIXTURES_DIR / entry["path"]
    return (path.parent if entry["scope"] == "file" else path) / fixtures.EXPECTED


def checked(path: Path, scope: str) -> rules.Report:
    return rules.check_file(path) if scope == "file" else rules.check_folder(path)


def notice(name: str, steward: str, claim: str, path: str) -> str:
    return (
        f'values.md: "{name}", vouched for by {steward} ({claim}), from {path}, '
        "is placed in this conversation by a hook and not in the system prompt."
    )


def placed_wrapper(label: str, result: dict | None, wrapper: bytes, message: str) -> list[str]:
    """The answer holds exactly the wrapper, for SessionStart, with the notice and nothing else."""
    if result is None:
        return [f"{label}: emitted nothing"]
    problems = []
    specific = result.get("hookSpecificOutput", {})
    if set(result) != {"hookSpecificOutput", "systemMessage"}:
        problems.append(f"{label}: answer has the keys {sorted(result)}")
    if set(specific) != {"hookEventName", "additionalContext"} or specific["hookEventName"] != "SessionStart":
        problems.append(f"{label}: hookSpecificOutput is {json.dumps(specific)[:200]}")
    elif specific["additionalContext"].encode("utf-8") != wrapper:
        problems.append(f"{label}: the text differs from the expected wrapper")
    if result.get("systemMessage") != message:
        problems.append(f"{label}: systemMessage is {result.get('systemMessage')!r}")
    return problems


def told_only(label: str, result: dict | None, message: str) -> list[str]:
    if result != {"systemMessage": message}:
        return [f"{label}: expected only the message {message!r}, got {json.dumps(result)[:400]}"]
    return []


def write_package(directory: Path, name: str, body: str, steward: str = "Test Steward", extra: str = "") -> Path:
    directory.mkdir(parents=True)
    path = directory / "VALUES.md"
    path.write_text(
        f"---\nname: {name}\ndescription: Built by the adapter's tests.\n"
        f"steward:\n  name: {steward}\n  claim: individual\n{extra}---\n{body}\n",
        encoding="utf-8",
    )
    return path


@dataclass(frozen=True)
class Built:
    path: Path
    wrapper: str
    reminder: str


def built_package(directory: Path, name: str, every_tokens: int, core: str = "Keep it brief.") -> Built:
    """A package with a chosen interval, and its texts as the checker renders them."""
    body = f"## Core\n\n{core}\n\n## More\n\nAnd be kind."
    extra = f"persistence:\n  reinject:\n    every-tokens: {every_tokens}\n"
    path = write_package(directory / name, name, body, extra=extra)
    report = rules.check_file(path)
    if report.outcome != rules.VALID:
        raise AssertionError(f"the package built for the tests is {report.outcome}: {report.rules}")
    return Built(path, render.wrapper(name, "Test Steward", report.body), render.reminder(name, report.core))


def reminded(label: str, result: dict | None, reminder: str) -> list[str]:
    """The answer holds exactly the reminder, for UserPromptSubmit, and tells the user nothing."""
    if result != {"hookSpecificOutput": {"hookEventName": PROMPT, "additionalContext": reminder}}:
        return [f"{label}: expected the reminder, got {json.dumps(result)[:300]}"]
    return []


def nothing(label: str, result: dict | None) -> list[str]:
    if result is not None:
        return [f"{label}: expected nothing, got {json.dumps(result)[:300]}"]
    return []


def warned(label: str, result: dict | None, name: str) -> list[str]:
    message = (
        f'values.md: "{name}" is not in this conversation as far as its transcript shows, '
        "so no reminder was placed. Start a new session to place it."
    )
    return told_only(label, result, message)


def decide(directory: Path, package_path: Path, entries: list, prompt_id: str = NOW) -> dict | None:
    """What the hook answers at a user message, with the transcript holding the entries."""
    return run_hook(package_path, user_prompt(write_transcript(directory, entries), prompt_id))


# The checks.


def check_wrapper_on_every_valid_fixture() -> list[str]:
    """Every valid fixture's wrapper is placed exactly, unless it is over the cap counted in
    UTF-16 units, as `valid/limits-in-code-points` is: that one is refused."""
    problems = []
    refused = 0
    with tempfile.TemporaryDirectory() as scratch:
        no_transcript = Path(scratch) / "none.jsonl"
        for entry in PACKAGES:
            if entry["outcome"] != rules.VALID:
                continue
            with fixtures._built(FIXTURES_DIR, entry) as built:
                wrapper = (expected_dir(entry) / "wrapper.txt").read_bytes()
                frontmatter = checked(built, entry["scope"]).frontmatter
                name, steward = frontmatter["name"], frontmatter["steward"]
                if not wrapper.decode("utf-8").startswith(f'<value-system name="{name}" steward="'):
                    problems.append(f"{entry['path']}: the expected wrapper does not begin with the opening tag searched for")
                message = notice(name, steward["name"], steward["claim"], str(built))
                size = units(wrapper.decode("utf-8"))
                if size > 10_000:
                    refused += 1
                    message = f'values.md: "{name}" was not placed: its wrapper is {size:,} UTF-16 code units, over Claude Code\'s cap of 10,000.'
                for source in hooks.PLACED_ALWAYS:
                    result = run_hook(built, session_start(source, no_transcript))
                    label = f"{entry['path']}, {source}"
                    if size > 10_000:
                        problems += told_only(label, result, message)
                    else:
                        problems += placed_wrapper(label, result, wrapper, message)
    if refused != 1:
        problems.append(f"{refused} valid fixtures have a wrapper over the cap; this check was written for one")
    return problems


def check_resume_and_fork() -> list[str]:
    other = render.wrapper("other", "Other Steward", "Be kind.")
    start = "SessionStart"
    cases = {
        "no wrapper": ([user("hello")], True),
        "the wrapper after the boundary": (
            [hook_output(start, SMALLEST_WRAPPER), user("a"), boundary(), user("summary"), hook_output(start, SMALLEST_WRAPPER)],
            False,
        ),
        "the wrapper and no boundary": ([hook_output(start, SMALLEST_WRAPPER), user("a")], False),
        "the wrapper only before the boundary": ([hook_output(start, SMALLEST_WRAPPER), user("a"), boundary(), user("summary")], True),
        "only another package's wrapper": ([hook_output(start, other), user("a")], True),
        "the wrapper only in a tool result": ([user("read it"), tool_result(SMALLEST_WRAPPER)], True),
        "the wrapper only in a tool result's text block": (
            [user("read it"), tool_result([{"type": "text", "text": SMALLEST_WRAPPER}])],
            True,
        ),
        "the wrapper only typed by the user": ([user(SMALLEST_WRAPPER)], True),
        "the wrapper only in a subagent's entry": ([hook_output(start, SMALLEST_WRAPPER, sidechain=True), user("a")], True),
        "the wrapper, then a subagent's boundary": (
            [hook_output(start, SMALLEST_WRAPPER), user("a"), {**boundary(), "isSidechain": True}],
            False,
        ),
    }
    message = notice(SMALLEST_NAME, "Sample Steward", "individual", str(SMALLEST))
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        for case, (entries, emits) in cases.items():
            path = write_transcript(Path(scratch), entries)
            for source in hooks.PLACED_IF_ABSENT:
                result = run_hook(SMALLEST, session_start(source, path))
                label = f"{source}, {case}"
                if emits:
                    problems += placed_wrapper(label, result, SMALLEST_WRAPPER.encode(), message)
                elif result is not None:
                    problems.append(f"{label}: expected nothing, got {json.dumps(result)[:200]}")
    return problems


def check_unknown_source_and_event() -> list[str]:
    with tempfile.TemporaryDirectory() as scratch:
        path = Path(scratch) / "none.jsonl"
        sideways = run_hook(SMALLEST, session_start("sideways", path))
        tool = run_hook(SMALLEST, json.dumps({"hook_event_name": "PreToolUse", "transcript_path": str(path)}).encode())
    return told_only(
        "source sideways",
        sideways,
        f'values.md: "{SMALLEST_NAME}" was not placed: the session started in a way this adapter does not know.',
    ) + told_only(
        "event PreToolUse",
        tool,
        f'values.md: "{SMALLEST_NAME}" was not placed: this adapter does not handle the hook event it was run for.',
    )


def check_bad_hook_input() -> list[str]:
    cases = {
        "not JSON": b"not json",
        "not an object": b"[]",
        "no hook_event_name": b'{"source": "startup", "transcript_path": "/none.jsonl"}',
        "hook_event_name not a string": b'{"hook_event_name": 7}',
        "no source": b'{"hook_event_name": "SessionStart", "transcript_path": "/none.jsonl"}',
        "no transcript_path": b'{"hook_event_name": "SessionStart", "source": "startup"}',
    }
    problems = []
    for case, raw in cases.items():
        problems += failed_as_a_failure(case, run_module(["hook", str(SMALLEST)], raw), "BadInput")
        problems += failed_as_a_failure(f"preamble, {case}", run_module(["preamble", str(FIRST), str(SECOND)], raw), "BadInput")
    return problems


def check_refusals() -> list[str]:
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        no_transcript = Path(scratch) / "none.jsonl"
        for entry in PACKAGES:
            if entry["outcome"] == rules.VALID:
                continue
            with fixtures._built(FIXTURES_DIR, entry) as built:
                if entry["outcome"] == rules.INVALID:
                    broken = ", ".join(sorted(entry["rules"], key=lambda rule: int(rule[1:])))
                    reason = f'it breaks {broken}; run "{CHECKER_COMMAND}" on it from the checkout for the details'
                else:
                    version = checked(built, entry["scope"]).spec_version
                    reason = f"it targets version {version} of the standard, and this adapter implements 0.1"
                result = run_hook(built, session_start("startup", no_transcript))
                problems += told_only(entry["path"], result, f'values.md: "{built}" was not placed: {reason}.')

        missing = Path(scratch) / "nowhere" / "VALUES.md"
        result = run_hook(missing, session_start("startup", no_transcript))
        problems += told_only("a missing path", result, f'values.md: "{missing}" was not placed: the path does not exist.')

        deep = Path(scratch) / "deep"
        shutil.copytree(SMALLEST.parent, deep, ignore=shutil.ignore_patterns(fixtures.EXPECTED))
        (deep / ".mcp.json").write_text("[" * 200_000 + "]" * 200_000, encoding="utf-8")
        result = run_hook(deep, session_start("startup", no_transcript))
        reason = f"the checker could not judge it: {deep / '.mcp.json'} is nested too deeply for this checker to read"
        problems += told_only("a .mcp.json nested too deeply", result, f'values.md: "{deep}" was not placed: {reason}.')
    return problems


def units(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def check_size_cap() -> list[str]:
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        no_transcript = Path(scratch) / "none.jsonl"
        body = "## Core\n\nBe kind.\n\n## More\n\n" + "\U0001f600" * 4500
        wide = write_package(Path(scratch) / "wide", "wide", body, steward="Wide Steward")
        wrapper = render.wrapper("wide", "Wide Steward", body)
        if not (len(wrapper) <= 10_000 < units(wrapper)):
            problems.append(f"the built wrapper is {len(wrapper)} code points and {units(wrapper)} units")
        result = run_hook(wide, session_start("startup", no_transcript))
        problems += told_only(
            "a wrapper over the cap",
            result,
            f'values.md: "wide" was not placed: its wrapper is {units(wrapper):,} UTF-16 code units, '
            "over Claude Code's cap of 10,000.",
        )

    # A message over the cap is a failure, never emitted. Only the version a package targets
    # can make one: it can be thousands of digits long within the frontmatter's 8,000
    # characters, and is named in full beside a path that can be 4,096 characters long.
    if messages.measured("x" * 10_000) != "x" * 10_000:
        problems.append("a message of exactly 10,000 units was changed")
    for over in ("x" * 10_001, "\U0001f600" * 5_001):
        try:
            hooks.answer("SessionStart", message=over)
            problems.append(f"a message of {units(over)} units was answered")
        except messages.MessageOverCap:
            pass

    # The longest message of each kind. A path that can be opened is at most 4,096 bytes on
    # Linux (PATH_MAX), and so at most 4,096 UTF-16 units, and `config` refuses a longer one.
    name = "a" * 64
    steward = "\U0001f600" * 100
    path = "/" + "p" * 4095
    every_rule = sorted({code.split(":")[0] for code in rules.DETAIL_CODES}, key=lambda rule: int(rule[1:]))
    longest = {
        "notice": messages.notice(name, steward, "organization", path),
        "refusal, rules": messages.refusal(path, messages.breaks_see_checker(every_rule)),
        "refusal, version": messages.refusal(path, messages.unsupported("1" * 64 + ".0")),
        "refusal, not judged": messages.refusal(
            path, messages.not_judged(f"{path}/.mcp.json is nested too deeply for this checker to read")
        ),
        "refusal, no path": messages.refusal(path, messages.PATH_MISSING),
        "refusal, over the cap": messages.refusal(name, messages.over_cap("wrapper", 99_999_999)),
        "unknown source": messages.refusal(name, messages.UNKNOWN_SOURCE),
        "event not handled": messages.refusal(name, messages.UNHANDLED_EVENT),
        "no placement": messages.no_placement(name),
        "preamble, a package not placed": messages.preamble_refusal(messages.refused_in_list(path)),
        "preamble, two names": messages.preamble_refusal(messages.same_name(name)),
        "preamble, over the cap": messages.preamble_refusal(messages.preamble_over_cap(99_999_999)),
        "preamble, unknown source": messages.preamble_refusal(messages.UNKNOWN_SOURCE),
        "preamble, event not handled": messages.preamble_refusal(messages.UNHANDLED_EVENT),
    }
    for kind, message in longest.items():
        if units(message) > 10_000:
            problems.append(f"the longest {kind} message is {units(message)} units")
    if "V10" not in every_rule or len(longest["notice"]) < 4096:
        problems.append("the longest messages were not built from the longest parts")
    return problems


def check_transcript_reading() -> list[str]:
    start = "SessionStart"
    message = notice(SMALLEST_NAME, "Sample Steward", "individual", str(SMALLEST))
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        result = run_hook(SMALLEST, session_start("resume", directory / "none.jsonl"))
        problems += placed_wrapper("a missing transcript", result, SMALLEST_WRAPPER.encode(), message)

        unfinished = json.dumps(hook_output(start, SMALLEST_WRAPPER))
        path = write_transcript(directory, [user("a")], unfinished=unfinished)
        result = run_hook(SMALLEST, session_start("resume", path))
        problems += placed_wrapper("a whole last line without a line feed", result, SMALLEST_WRAPPER.encode(), message)

        path = write_transcript(directory, [hook_output(start, SMALLEST_WRAPPER)], unfinished='{"type": "us')
        result = run_hook(SMALLEST, session_start("resume", path))
        if result is not None:
            problems.append(f"a part line after the wrapper: expected nothing, got {json.dumps(result)[:200]}")

        broken = {
            "a line that is not JSON": [user("a"), '{"type": "us', user("b")],
            "a line that is not an object": [user("a"), "[1]"],
            "an empty line": [user("a"), ""],
            "hook output content that is a string": [{**hook_output(start), "attachment": {"type": "hook_additional_context", "content": "text"}}],
            "hook output content holding a number": [hook_output(start, 1)],
        }
        for case, entries in broken.items():
            path = write_transcript(directory, entries)
            done = run_module(["hook", str(SMALLEST)], session_start("resume", path))
            problems += failed_as_a_failure(case, done, "Unreadable")
    return problems


# The reminder at a user message.

INTERVALS = {  # the valid fixtures that set persistence.reinject.every-tokens; the rest take 5,000
    "valid/every-field/VALUES.md": 8_000,
    "valid/bounds-minimum/VALUES.md": 1_000,
    "valid/bounds-maximum-lengths/VALUES.md": 1_000_000,
}


def check_first_reminder_on_every_valid_fixture() -> list[str]:
    """For each valid fixture, counted text of four times its interval less one character
    after its wrapper gives nothing, and one character more gives exactly its expected
    reminder. `bounds-maximum-lengths`, at 1,000,000 tokens, needs two transcripts of about
    four megabytes: the only end-to-end test of the largest interval."""
    problems = []
    setting = set()
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        for entry in PACKAGES:
            if entry["outcome"] != rules.VALID:
                continue
            with fixtures._built(FIXTURES_DIR, entry) as built:
                reinject = checked(built, entry["scope"]).frontmatter.get("persistence", {}).get("reinject", {})
                if "every-tokens" in reinject:
                    setting.add(entry["path"])
                wrapper = (expected_dir(entry) / "wrapper.txt").read_bytes().decode("utf-8")
                reminder = (expected_dir(entry) / "reminder.txt").read_bytes().decode("utf-8")
                due = 4 * INTERVALS.get(entry["path"], 5_000)
                for size in (due - 1, due):
                    result = decide(directory, built, [hook_output(START, wrapper), user("x" * size), user("go on", NOW)])
                    label = f"{entry['path']}, {size:,} characters"
                    problems += reminded(label, result, reminder) if size == due else nothing(label, result)
    if setting != set(INTERVALS):
        problems.append(f"the valid fixtures that set every-tokens are {sorted(setting)}, not {sorted(INTERVALS)}")
    return problems


def check_interval() -> list[str]:
    """A package built with `every-tokens: 1000` is due at 4,000 characters and not at 3,999."""
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        brief = built_package(directory, "brief", 1_000)
        for size in (3_999, 4_000):
            result = decide(directory, brief.path, [hook_output(START, brief.wrapper), user("x" * size)])
            label = f"{size:,} characters"
            problems += reminded(label, result, brief.reminder) if size == 4_000 else nothing(label, result)
    return problems


def check_own_reminder_not_counted() -> list[str]:
    """After a reminder, the next falls four times the interval after the user message the
    reminder went with, counting that message and not the reminder."""
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        brief = built_package(directory, "brief", 1_000)
        for size in (3_899, 3_900):
            entries = [hook_output(START, brief.wrapper), user("y" * 100), hook_output(PROMPT, brief.reminder), said(size)]
            result = decide(directory, brief.path, entries)
            label = f"a message of 100 characters, the reminder, and {size:,} characters"
            problems += reminded(label, result, brief.reminder) if size == 3_900 else nothing(label, result)
    return problems


def check_count_restarts() -> list[str]:
    """The count starts again at the user message a reminder went with, after a wrapper placed
    at a compaction, and after a wrapper placed later than a reminder."""
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        brief = built_package(directory, "brief", 1_000)
        wrapper, reminder = hook_output(START, brief.wrapper), hook_output(PROMPT, brief.reminder)
        cases = {
            "after a reminder": lambda size: [
                wrapper, user("x" * 5_000, "prompt-1"), user("y" * 100, "prompt-2"), reminder, said(size - 100),
            ],
            "after a wrapper placed at a compaction": lambda size: [
                wrapper, user("x" * 5_000, "prompt-1"), boundary(), user("s" * 3_000), wrapper, user("y" * size, "prompt-2"),
            ],
            "after a wrapper placed later than a reminder": lambda size: [
                wrapper, user("y" * 100, "prompt-1"), reminder, said(5_000), wrapper, user("z" * size, "prompt-2"),
            ],
        }  # fmt: skip
        for case, entries in cases.items():
            for size in (3_999, 4_000):
                result = decide(directory, brief.path, entries(size))
                label = f"{case}, {size:,} characters"
                problems += reminded(label, result, brief.reminder) if size == 4_000 else nothing(label, result)
    return problems


def check_what_is_counted() -> list[str]:
    """Each kind of counted text adds exactly its characters, so the same number spread over
    any of them gives the same decision at the threshold; what is not counted adds nothing."""
    other = render.wrapper("other", "Other Steward", "Be kind.")
    call = {"command": "ls é", "n": 1}
    counted = {
        "a string prompt": (user("x" * 100), 100),
        "text blocks": (user([{"type": "text", "text": "x" * 60}, {"type": "text", "text": "y" * 40}]), 100),
        "a string tool result": (tool_result("x" * 100), 100),
        "a tool result of text blocks": (
            tool_result([{"type": "text", "text": "x" * 70}, {"type": "text", "text": "y" * 30}]),
            100,
        ),
        "assistant text": (said(100), 100),
        "thinking": (assistant({"type": "thinking", "thinking": "x" * 100, "signature": "s" * 500}), 100),
        "a tool call's input, as compact JSON": (
            assistant({"type": "tool_use", "id": "tool-1", "name": "Bash", "input": call}),
            len('{"command":"ls é","n":1}'),
        ),
        "another package's wrapper": (hook_output(START, other), len(other)),
        "another hook's strings": (hook_output(PROMPT, "abc", "de"), 5),
        "the preamble": (hook_output(START, TWO_PREAMBLE), len(TWO_PREAMBLE)),
        "characters outside the Basic Multilingual Plane, one each": (user("\U0001f600" * 100), 100),
    }
    image = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "x" * 5_000}}
    uncounted = {
        "metadata": {**user(""), "cwd": "/" * 5_000, "toolUseResult": {"stdout": "x" * 5_000}},
        "a system entry": {"isSidechain": False, "type": "system", "subtype": "informational", "content": "x" * 5_000},
        "another kind of attachment": {
            "isSidechain": False,
            "type": "attachment",
            "attachment": {"type": "hook_success", "content": "x" * 5_000, "stdout": "x" * 5_000},
        },
        "an entry of a kind not known": {"type": "last-prompt", "lastPrompt": "x" * 5_000},
        "an image block": user([image]),
        "an image in a tool result": tool_result([image]),
        "another kind of assistant block": assistant({"type": "redacted_thinking", "data": "x" * 5_000}),
        "a subagent's user entry": {**user("x" * 5_000), "isSidechain": True},
        "a subagent's assistant entry": {**said(5_000), "isSidechain": True},
        "a subagent's hook output": hook_output(PROMPT, "x" * 5_000, sidechain=True),
    }
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        brief = built_package(directory, "brief", 1_000)
        wrapper = hook_output(START, brief.wrapper)
        for case, (entry, size) in counted.items():
            for filler in (3_999 - size, 4_000 - size):
                result = decide(directory, brief.path, [wrapper, entry, user("f" * filler)])
                label = f"{case} and {filler:,} more characters"
                problems += reminded(label, result, brief.reminder) if filler == 4_000 - size else nothing(label, result)

        spread = sum(size for _, size in counted.values())
        if spread >= 3_999:
            problems.append(f"the counted parts hold {spread:,} characters together; this check was written for fewer than 3,999")
        together = [entry for entry, _ in counted.values()]
        for filler in (3_999 - spread, 4_000 - spread):
            result = decide(directory, brief.path, [wrapper, *together, user("f" * filler)])
            label = f"every counted part and {filler:,} more characters"
            problems += reminded(label, result, brief.reminder) if filler == 4_000 - spread else nothing(label, result)

        for case, entry in uncounted.items():
            problems += nothing(case, decide(directory, brief.path, [wrapper, entry, user("f" * 3_999)]))
        result = decide(directory, brief.path, [wrapper, *uncounted.values(), user("f" * 4_000)])
        problems += reminded("everything not counted and 4,000 characters", result, brief.reminder)
    return problems


def check_window() -> list[str]:
    """The prompt being submitted is not counted, nor is anything written after its entry, and
    an entry outside the window is not read; with the prompt's entry not yet written, the
    window runs to the end of the file."""
    other_reminder = render.reminder("other", "Be kind.")
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        brief = built_package(directory, "brief", 1_000)
        before = [hook_output(START, brief.wrapper), user("x" * 3_999)]
        held_back = {
            "the prompt being submitted": [*before, user("y" * 100, NOW)],
            "another package's reminder after the prompt's entry": [
                *before, user("y", NOW), hook_output(PROMPT, other_reminder),
            ],
            "the rest of the prompt's turn": [*before, user("y", NOW), said(100), tool_result("z" * 100, NOW)],
            "an entry of the wrong shape after the prompt's entry": [*before, user("y", NOW), user(7)],
            "an entry of the wrong shape before the boundary": [user(7), boundary(), *before],
        }  # fmt: skip
        for case, entries in held_back.items():
            try:
                problems += nothing(case, decide(directory, brief.path, entries))
            except transcript.Unreadable as error:
                problems.append(f"{case}: an entry outside the window was read: {error}")
        to_the_end = {
            "the prompt's entry not yet written": [*before, user("y", "prompt-2")],
            "another hook's output and no prompt entry": [*before, hook_output(PROMPT, "z")],
        }
        for case, entries in to_the_end.items():
            problems += reminded(case, decide(directory, brief.path, entries), brief.reminder)
    return problems


def check_two_packages_at_one_boundary() -> list[str]:
    """Each package decides from the counts as they stood before any reminder at this
    boundary: both emit when both are due, and a reminder that takes another package to its
    interval makes it due at the next boundary and not at this one."""
    smallest_reminder = (SMALLEST.parent / fixtures.EXPECTED / "reminder.txt").read_bytes().decode("utf-8")
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        brief = built_package(directory, "brief", 1_000)
        wrappers = [hook_output(START, brief.wrapper), hook_output(START, SMALLEST_WRAPPER)]

        both = [*wrappers, user("x" * 20_000), user("go", NOW)]
        problems += reminded("both due, sample", decide(directory, SMALLEST, both), smallest_reminder)
        problems += reminded("both due, brief", decide(directory, brief.path, both), brief.reminder)

        # Only brief is due. Its reminder, written after the prompt's entry, takes sample to
        # exactly 20,000 characters, counting the prompt.
        short = 20_000 - len("go") - len(brief.reminder)
        now = [*wrappers, user("x" * short), user("go", NOW), hook_output(PROMPT, brief.reminder)]
        problems += reminded("only brief due, brief", decide(directory, brief.path, now), brief.reminder)
        problems += nothing("only brief due, sample", decide(directory, SMALLEST, now))
        after = [*now, user("again", "prompt-next")]
        result = decide(directory, SMALLEST, after, "prompt-next")
        problems += reminded("the next boundary, sample", result, smallest_reminder)
        problems += nothing("the next boundary, brief", decide(directory, brief.path, after, "prompt-next"))
    return problems


def check_no_placement() -> list[str]:
    """With no placement of the package in the window, never a reminder: nothing below four
    times the interval, and from there the warning with no text."""
    other = render.wrapper("other", "Other Steward", "Be kind.")
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        brief = built_package(directory, "brief", 1_000)
        problems += nothing("a missing transcript", run_hook(brief.path, user_prompt(directory / "none.jsonl")))
        typed = len(brief.wrapper) + len(brief.reminder)
        cases = {
            "no placement at all": lambda size: [user("x" * size)],
            "the wrapper only before the boundary": lambda size: [
                hook_output(START, brief.wrapper), user("a"), boundary(), user("x" * size),
            ],
            "the texts only typed and in a tool result": lambda size: [
                user(brief.wrapper), tool_result(brief.reminder), user("x" * (size - typed)),
            ],
            "another package's wrapper only": lambda size: [hook_output(START, other), user("x" * (size - len(other)))],
            "the wrapper only in a subagent's entry": lambda size: [
                hook_output(START, brief.wrapper, sidechain=True), user("x" * size),
            ],
        }  # fmt: skip
        for case, entries in cases.items():
            for size in (3_999, 4_000):
                result = decide(directory, brief.path, entries(size))
                label = f"{case}, {size:,} characters"
                problems += warned(label, result, "brief") if size == 4_000 else nothing(label, result)
    return problems


def check_reminder_without_prompt() -> list[str]:
    """Claude Code writes a prompt's entry before its hooks' outputs, so a reminder with no
    user entry before it in the window is not a transcript the adapter can read."""
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        brief = built_package(directory, "brief", 1_000)
        reminder = hook_output(PROMPT, brief.reminder)
        cases = {
            "a reminder first in the transcript": [reminder, said(5_000)],
            "a reminder first after the boundary": [user("a"), boundary(), reminder, said(5_000)],
            "a reminder after only a subagent's user entry": [{**user("a"), "isSidechain": True}, reminder, said(5_000)],
        }
        for case, entries in cases.items():
            done = run_module(["hook", str(brief.path)], user_prompt(write_transcript(directory, entries)))
            problems += failed_as_a_failure(case, done, "Unreadable")
    return problems


def check_reminder_reading_failures() -> list[str]:
    """An entry of a counted kind whose fields do not have the observed shapes fails the run,
    wherever it is in the window."""
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        brief = built_package(directory, "brief", 1_000)
        wrapper = hook_output(START, brief.wrapper)
        call = {"type": "tool_use", "id": "tool-1", "name": "Bash", "input": "ls"}
        broken = {
            "a user entry whose content is a number": [wrapper, user(7)],
            "the same, before the wrapper": [user(7), wrapper],
            "a user entry without a message": [wrapper, {"isSidechain": False, "type": "user", "promptId": "prompt-1"}],
            "a user entry holding a block that is not an object": [wrapper, user(["text"])],
            "a user text block without text": [wrapper, user([{"type": "text"}])],
            "a tool result whose content is a number": [wrapper, tool_result(7)],
            "a tool result without content": [wrapper, user([{"type": "tool_result", "tool_use_id": "tool-1"}])],
            "a tool result's text block whose text is a number": [wrapper, tool_result([{"type": "text", "text": 7}])],
            "an assistant text block without text": [wrapper, assistant({"type": "text"})],
            "an assistant entry whose content is a string": [wrapper, {**said(1), "message": {"role": "assistant", "content": "hi"}}],
            "a thinking block without thinking": [wrapper, assistant({"type": "thinking", "signature": "s"})],
            "a tool call whose input is a string": [wrapper, assistant(call)],
        }
        for case, entries in broken.items():
            done = run_module(["hook", str(brief.path)], user_prompt(write_transcript(directory, entries)))
            problems += failed_as_a_failure(case, done, "Unreadable")
    return problems


def check_bad_prompt_input() -> list[str]:
    cases = {
        "no prompt_id": b'{"hook_event_name": "UserPromptSubmit", "transcript_path": "/none.jsonl"}',
        "prompt_id not a string": b'{"hook_event_name": "UserPromptSubmit", "transcript_path": "/none.jsonl", "prompt_id": 7}',
        "no transcript_path": b'{"hook_event_name": "UserPromptSubmit", "prompt_id": "prompt-1"}',
    }
    problems = []
    for case, raw in cases.items():
        problems += failed_as_a_failure(case, run_module(["hook", str(SMALLEST)], raw), "BadInput")
    return problems


# Several value systems, and the printed configuration.

PREAMBLE_REFUSED = "values.md: the preamble was not placed: "


def preambled(label: str, result: dict | None, preamble: str) -> list[str]:
    """The answer holds exactly the preamble, for SessionStart, and tells the user nothing."""
    if result != {"hookSpecificOutput": {"hookEventName": START, "additionalContext": preamble}}:
        return [f"{label}: expected the preamble, got {json.dumps(result)[:300]}"]
    return []


def naming(names: list[str]) -> str:
    """The expected preamble for these names, made from the fixture's, which names two."""
    return TWO_PREAMBLE.replace("first-sample, second-sample", ", ".join(names))


def check_preamble() -> list[str]:
    """The preamble names the packages in the order given, on the wrapper's rule, recognised by
    a hook output string that begins with its opening tag and a line feed, whatever it names."""
    paths = [str(FIRST), str(SECOND)]
    problems = []
    if not TWO_PREAMBLE.startswith(hooks.PREAMBLE_OPENING) or naming(["second-sample", "first-sample"]) == TWO_PREAMBLE:
        problems.append("the expected preamble does not begin with the opening searched for, or does not name the two")
    other = naming(["third-sample", "fourth-sample"])
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        none = directory / "none.jsonl"
        for source in hooks.PLACED_ALWAYS:
            problems += preambled(source, hooks.preamble(paths, session_start(source, none)), TWO_PREAMBLE)
        result = hooks.preamble(paths[::-1], session_start("startup", none))
        problems += preambled("the other order", result, naming(["second-sample", "first-sample"]))

        cases = {
            "no preamble": ([user("hello")], True),
            "the preamble after the boundary": (
                [hook_output(START, TWO_PREAMBLE), user("a"), boundary(), user("summary"), hook_output(START, TWO_PREAMBLE)],
                False,
            ),
            "the preamble and no boundary": ([hook_output(START, TWO_PREAMBLE), user("a")], False),
            "a preamble naming other packages": ([hook_output(START, other), user("a")], False),
            "the preamble only before the boundary": ([hook_output(START, TWO_PREAMBLE), user("a"), boundary(), user("s")], True),
            "the preamble only in a tool result": ([user("read it"), tool_result(TWO_PREAMBLE)], True),
            "the preamble only in a subagent's entry": ([hook_output(START, TWO_PREAMBLE, sidechain=True), user("a")], True),
            "the opening tag without its line feed": ([hook_output(START, "<value-systems> and more"), user("a")], True),
        }
        for case, (entries, emits) in cases.items():
            path = write_transcript(directory, entries)
            for source in hooks.PLACED_IF_ABSENT:
                result = hooks.preamble(paths, session_start(source, path))
                label = f"{source}, {case}"
                problems += preambled(label, result, TWO_PREAMBLE) if emits else nothing(label, result)

        told = {
            "a user message": (user_prompt(none), messages.UNHANDLED_EVENT),
            "source sideways": (session_start("sideways", none), messages.UNKNOWN_SOURCE),
        }
        for case, (raw, reason) in told.items():
            problems += told_only(case, hooks.preamble(paths, raw), f"{PREAMBLE_REFUSED}{reason}.")
    return problems


def check_preamble_refusals() -> list[str]:
    """Packages with 64-character names, as many as it takes for the rendered preamble to pass
    10,000 UTF-16 units, are refused as over the cap, and one fewer is placed. A list holding a
    package that is refused, or two packages with one name, is refused."""
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        none = directory / "none.jsonl"
        names: list[str] = []
        while not names or units(render.preamble(names)) <= 10_000:
            names.append(f"p{len(names):03d}-" + "n" * 59)
        if len(names[0]) != 64:
            problems.append(f"the names built are {len(names[0])} characters long, not 64")
        paths = [str(write_package(directory / name, name, "Be kind.")) for name in names]
        over = units(render.preamble(names))
        result = hooks.preamble(paths, session_start("startup", none))
        reason = f"it is {over:,} UTF-16 code units, over Claude Code's cap of 10,000"
        problems += told_only(f"{len(names)} packages", result, f"{PREAMBLE_REFUSED}{reason}.")
        fewer = hooks.preamble(paths[:-1], session_start("startup", none))
        problems += preambled(f"{len(names) - 1} packages", fewer, naming(names[:-1]))

        missing = str(directory / "nowhere")
        refused = {
            "a list holding an invalid package": ([str(FIRST), str(SEVERAL_RULES)], f'"{SEVERAL_RULES}" was not placed'),
            "a list holding a missing path": ([missing, str(FIRST)], f'"{missing}" was not placed'),
            "two refused: the first is named": (
                [str(FIRST), str(SEVERAL_RULES), missing],
                f'"{SEVERAL_RULES}" was not placed',
            ),
            "two packages with one name": ([str(FIRST), str(SECOND), str(FIRST)], 'two of its packages are named "first-sample"'),
        }
        for case, (given, reason) in refused.items():
            for raw in (session_start("startup", none), user_prompt(none)):
                result = hooks.preamble(given, raw)
                problems += told_only(f"{case}, {json.loads(raw)['hook_event_name']}", result, f"{PREAMBLE_REFUSED}{reason}.")
    return problems


def configured_command(kind: str, paths: list[str]) -> str:
    """The command `config` is expected to print, spelled out here."""
    return (
        f"uv run --no-sync --offline --project {shlex.quote(str(ADAPTER_DIR))} python -B -P -m claude_code_adapter "
        f"{kind} {' '.join(shlex.quote(path) for path in paths)}"
    )


def shaped(label: str, printed: dict, paths: list[str]) -> list[str]:
    """Exactly the configuration expected for the packages, in order, and nothing else in it."""
    hook_entries = [{"type": "command", "command": configured_command("hook", [path]), "timeout": 30} for path in paths]
    preamble = [{"type": "command", "command": configured_command("preamble", paths), "timeout": 30}]
    expected = {
        "hooks": {
            "SessionStart": [{"hooks": [*(preamble if len(paths) > 1 else []), *hook_entries]}],
            "UserPromptSubmit": [{"hooks": hook_entries}],
        }
    }
    if printed != expected:
        return [f"{label}: the configuration is {json.dumps(printed)[:600]}"]
    return []


def check_config_shape() -> list[str]:
    """One package gives one entry on each event and no preamble; three give the preamble
    first and then the three in order. No matcher, a timeout of 30 everywhere, nothing on
    standard output but the JSON, and each package's details on standard error."""
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        tuned = write_package(
            directory / "tuned",
            "tuned",
            "Be kind.",
            extra="version: 2.0.0\nmodels:\n  - provider: some-provider\n    base: some/base\n    adapter: some://adapter\n",
        )
        every_field = FIXTURES_DIR / "valid" / "every-field" / "VALUES.md"
        three = [str(every_field), str(FIRST), str(tuned)]
        cases = {  # the arguments, and the absolute paths expected
            "one package": ([str(SMALLEST)], [str(SMALLEST)]),
            "three packages": (three, three),
            "a relative path": (["valid/smallest/VALUES.md"], [str(SMALLEST)]),
        }
        for case, (given, paths) in cases.items():
            done = run_module(["config", *given], b"", cwd=FIXTURES_DIR)
            if done.returncode != 0:
                problems.append(f"{case}: exit code {done.returncode}, standard error {done.stderr[-300:]!r}")
                continue
            try:
                printed = json.loads(done.stdout)
            except ValueError as error:
                problems.append(f"{case}: standard output is not JSON alone ({error}): {done.stdout[:300]!r}")
                continue
            problems += shaped(case, printed, paths)
            shown = done.stderr.decode("utf-8")
            for number, path in enumerate(paths, start=1):
                frontmatter = rules.check_file(Path(path) / "VALUES.md" if Path(path).is_dir() else Path(path)).frontmatter
                steward = frontmatter["steward"]
                models = [
                    f"provider {model['provider']}, base {model['base']}, prompt {model.get('prompt', 'required')}"
                    for model in frontmatter.get("models", [])
                ]
                expected = [
                    f"{number}. {frontmatter['name']}\n",
                    f"   description: {frontmatter['description']}\n",
                    f"   version: {frontmatter.get('version', 'none')}\n",
                    f"   steward: {steward['name']} ({steward['claim']})" + (f", {steward['url']}\n" if "url" in steward else "\n"),
                    f"   path: {path}\n",
                    f"   models: {'; '.join(models) or 'none'}\n",
                ]
                for line in expected:
                    if line not in shown:
                        problems.append(f"{case}: standard error does not show {line!r}")
            if case == "three packages" and "prompt required" not in shown:
                problems.append("tuned's model, which has no prompt field, is not shown with the default, required")
    return problems


def check_config_refusals() -> list[str]:
    """Each refusal exits 1 with its reason on standard error and nothing on standard output.
    The paths holding a line break are real packages, so the line break is the only reason."""
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        feed, carriage = directory / "line\nfeed", directory / "carriage\rreturn"
        for where in (feed, carriage):
            shutil.copytree(SMALLEST.parent, where, ignore=shutil.ignore_patterns(fixtures.EXPECTED))
        longest = "/" + "p" * 4095
        later = FIXTURES_DIR / "unsupported" / "later-minor-version" / "VALUES.md"
        details = "".join(f"\n  {failure.code}: {failure.message}" for failure in rules.check_file(SEVERAL_RULES).failures)
        refused = {
            "an invalid package": ([str(SEVERAL_RULES)], f'"{SEVERAL_RULES}": it breaks V3, V5, V6{details}'),
            "two packages with one name": (
                [str(FIRST), str(SECOND), str(FIRST)],
                f'"{FIRST}": its name, "first-sample", is the name of "{FIRST}" given before it',
            ),
            "a path with a line feed": ([str(FIRST), str(feed)], f"{json.dumps(str(feed))}: it holds a line feed or a carriage return"),
            "a path with a carriage return": ([str(carriage)], f"{json.dumps(str(carriage))}: it holds a line feed or a carriage return"),
            "a path of 4,097 characters": (
                [longest + "p"],
                f'"{longest}p": it is 4,097 characters long, and the longest it can be is 4,096',
            ),
            "a path of 4,096 characters, which does not exist": ([longest], f'"{longest}": the path does not exist'),
            "a path that does not exist": ([str(FIRST), str(directory / "nowhere")], f'"{directory / "nowhere"}": the path does not exist'),
            "an unsupported version": ([str(later)], f'"{later}": it targets version 0.2 of the standard, and this adapter implements 0.1'),
        }
        for case, (given, reason) in refused.items():
            done = run_module(["config", *given], b"")
            if done.returncode != 1 or done.stdout:
                problems.append(f"{case}: exit code {done.returncode}, standard output {done.stdout[:200]!r}")
            expected = f"values.md: config refuses {reason}.\n"
            if done.stderr.decode("utf-8") != expected:
                problems.append(f"{case}: standard error is {done.stderr[:600]!r}, expected {expected[:600]!r}")
    return problems


AWKWARD = {  # strings a shell would split, expand or take for an option, unless quoted
    "a space": "two words",
    "a single quote": "it's",
    "a double quote": 'say "so"',
    "a dollar sign": "$HOME and ${PATH}",
    "a backtick": "`id`",
    "a semicolon": "a; touch stray",
    "a leading hyphen": "-n",
    "non-ASCII letters": "مثال café 例",
    "a backslash": "back\\slash",
}


def check_quoting() -> list[str]:
    """The printed command, run by a POSIX shell, gives the adapter's directory and each string
    back exactly, each as one argument."""
    words = list(AWKWARD.values())
    printed = configuration.command("hook", words)
    done = subprocess.run(["sh", "-c", f'printf "%s\\0" {printed}'], capture_output=True)
    arguments = done.stdout.split(b"\0")[:-1]
    expected = [
        *(part.encode() for part in ("uv", "run", "--no-sync", "--offline", "--project", str(ADAPTER_DIR))),
        *(part.encode() for part in ("python", "-B", "-P", "-m", "claude_code_adapter", "hook")),
        *(word.encode("utf-8") for word in words),
    ]
    if done.returncode != 0 or arguments != expected:
        return [f"the shell gave back {arguments!r}, expected {expected!r}"]
    return []


def check_config_commands_run() -> list[str]:
    """Copies of a valid fixture in directories named with each awkward string: each printed
    SessionStart command, run through `sh -c` with a startup input, emits the fixture's
    wrapper, and the preamble command names the two packages it is given. One run is from a
    working directory set up as a user's own project, which the command must not use."""
    if shutil.which("uv") is None:
        return ["uv is not on PATH, so the printed commands cannot be tried"]
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        directory = Path(scratch)
        none = directory / "none.jsonl"
        work = directory / "work"
        work.mkdir()

        def ran(label: str, command: str, cwd: Path, env: dict | None = None) -> dict | None:
            done = subprocess.run(
                ["sh", "-c", command], input=session_start("startup", none), capture_output=True, cwd=cwd, env=env
            )
            if done.returncode != 0:
                problems.append(f"{label}: exit code {done.returncode}, standard error {done.stderr[-300:]!r}")
                return None
            return json.loads(done.stdout)

        for case, word in AWKWARD.items():
            home = directory / word / "package"
            shutil.copytree(SMALLEST.parent, home, ignore=shutil.ignore_patterns(fixtures.EXPECTED))
            message = notice(SMALLEST_NAME, "Sample Steward", "individual", str(home))
            [found] = configuration.read([str(home)])
            command = configuration.settings([found])["hooks"]["SessionStart"][0]["hooks"][0]["command"]
            problems += placed_wrapper(case, ran(case, command, work), SMALLEST_WRAPPER.encode(), message)

        pair = [directory / AWKWARD["a semicolon"] / "first", directory / AWKWARD["a dollar sign"] / "second"]
        for source, copy in zip((FIRST, SECOND), pair):
            shutil.copytree(source, copy)
        command = configuration.settings(configuration.read([str(copy) for copy in pair]))["hooks"]["SessionStart"][0]
        problems += preambled("the preamble", ran("the preamble", command["hooks"][0]["command"], work), TWO_PREAMBLE)

        # A user's own project: its pyproject.toml, .python-version and environment would
        # break the run if uv used them, and its json.py would if Python imported from it.
        project = directory / "users-project"
        project.mkdir()
        (project / "pyproject.toml").write_text('[project]\nname = "users-project"\nversion = "0"\nrequires-python = ">=3.99"\n')
        (project / ".python-version").write_text("3.99\n")
        (project / "json.py").write_text('raise SystemExit("json.py in the working directory was imported")\n')
        other_environment = directory / "other-environment"
        other_environment.mkdir()
        (other_environment / "pyvenv.cfg").write_text("home = /nowhere\n")
        env = {**os.environ, "VIRTUAL_ENV": str(other_environment)}
        message = notice(SMALLEST_NAME, "Sample Steward", "individual", str(SMALLEST))
        command = configuration.settings(configuration.read([str(SMALLEST)]))["hooks"]["SessionStart"][0]["hooks"][0]
        result = ran("from a user's project", command["command"], project, env)
        problems += placed_wrapper("from a user's project", result, SMALLEST_WRAPPER.encode(), message)
    return problems


def snapshot(directory: Path) -> dict[str, bytes | None]:
    """Every file and folder below the directory, with each file's bytes."""
    found: dict[str, bytes | None] = {}
    for root, folders, files in os.walk(directory):
        for folder in folders:
            found[os.path.relpath(os.path.join(root, folder), directory)] = None
        for file in files:
            full = os.path.join(root, file)
            found[os.path.relpath(full, directory)] = Path(full).read_bytes()
    return found


def check_hook_writes_nothing() -> list[str]:
    """`hook` and `preamble`, run by the commands `config` prints, through a shell, leave the
    working directory, the transcript's directory and each package's directory unchanged."""
    if shutil.which("uv") is None:
        return ["uv is not on PATH, so the command Claude Code runs cannot be tried"]
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        work, talk, home, other = (Path(scratch) / part for part in ("work", "transcript", "package", "other"))
        work.mkdir()
        talk.mkdir()
        shutil.copytree(SMALLEST.parent, home, ignore=shutil.ignore_patterns(fixtures.EXPECTED))
        shutil.copytree(FIRST, other)
        transcript_path = write_transcript(talk, [user("hello")])
        due = write_transcript(talk, [hook_output(START, SMALLEST_WRAPPER), user("x" * 20_000)], name="due.jsonl")
        hook = configuration.command("hook", [str(home)])
        preamble = configuration.command("preamble", [str(home), str(other)])
        runs = {
            "startup": (hook, session_start("startup", transcript_path)),
            "resume": (hook, session_start("resume", transcript_path)),
            "a user message": (hook, user_prompt(due)),
            "the preamble at a startup": (preamble, session_start("startup", transcript_path)),
            "the preamble at a resume": (preamble, session_start("resume", transcript_path)),
        }
        before = {folder: snapshot(folder) for folder in (work, talk, home, other)}
        for label, (command, raw) in runs.items():
            done = subprocess.run(["sh", "-c", command], input=raw, capture_output=True, cwd=work)
            if done.returncode != 0 or b'"additionalContext"' not in done.stdout:
                problems.append(f"{label}: exit code {done.returncode}, standard error {done.stderr[-300:]!r}")
        for folder, contents in before.items():
            if snapshot(folder) != contents:
                problems.append(f"the hook changed {folder.name}/")
    return problems


CHECKS: list[Callable[[], list[str]]] = [
    check_wrapper_on_every_valid_fixture,
    check_resume_and_fork,
    check_unknown_source_and_event,
    check_bad_hook_input,
    check_refusals,
    check_size_cap,
    check_transcript_reading,
    check_first_reminder_on_every_valid_fixture,
    check_interval,
    check_own_reminder_not_counted,
    check_count_restarts,
    check_what_is_counted,
    check_window,
    check_two_packages_at_one_boundary,
    check_no_placement,
    check_reminder_without_prompt,
    check_reminder_reading_failures,
    check_bad_prompt_input,
    check_preamble,
    check_preamble_refusals,
    check_config_shape,
    check_config_refusals,
    check_quoting,
    check_config_commands_run,
    check_hook_writes_nothing,
]


def run() -> list[str]:
    fixtures.block_network()
    problems = []
    for check in CHECKS:
        problems += [f"{check.__name__}: {problem}" for problem in check()]
    return problems
