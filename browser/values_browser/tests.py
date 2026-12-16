"""The browser's tests, run by its `tests` command with the network blocked.

Each test returns the problems it found, as sentences. Expected results are written by hand,
in the fixtures directory or in the tables here, and never taken from the program's own
earlier output. Every subprocess runs with the repository root as its working directory, so
the tests run the same from anywhere.
"""

from __future__ import annotations

import dataclasses
import json
import shutil
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

import values_checker
from ruamel.yaml import YAML
from values_checker import rules

from values_browser import changes, collection, settings

BROWSER_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BROWSER_DIR.parent
FIXTURES_DIR = BROWSER_DIR / "fixtures"
RULE_FIXTURES = FIXTURES_DIR / "rules"
CHECKS_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "checks.yml"
COLLECTION_RULES = ("C1", "C2", "C3", "C4", "C5")


def _command(*arguments: str, given: bytes | None = None) -> subprocess.CompletedProcess:
    """Runs this program's command line, from the repository root."""
    return subprocess.run(
        [sys.executable, "-m", "values_browser", *arguments],
        cwd=REPO_ROOT, input=given, capture_output=True, check=False,
    )


def _rule_manifest() -> dict:
    return json.loads((FIXTURES_DIR / "rules.json").read_text(encoding="utf-8"))


def _test_settings() -> settings.Settings:
    return dataclasses.replace(settings.load(), examples=tuple(_rule_manifest()["examples"]))


def _codes(judgement: collection.Judgement) -> list[str]:
    return [failure.code for failure in judgement.failures]


def checker_location() -> list[str]:
    """The checker is imported from this checkout, where it finds the standard's files."""
    found = []
    imported = Path(values_checker.__file__).resolve()
    if not imported.is_relative_to(REPO_ROOT / "spec" / "checker"):
        found.append(f"values_checker is imported from {imported}, not from this checkout's spec/checker")
    if rules.SPEC_DIR != REPO_ROOT / "spec":
        found.append(f"the checker reads the standard from {rules.SPEC_DIR}, not from this checkout's spec/")
    return found


def settings_keys() -> list[str]:
    """A settings file with a key missing, or with a key not known, stops the program with an
    error naming the key."""
    found = []
    text = settings.SETTINGS_FILE.read_text(encoding="utf-8")
    cases = {
        "size_limit_bytes": "\n".join(line for line in text.splitlines() if not line.startswith("size_limit_bytes")),
        "colour": text + "\ncolour = \"blue\"\n",
    }
    with tempfile.TemporaryDirectory() as temporary:
        for key, changed in cases.items():
            path = Path(temporary) / "settings.toml"
            path.write_text(changed, encoding="utf-8")
            try:
                settings.load(path)
                found.append(f"settings with {key!r} missing or unknown were read")
            except TypeError as error:
                if key not in str(error):
                    found.append(f"the error for {key!r} does not name it: {error}")
    return found


def network_blocked() -> list[str]:
    """Opening a socket fails, inside this run and inside a run of `check`."""
    found = []
    try:
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        found.append("a socket could be opened while the tests ran")
    except RuntimeError:
        pass
    probe = (
        "import socket, sys\n"
        "from values_browser.cli import app\n"
        "try:\n"
        "    app(['check', 'values/'])\n"
        "except SystemExit:\n"
        "    pass\n"
        "try:\n"
        "    socket.socket(socket.AF_INET, socket.SOCK_STREAM)\n"
        "    print('open')\n"
        "except RuntimeError:\n"
        "    print('blocked')\n"
    )
    ran = subprocess.run([sys.executable, "-c", probe], cwd=REPO_ROOT, capture_output=True, text=True, check=False)
    if ran.stdout.splitlines()[-1:] != ["blocked"]:
        found.append(f"after check ran, a socket was not refused: {ran.stdout!r} {ran.stderr!r}")
    return found


def rule_fixtures() -> list[str]:
    """Every case in rules.json gives its expected outcome and exactly its expected codes, and
    each collection rule has a case that breaks it alone."""
    manifest = _rule_manifest()
    test_settings = _test_settings()
    found = []
    listed = [case["collection"] for case in manifest["cases"]]
    on_disk = sorted(child.name for child in RULE_FIXTURES.iterdir() if child.is_dir())
    if sorted(listed) != on_disk:
        found.append(f"rules.json lists {sorted(listed)} but rules/ holds {on_disk}")
    for case in manifest["cases"]:
        label = case["collection"]
        verdict = collection.judge(RULE_FIXTURES / label, test_settings)
        if verdict.not_judged is not None:
            found.append(f"{label}: not judged: {verdict.not_judged.message}")
            continue
        if list(verdict.packages) != [case["package"]]:
            found.append(f"{label}: holds {list(verdict.packages)}, expected [{case['package']!r}]")
            continue
        judgement = verdict.packages[case["package"]]
        if judgement.accepted != case["accepted"] or _codes(judgement) != case["codes"]:
            found.append(f"{label}: accepted={judgement.accepted} {_codes(judgement)}, expected accepted={case['accepted']} {case['codes']}")
        wanted = case.get("message_includes")
        if wanted is not None and not any(wanted in failure.message for failure in judgement.failures):
            found.append(f"{label}: no failure message includes {wanted!r}")
    for rule in COLLECTION_RULES:
        if not any(case["codes"] and all(code.split(":")[0] == rule for code in case["codes"]) for case in manifest["cases"]):
            found.append(f"no case in rules.json breaks {rule} alone")

    ran = _command("check", str(RULE_FIXTURES / "c1-invalid"))
    output = ran.stdout.decode("utf-8")
    if ran.returncode != 1 or "C1:invalid" not in output or "V3:" not in output:
        found.append(f"check on c1-invalid exited {ran.returncode} and printed {output!r}, expected 1 with C1:invalid and the checker's V3 failure")
    return found


def could_not_judge() -> list[str]:
    """A .mcp.json nested too deeply for the checker stops the whole collection, with exit 2."""
    found = []
    with tempfile.TemporaryDirectory() as temporary:
        copy = Path(temporary) / "collection"
        shutil.copytree(RULE_FIXTURES / "accepted", copy)
        depth = 100_000
        (copy / "accepted" / ".mcp.json").write_text('{"mcpServers": ' + "[" * depth + "]" * depth + "}", encoding="utf-8")
        verdict = collection.judge(copy, settings.load())
        if verdict.not_judged is None or verdict.not_judged.code != "C1:could-not-judge" or verdict.packages:
            found.append(f"a .mcp.json nested {depth:,} levels gave {verdict}, expected C1:could-not-judge and no packages")
        ran = _command("check", str(copy))
        if ran.returncode != 2 or b"C1:could-not-judge" not in ran.stderr:
            found.append(f"check exited {ran.returncode} with {ran.stderr!r}, expected 2 and C1:could-not-judge")
    return found


def size_limit() -> list[str]:
    """One byte over the limit fails C4. Exactly at the limit passes. An example is held to
    the same limit."""
    found = []
    real = settings.load()
    as_example = dataclasses.replace(real, examples=("accepted",))
    with tempfile.TemporaryDirectory() as temporary:
        copy = Path(temporary) / "collection"
        shutil.copytree(RULE_FIXTURES / "accepted", copy)
        package = copy / "accepted"
        padding = package / "references" / "padding.md"
        before = sum(path.stat().st_size for path in package.rglob("*") if path.is_file())
        for size, expected in ((real.size_limit_bytes + 1, ["C4:too-large"]), (real.size_limit_bytes, [])):
            padding.write_bytes(b"a" * (size - before))
            for label, used in (("a package", real), ("an example", as_example)):
                judgement = collection.judge(copy, used).packages["accepted"]
                if _codes(judgement) != expected:
                    found.append(f"{label} of {size:,} bytes gave {_codes(judgement)}, expected {expected}")
    return found


def examples_exemption() -> list[str]:
    """values/ is accepted with the real settings, although plain-speaking has neither version
    nor license."""
    found = []
    real = settings.load()
    verdict = collection.judge(REPO_ROOT / "values", real)
    refused = {folder: _codes(judgement) for folder, judgement in verdict.packages.items() if not judgement.accepted}
    if verdict.not_judged is not None or refused:
        found.append(f"values/ is not accepted: {verdict.not_judged} {refused}")
    if sorted(verdict.packages) != sorted(real.examples):
        found.append(f"values/ holds {sorted(verdict.packages)}, and the settings name {sorted(real.examples)} as the examples")
    plain = verdict.packages.get("plain-speaking")
    if plain is None or {"version", "license"} & set(plain.report.frontmatter):
        found.append("plain-speaking no longer lacks both version and license, so this test shows no exemption")
    ran = _command("check", "values/")
    lines = ran.stdout.decode("utf-8").splitlines()
    if ran.returncode != 0 or lines != [f"accepted: values/{name}" for name in sorted(real.examples)]:
        found.append(f"check values/ exited {ran.returncode} and printed {lines}")
    return found


# Each case: the changed paths, as git writes them, and whether the one-folder rule holds.
ONE_FOLDER_CASES = [
    ("one new package", [b"values/new-package/VALUES.md"], True),
    ("one package, several files", [b"values/new-package/VALUES.md", b"values/new-package/.mcp.json", b"values/new-package/skills/look-up/SKILL.md"], True),
    ("nothing under values/", [b"README.md", b"browser/values_browser/cli.py"], True),
    ("no changes", [], True),
    ("two package folders", [b"values/first/VALUES.md", b"values/second/VALUES.md"], False),
    ("a package and a file outside", [b"values/new-package/VALUES.md", b"README.md"], False),
    ("a package and a workflow", [b"values/new-package/VALUES.md", b".github/workflows/checks.yml"], False),
    ("a file directly inside values/", [b"values/README.md"], False),
    ("a rename between folders, as its two paths", [b"values/old-name/VALUES.md", b"values/new-name/VALUES.md"], False),
    ("a rename inside one folder, as its two paths", [b"values/one/notes.md", b"values/one/references/notes.md"], True),
    ("a space, quotes and a non-ASCII letter", ['values/one/references/the "Café" text\'s notes.md'.encode("utf-8")], True),
    ("the same, with a second folder", ['values/one/VALUES.md', 'values/two words/the "Café" text\'s notes.md'], False),
    ("a byte that is not UTF-8", [b"values/one/caf\xe9.md"], True),
]


def one_folder() -> list[str]:
    """The table above, through the rule, and two cases through the command line."""
    found = []
    for label, paths, holds in ONE_FOLDER_CASES:
        paths = [path.encode("utf-8") if isinstance(path, str) else path for path in paths]
        data = b"".join(path + b"\0" for path in paths)
        parsed = changes.parse(data)
        if [path.encode("utf-8", "surrogateescape") for path in parsed] != paths:
            found.append(f"{label}: read as {parsed!r}")
        problems = changes.problems(parsed)
        if (not problems) != holds:
            found.append(f"{label}: the rule {'holds' if not problems else 'is broken'} ({problems}), expected it to {'hold' if holds else 'be broken'}")

    holding = _command("changes", given=b"values/one/VALUES.md\0values/one/references/caf\xc3\xa9.md\0")
    if holding.returncode != 0 or holding.stdout.decode("utf-8").splitlines() != [
        "2 changed path(s):", "  values/one/VALUES.md", "  values/one/references/café.md", "one-folder rule holds",
    ]:
        found.append(f"changes on one folder exited {holding.returncode} and printed {holding.stdout!r}")
    broken = _command("changes", given=b"values/one/VALUES.md\0spec/README.md\0")
    output = broken.stdout.decode("utf-8")
    if broken.returncode != 1 or "one-folder rule broken" not in output or "spec/README.md" not in output.splitlines()[-1]:
        found.append(f"changes on a folder and a file outside exited {broken.returncode} and printed {output!r}")
    return found


def _workflow_problems(document: dict, text: str) -> list[str]:
    """No write permission, no secret, and triggers that a fork cannot turn into a run with
    write access."""
    found = []
    if document.get("permissions") != {"contents": "read"}:
        found.append(f"the top-level permissions are {document.get('permissions')!r}, not exactly contents: read")
    for name, job in document["jobs"].items():
        granted = job.get("permissions")
        if granted == "write-all" or (isinstance(granted, dict) and "write" in granted.values()):
            found.append(f"job {name} is granted {granted!r}")
    triggers = document.get("on")
    if not isinstance(triggers, dict) or set(triggers) != {"pull_request", "push"}:
        found.append(f"the triggers are {triggers!r}, not exactly pull_request and push")
    elif (triggers["push"] or {}).get("branches") != ["main"]:
        found.append(f"push runs on {triggers['push']!r}, not on main alone")
    if "secrets." in text:
        found.append("the workflow names a secret")
    return found


def workflow_permissions() -> list[str]:
    """checks.yml, read as YAML, gives write permission to nothing, names no secret and runs
    on pull_request and push to main. The step that reads the changed paths fails when git
    does, so a failed diff never looks like no changes. Each check is shown to catch a
    workflow broken on purpose."""
    text = CHECKS_WORKFLOW.read_text(encoding="utf-8")
    document = YAML(typ="safe").load(text)
    found = _workflow_problems(document, text)
    steps = document["jobs"].get("collection", {}).get("steps", [])
    reading = [step for step in steps if "values_browser changes" in step.get("run", "")]
    if len(reading) != 1 or reading[0].get("shell") != "bash":
        found.append("the collection job has no single step running changes under shell: bash, which fails on a failed git diff")
    for command in ("values_browser check values/", "values_browser tests"):
        if not any(command in step.get("run", "") for step in steps):
            found.append(f"the collection job does not run {command}")

    breaks = {
        "a job granted write-all": lambda broken: broken["jobs"]["checker"].__setitem__("permissions", "write-all"),
        "a job granted contents: write": lambda broken: broken["jobs"]["checker"].__setitem__("permissions", {"contents": "write"}),
        "top-level write": lambda broken: broken.__setitem__("permissions", {"contents": "write"}),
        "pull_request_target": lambda broken: broken["on"].__setitem__("pull_request_target", None),
        "push to any branch": lambda broken: broken["on"].__setitem__("push", None),
    }
    for label, damage in breaks.items():
        broken = YAML(typ="safe").load(text)
        damage(broken)
        if not _workflow_problems(broken, text):
            found.append(f"the workflow check did not report {label}")
    if not _workflow_problems(document, text + "\n# ${{ secrets.TOKEN }}\n"):
        found.append("the workflow check did not report a secret")
    return found


TESTS = [
    checker_location,
    settings_keys,
    network_blocked,
    rule_fixtures,
    could_not_judge,
    size_limit,
    examples_exemption,
    one_folder,
    workflow_permissions,
]


def run() -> list[str]:
    problems = []
    for test in TESTS:
        problems += [f"{test.__name__}: {problem}" for problem in test()]
    return problems
