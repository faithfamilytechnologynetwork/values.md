"""What the adapter tells the user, and Claude Code's cap on a hook's strings.

Every message names a package by its name, or by its path when the package is not valid, so
that a name of any length in a broken file cannot reach the user. A refusal names the rules
that failed by identifier and sends the user to the checker for the details. The adapter
measures every string before a hook returns it, its messages included (see `measured`).
"""

from __future__ import annotations

from values_checker import rules

# Claude Code's cap on each string a hook returns. The hooks reference does not say what it
# counts, so the adapter counts UTF-16 code units, the stricter of the likely ways.
CAP = 10_000

CHECKER_COMMAND = "uv run --project spec/checker python -m values_checker check"

PATH_MISSING = "the path does not exist"
UNKNOWN_SOURCE = "the session started in a way this adapter does not know"
UNHANDLED_EVENT = "this adapter does not handle the hook event it was run for"


class MessageOverCap(Exception):
    """A message the adapter built is over the cap. It is a failure, never a refusal."""


def utf16_units(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def measured(message: str) -> str:
    """The message, once it is known to be within the cap."""
    units = utf16_units(message)
    if units > CAP:
        raise MessageOverCap(f"a message of {units:,} UTF-16 code units is over the cap of {CAP:,}: {message[:200]}")
    return message


def notice(name: str, steward: str, claim: str, path: str) -> str:
    """Told to the user each time a wrapper is placed (part 4, H11)."""
    return (
        f'values.md: "{name}", vouched for by {steward} ({claim}), from {path}, '
        "is placed in this conversation by a hook and not in the system prompt."
    )


def refusal(label: str, reason: str) -> str:
    return f'values.md: "{label}" was not placed: {reason}.'


def no_placement(name: str) -> str:
    return (
        f'values.md: "{name}" is not in this conversation as far as its transcript shows, '
        "so no reminder was placed. Start a new session to place it."
    )


def breaks(rule_ids: list[str]) -> str:
    return f'it breaks {", ".join(rule_ids)}'


def breaks_see_checker(rule_ids: list[str]) -> str:
    return f'{breaks(rule_ids)}; run "{CHECKER_COMMAND}" on it from the checkout for the details'


def unsupported(version: str) -> str:
    return f"it targets version {version} of the standard, and this adapter implements {rules.IMPLEMENTED_VERSION}"


def not_judged(reason: str) -> str:
    return f"the checker could not judge it: {reason}"


def over_cap(text: str, units: int) -> str:
    return f"its {text} is {units:,} UTF-16 code units, over Claude Code's cap of {CAP:,}"


# The preamble is not a package, so its messages name it in words, without the quotes that
# mark a package's name or path.


def preamble_refusal(reason: str) -> str:
    return f"values.md: the preamble was not placed: {reason}."


def refused_in_list(label: str) -> str:
    """The first package in the list that was refused. Its own hook says why."""
    return f'"{label}" was not placed'


def same_name(name: str) -> str:
    return f'two of its packages are named "{name}"'


def preamble_over_cap(units: int) -> str:
    return f"it is {units:,} UTF-16 code units, over Claude Code's cap of {CAP:,}"
