"""Reads a package with the checker: valid, with its texts rendered, or refused with a reason.

A folder is checked against V1 to V9 and a file against V1 to V6, as part 8 has a host do.
Nothing is truncated or repaired.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from values_checker import render, rules

from claude_code_adapter import messages

DEFAULT_INTERVAL = 5000


@dataclass(frozen=True)
class Package:
    path: str  # as it was given
    name: str
    description: str
    version: str | None
    steward: str
    claim: str
    url: str | None
    models: list[dict]
    interval: int  # in tokens
    wrapper: str
    reminder: str

    @property
    def wrapper_opening(self) -> str:
        return f'<value-system name="{self.name}" steward="'

    @property
    def reminder_opening(self) -> str:
        return f'<value-system-reminder name="{self.name}">'


@dataclass(frozen=True)
class Refused:
    label: str  # the path: a package that is not valid is never named by its own text
    reason: str
    rule_ids: list[str] = field(default_factory=list)  # for an invalid package, the rules it breaks
    failures: list[rules.Failure] = field(default_factory=list)


def read(path: str) -> Package | Refused:
    found = Path(path)
    if not found.exists():
        return Refused(path, messages.PATH_MISSING)
    try:
        report = rules.check_folder(found) if found.is_dir() else rules.check_file(found)
    except rules.CouldNotJudge as reason:
        return Refused(path, messages.not_judged(str(reason)))
    if report.outcome == rules.UNSUPPORTED_VERSION:
        return Refused(path, messages.unsupported(report.spec_version))
    if report.outcome == rules.INVALID:
        return Refused(path, messages.breaks_see_checker(report.rules), report.rules, report.failures)
    if report.outcome != rules.VALID:
        raise ValueError(f"the checker gave an outcome this adapter does not know: {report.outcome!r}")
    frontmatter = report.frontmatter
    name = frontmatter["name"]
    steward = frontmatter["steward"]
    return Package(
        path=path,
        name=name,
        description=frontmatter["description"],
        version=frontmatter.get("version"),
        steward=steward["name"],
        claim=steward["claim"],
        url=steward.get("url"),
        models=frontmatter.get("models", []),
        interval=frontmatter.get("persistence", {}).get("reinject", {}).get("every-tokens", DEFAULT_INTERVAL),
        wrapper=render.wrapper(name, steward["name"], report.body),
        reminder=render.reminder(name, report.core),
    )
