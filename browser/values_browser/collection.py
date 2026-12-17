"""The collection rules, C1 to C6: what this collection asks of a package beyond the standard.

The rules are the collection's own and not part of the standard. C1 is the standard's own
verdict, from its checker. C2 to C6 are judged only for a package the checker finds valid, so
a submitter sees them once C1 passes. C2 and C5 are not applied to the standard's examples,
which the settings name.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

from values_checker import rules, skills

from values_browser.settings import Settings

README_FILE = "README.md"
REFERENCES_DIR = "references"
# A licence's text and its notices, which a licence such as Apache-2.0 asks a redistributor to
# pass on. They mean nothing to Claude Code.
LICENCE_FILES = ("LICENSE", "NOTICE")
# Rule C6: the only entries a package may hold at its top level, in the order a message names
# them. Compared exactly, case included, by name.
TOP_LEVEL_ENTRIES = (rules.FILE_NAME, README_FILE, *LICENCE_FILES, rules.MCP_FILE, skills.SKILLS_DIR, REFERENCES_DIR)


@dataclass(frozen=True)
class Failure:
    code: str
    message: str

    @property
    def rule(self) -> str:
        return self.code.split(":", 1)[0]


@dataclass
class Judgement:
    """One package: the standard's checker's report, and the collection rules it breaks."""

    report: rules.Report
    failures: list[Failure] = field(default_factory=list)

    @property
    def accepted(self) -> bool:
        return not self.failures

    @property
    def rules(self) -> list[str]:
        return sorted({failure.rule for failure in self.failures}, key=lambda rule: int(rule[1:]))


@dataclass
class Verdict:
    """The whole collection. `not_judged` is set when the checker reached no verdict for any
    package, and `packages` is then empty."""

    packages: dict[str, Judgement] = field(default_factory=dict)
    not_judged: Failure | None = None

    @property
    def accepted(self) -> bool:
        return self.not_judged is None and all(judgement.accepted for judgement in self.packages.values())


def judge(collection: Path, settings: Settings) -> Verdict:
    """Applies C1 to C6 to every package folder in the collection, in order of folder name."""
    try:
        reports = rules.check_collection(collection)
    except rules.CouldNotJudge as reason:
        return Verdict(not_judged=Failure("C1:could-not-judge", f"the standard's checker could not judge the collection: {reason}"))
    packages = {}
    for folder, report in reports.items():
        failures = _c1(report)
        if not failures:
            example = folder in settings.examples
            failures = (
                ([] if example else _c2(report.frontmatter, settings))
                + _c3(collection / folder)
                + _c4(collection / folder, settings)
                + ([] if example else _c5(report.frontmatter))
                + _c6(collection / folder)
            )
        packages[folder] = Judgement(report, failures)
    return Verdict(packages=packages)


def _c1(report: rules.Report) -> list[Failure]:
    if report.outcome == rules.VALID:
        return []
    if report.outcome == rules.UNSUPPORTED_VERSION:
        return [Failure(
            "C1:unsupported-version",
            f"it targets version {report.spec_version} of the standard, which the standard's checker "
            f"does not implement (it implements {rules.IMPLEMENTED_VERSION})",
        )]
    return [Failure("C1:invalid", f"the standard's checker finds it invalid: it breaks {', '.join(report.rules)}")]


def _c2(frontmatter: dict, settings: Settings) -> list[Failure]:
    failures = []
    if "version" not in frontmatter:
        failures.append(Failure("C2:no-version", "VALUES.md has no version"))
    if "license" not in frontmatter:
        failures.append(Failure("C2:no-license", "VALUES.md has no license"))
    elif frontmatter["license"] not in settings.licences:
        licence = frontmatter["license"]
        same_letters = [accepted for accepted in settings.licences if accepted.lower() == licence.lower()]
        hint = f" Licences are compared exactly, case included: did you mean {same_letters[0]!r}?" if same_letters else ""
        failures.append(Failure(
            "C2:licence-not-accepted",
            f"the licence {licence!r} is not on the collection's list: {', '.join(settings.licences)}.{hint}",
        ))
    return failures


def declared_servers(folder: Path) -> list[tuple[str, dict]]:
    """The servers a valid package's `.mcp.json` declares, as (name, server), in order of
    name, and none when it has no `.mcp.json`. The checker has already found the package
    valid, which guarantees the shape of the file."""
    if rules.MCP_FILE not in os.listdir(folder):
        return []
    declared = json.loads((folder / rules.MCP_FILE).read_bytes().decode("utf-8"))
    return sorted(declared["mcpServers"].items())


def _c3(folder: Path) -> list[Failure]:
    """A server with `command` is local, as the standard's checker decides."""
    return [
        Failure("C3:local-server", f"{rules.MCP_FILE} declares {name!r}, a local server, which runs a command on the user's machine")
        for name, server in declared_servers(folder)
        if "command" in server
    ]


def _c4(folder: Path, settings: Settings) -> list[Failure]:
    """Every file is UTF-8 text, meaning its bytes decode as UTF-8 and hold no NUL, and the
    files at any depth, hidden ones included, come to no more than the limit.

    A valid package holds no symbolic link (V9), so nothing here is read through one."""
    failures = []
    total = 0
    for directory, subdirectories, files in os.walk(folder):
        subdirectories.sort()
        for name in sorted(files):
            path = Path(directory) / name
            where = path.relative_to(folder).as_posix()
            content = path.read_bytes()
            total += len(content)
            try:
                text = content.decode("utf-8")
            except UnicodeDecodeError:
                failures.append(Failure("C4:not-utf8", f"{where} is not UTF-8 text"))
                continue
            if "\x00" in text:
                failures.append(Failure("C4:nul-byte", f"{where} holds a NUL byte, so it is not text"))
    if total > settings.size_limit_bytes:
        failures.append(Failure(
            "C4:too-large",
            f"its files come to {total:,} bytes, over the limit of {settings.size_limit_bytes:,}",
        ))
    return failures


def _c5(frontmatter: dict) -> list[Failure]:
    if frontmatter["name"].startswith("example-"):
        return [Failure("C5:example-prefix", f"the name {frontmatter['name']!r} begins example-, which is kept for the standard's own examples")]
    return []


def _c6(folder: Path) -> list[Failure]:
    """Nothing at the top level but the seven entries the collection allows. A product's own
    files, such as Claude Code's hooks, commands, agents and output styles, are refused, since
    Claude Code loads them from a package installed from the collection's marketplace."""
    allowed = f"{rules.FILE_NAME}, {README_FILE}, {', '.join(LICENCE_FILES)}, {rules.MCP_FILE}, {skills.SKILLS_DIR}/ and {REFERENCES_DIR}/"
    return [
        Failure("C6:entry-not-allowed", f"it holds {name!r} at its top level, and a package may hold only {allowed} there")
        for name in sorted(os.listdir(folder))
        if name not in TOP_LEVEL_ENTRIES
    ]
