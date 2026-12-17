"""What `config` prints: the details of each package, and the hook configuration for the list.

Each path is made absolute, then refused if it holds a line feed or a carriage return or is
longer than 4,096 characters, if it does not exist, or if the package is not valid; a package
whose name an earlier one has is refused too. The first refusal ends the run. Nothing is
installed: the user puts the configuration in a settings file.

Every command runs the adapter from this checkout with `uv run --no-sync --offline`, so that a
hook installs nothing and reaches no network, and `python -B -P`, so that it writes no bytecode
and imports nothing from the user's working directory. Each path is quoted for a POSIX shell.
"""

from __future__ import annotations

import json
import shlex
from pathlib import Path

from claude_code_adapter import messages, package

ADAPTER_DIR = Path(__file__).resolve().parents[1]
LONGEST_PATH = 4096
TIMEOUT = 30  # seconds: the default the hooks reference gives UserPromptSubmit


class Refused(Exception):
    """`config` will not print a configuration. The message says why."""


def command(kind: str, package_paths: list[str]) -> str:
    """The shell command Claude Code runs for `hook` or `preamble` with the packages given."""
    adapter = [
        "uv", "run", "--no-sync", "--offline", "--project", str(ADAPTER_DIR),
        "python", "-B", "-P", "-m", "claude_code_adapter", kind,
    ]  # fmt: skip
    return " ".join(shlex.quote(part) for part in [*adapter, *package_paths])


def refusal(path: str, reason: str) -> Refused:
    return Refused(f"values.md: config refuses {quoted(path)}: {reason}.")


def quoted(path: str) -> str:
    """A path on one line, whatever it holds."""
    return json.dumps(path, ensure_ascii=False)


def read(given: list[str]) -> list[package.Package]:
    """Each package, read from its absolute path, or the first refusal."""
    found: list[package.Package] = []
    for path in given:
        path = str(Path(path).absolute())
        if "\n" in path or "\r" in path:
            raise refusal(path, "it holds a line feed or a carriage return")
        if len(path) > LONGEST_PATH:
            raise refusal(path, f"it is {len(path):,} characters long, and the longest it can be is {LONGEST_PATH:,}")
        one = package.read(path)
        if isinstance(one, package.Refused):
            if one.failures:
                details = "".join(f"\n  {failure.code}: {failure.message}" for failure in one.failures)
                raise refusal(path, messages.breaks(one.rule_ids) + details)
            raise refusal(path, one.reason)
        for earlier in found:
            if earlier.name == one.name:
                raise refusal(path, f'its name, "{one.name}", is the name of {quoted(earlier.path)} given before it')
        found.append(one)
    return found


def details(found: list[package.Package]) -> str:
    """What is being installed, in the order given: what part 8 asks a host to show."""
    lines = ["The configuration on standard output is for these value systems, in this order:"]
    for number, one in enumerate(found, start=1):
        steward = f"{one.steward} ({one.claim})" + (f", {one.url}" if one.url else "")
        models = [
            f"provider {model['provider']}, base {model['base']}, prompt {model.get('prompt', 'required')}"
            for model in one.models
        ]
        lines += [
            "",
            f"{number}. {one.name}",
            f"   description: {one.description}",
            f"   version: {one.version or 'none'}",
            f"   steward: {steward}",
            f"   path: {one.path}",
            f"   models: {'; '.join(models) if models else 'none'}",
        ]
    return "\n".join(lines) + "\n"


def settings(found: list[package.Package]) -> dict:
    """The hook configuration of the list: the preamble first when there are two or more."""
    paths = [one.path for one in found]
    hooks = [entry(command("hook", [path])) for path in paths]
    preamble = [entry(command("preamble", paths))] if len(paths) > 1 else []
    return {
        "hooks": {
            "SessionStart": [{"hooks": [*preamble, *hooks]}],
            "UserPromptSubmit": [{"hooks": hooks}],
        }
    }


def entry(shell_command: str) -> dict:
    return {"type": "command", "command": shell_command, "timeout": TIMEOUT}
