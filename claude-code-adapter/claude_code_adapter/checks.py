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
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from values_checker import fixtures, render, rules

from claude_code_adapter import hooks, messages

ADAPTER_DIR = Path(__file__).resolve().parents[1]
FIXTURES_DIR = rules.SPEC_DIR / "fixtures"
MANIFEST = json.loads((FIXTURES_DIR / "fixtures.json").read_text(encoding="utf-8"))["fixtures"]
PACKAGES = [entry for entry in MANIFEST if entry["scope"] in ("file", "folder")]
SMALLEST = FIXTURES_DIR / "valid" / "smallest" / "VALUES.md"
SMALLEST_WRAPPER = (FIXTURES_DIR / "valid" / "smallest" / "expected" / "wrapper.txt").read_bytes().decode("utf-8")
SMALLEST_NAME = "sample"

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


def write_transcript(directory: Path, entries: list, unfinished: str = "") -> Path:
    path = directory / "transcript.jsonl"
    lines = [entry if isinstance(entry, str) else json.dumps(entry) for entry in entries]
    path.write_text("".join(line + "\n" for line in lines) + unfinished, encoding="utf-8")
    return path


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
        "refusal, rules": messages.refusal(path, messages.breaks(every_rule)),
        "refusal, version": messages.refusal(path, messages.unsupported("1" * 64 + ".0")),
        "refusal, not judged": messages.refusal(
            path, messages.not_judged(f"{path}/.mcp.json is nested too deeply for this checker to read")
        ),
        "refusal, no path": messages.refusal(path, messages.PATH_MISSING),
        "refusal, over the cap": messages.refusal(name, messages.over_cap("preamble", 99_999_999)),
        "unknown source": messages.refusal(name, messages.UNKNOWN_SOURCE),
        "event not handled": messages.refusal(name, messages.UNHANDLED_EVENT),
        "no placement": messages.no_placement(name),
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
    uv = shutil.which("uv")
    if uv is None:
        return ["uv is not on PATH, so the command Claude Code runs cannot be tried"]
    problems = []
    with tempfile.TemporaryDirectory() as scratch:
        work, talk, home = (Path(scratch) / part for part in ("work", "transcript", "package"))
        work.mkdir()
        talk.mkdir()
        shutil.copytree(SMALLEST.parent, home, ignore=shutil.ignore_patterns(fixtures.EXPECTED))
        transcript_path = write_transcript(talk, [user("hello")])
        before = {folder: snapshot(folder) for folder in (work, talk, home)}
        for source in ("startup", "resume"):
            done = subprocess.run(
                [uv, "run", "--no-sync", "--offline", "--project", str(ADAPTER_DIR), "python", "-B", "-m",
                 "claude_code_adapter", "hook", str(home)],
                input=session_start(source, transcript_path), capture_output=True, cwd=work,
            )  # fmt: skip
            if done.returncode != 0 or b'"additionalContext"' not in done.stdout:
                problems.append(f"{source}: exit code {done.returncode}, standard error {done.stderr[-300:]!r}")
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
    check_hook_writes_nothing,
]


def run() -> list[str]:
    fixtures.block_network()
    problems = []
    for check in CHECKS:
        problems += [f"{check.__name__}: {problem}" for problem in check()]
    return problems
