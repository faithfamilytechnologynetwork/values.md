"""The browser's tests, run by its `tests` command with the network blocked.

Each test returns the problems it found, as sentences. Expected results are written by hand,
in the fixtures directory or in the tables here, and never taken from the program's own
earlier output. Every subprocess runs with the repository root as its working directory, so
the tests run the same from anywhere.
"""

from __future__ import annotations

import dataclasses
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import jinja2
import values_checker
from ruamel.yaml import YAML
from values_checker import rules

from values_browser import changes, collection, marketplace, page, settings, site

BROWSER_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BROWSER_DIR.parent
FIXTURES_DIR = BROWSER_DIR / "fixtures"
RULE_FIXTURES = FIXTURES_DIR / "rules"
SITE_FIXTURE = FIXTURES_DIR / "site"
STANDARD_FIXTURES = REPO_ROOT / "spec" / "fixtures"
# Beside each valid fixture of the standard: the texts it renders to, not part of the package.
EXPECTED_DIR = "expected"
VALUES_DIR = REPO_ROOT / "values"
CHECKS_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "checks.yml"
PUBLISH_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "publish.yml"
COLLECTION_RULES = ("C1", "C2", "C3", "C4", "C5", "C6")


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


def settings_values() -> list[str]:
    """A setting the program cannot use stops it with an error naming the setting: an
    outcome for Claude Code that is not one of the three, a chatbot link with no place for
    the package's name, and an empty name, owner or description for the marketplace file."""
    found = []
    real = settings.load()
    for key, value in (
        ("claude_code_single_file", "installed"),
        ("chatbot_link", "https://chat.example.org/"),
        ("marketplace_name", ""),
        ("marketplace_owner", " "),
        ("marketplace_description", ""),
    ):
        try:
            dataclasses.replace(real, **{key: value})
            found.append(f"settings with {key} = {value!r} were accepted")
        except ValueError as error:
            if key not in str(error):
                found.append(f"the error for {key} = {value!r} does not name it: {error}")
    return found


def network_blocked() -> list[str]:
    """Opening a socket fails, inside this run and after a run of `check` or of `build`."""
    found = []
    try:
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        found.append("a socket could be opened while the tests ran")
    except RuntimeError:
        pass
    probe = (
        "import socket, sys, tempfile\n"
        "from values_browser.cli import app\n"
        "with tempfile.TemporaryDirectory() as temporary:\n"
        "    arguments = [argument.replace('{out}', temporary + '/site') for argument in sys.argv[1:]]\n"
        "    try:\n"
        "        app(arguments)\n"
        "    except SystemExit:\n"
        "        pass\n"
        "try:\n"
        "    socket.socket(socket.AF_INET, socket.SOCK_STREAM)\n"
        "    print('open')\n"
        "except RuntimeError:\n"
        "    print('blocked')\n"
    )
    for arguments in (["check", "values/"], ["build", "values/", "--out", "{out}"]):
        ran = subprocess.run([sys.executable, "-c", probe, *arguments], cwd=REPO_ROOT, capture_output=True, text=True, check=False)
        if ran.stdout.splitlines()[-1:] != ["blocked"]:
            found.append(f"after {arguments[0]} ran, a socket was not refused: {ran.stdout!r} {ran.stderr!r}")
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
        wanted = case.get("message_includes", [])
        for text in [wanted] if isinstance(wanted, str) else wanted:
            if not any(text in failure.message for failure in judgement.failures):
                found.append(f"{label}: no failure message includes {text!r}")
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
    for command in ("values_browser check values/", "values_browser build values/ --out", "values_browser marketplace values/", "values_browser tests"):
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


# The site's pages. Each page is parsed with the standard library's HTML parser, and every
# check is made on its parsed text and attributes against expectations written by hand: in
# site.json for the page fixture, and from the checker's own reading for values/, whose
# packages may change in a pull request that cannot touch this file.

VOID_ELEMENTS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Element:
    """One element of a parsed page: its tag, its attributes and what it holds, in order."""

    def __init__(self, tag: str, attributes: list, parent: Element | None):
        self.tag = tag
        self.attributes = dict(attributes)
        self.parent = parent
        self.children: list = []

    def text(self) -> str:
        return "".join(child if isinstance(child, str) else child.text() for child in self.children)

    def elements(self):
        """Every element inside this one, in the order of the page."""
        for child in self.children:
            if isinstance(child, Element):
                yield child
                yield from child.elements()

    def find(self, tag: str | None = None, id: str | None = None, cls: str | None = None) -> list[Element]:
        return [
            element for element in self.elements()
            if (tag is None or element.tag == tag)
            and (id is None or element.attributes.get("id") == id)
            and (cls is None or cls in (element.attributes.get("class") or "").split())
        ]

    def one(self, tag: str | None = None, id: str | None = None, cls: str | None = None) -> Element | None:
        """The element that matches, or None when there is not exactly one."""
        found = self.find(tag, id, cls)
        return found[0] if len(found) == 1 else None


class _PageParser(HTMLParser):
    """Builds the tree of a page. An end tag that does not close the open element stops the
    parse, so a page whose markup a package's text has broken can never pass."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Element("#document", [], None)
        self.current = self.root

    def handle_starttag(self, tag, attributes):
        element = Element(tag, attributes, self.current)
        self.current.children.append(element)
        if tag not in VOID_ELEMENTS:
            self.current = element

    def handle_startendtag(self, tag, attributes):
        self.current.children.append(Element(tag, attributes, self.current))

    def handle_endtag(self, tag):
        if tag != self.current.tag:
            raise ValueError(f"</{tag}> where <{self.current.tag}> is open")
        self.current = self.current.parent

    def handle_data(self, data):
        self.current.children.append(data)


def parse_page(path: Path) -> Element:
    parser = _PageParser()
    parser.feed(path.read_bytes().decode("utf-8"))
    parser.close()
    if parser.current is not parser.root:
        raise ValueError(f"{path}: <{parser.current.tag}> is never closed")
    return parser.root


def _site_manifest() -> dict:
    return json.loads((FIXTURES_DIR / "site.json").read_text(encoding="utf-8"))


def _site_settings(**changed) -> settings.Settings:
    manifest = _site_manifest()
    return dataclasses.replace(settings.load(), **{"examples": tuple(manifest["examples"]), **manifest["settings"], **changed})


# The sites built in this run, by collection and settings. `run` sets the directory they go in.
_work: Path | None = None
_built: dict[tuple, Path] = {}


def _site(collection_path: Path, used: settings.Settings) -> Path:
    key = (collection_path, used)
    if key not in _built:
        out = _work / f"site-{len(_built)}"
        verdict = site.build(collection_path, out, used)
        if not verdict.accepted:
            raise RuntimeError(f"{collection_path} was refused: {verdict}")
        _built[key] = out
    return _built[key]


def _fixture_site(**changed) -> Path:
    return _site(SITE_FIXTURE, _site_settings(**changed))


def _values_site() -> Path:
    return _site(VALUES_DIR, settings.load())


def _values_reports() -> dict[str, rules.Report]:
    verdict = collection.judge(VALUES_DIR, settings.load())
    return {name: judgement.report for name, judgement in verdict.packages.items()}


def _package_page(out: Path, name: str) -> Element:
    return parse_page(out / "values" / name / "index.html")


def _servers_in(folder: Path) -> list[list[str]]:
    """The servers a package declares, read here with json, as [name, address], by name."""
    if ".mcp.json" not in os.listdir(folder):
        return []
    declared = json.loads((folder / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
    return [[name, server["url"]] for name, server in sorted(declared.items())]


def _section_name(frontmatter: dict) -> str:
    return frontmatter.get("persistence", {}).get("reinject", {}).get("section", "Core")


def site_pages_exist() -> list[str]:
    """A list page, one page for each package, the stylesheet and the script, and nothing
    else."""
    found = []
    for label, out, names in (
        ("the page fixture", _fixture_site(), list(_site_manifest()["packages"])),
        ("values/", _values_site(), list(settings.load().examples)),
    ):
        built = sorted(path.relative_to(out).as_posix() for path in out.rglob("*") if path.is_file())
        expected = sorted(["index.html", "assets/site.css", "assets/list.js"] + [f"values/{name}/index.html" for name in names])
        if built != expected:
            found.append(f"{label}: built {built}, expected {expected}")
    return found


def _list_items(out: Path) -> list[Element]:
    listing = parse_page(out / "index.html").one(tag="ol", id="packages")
    if listing is None:
        return []
    return [child for child in listing.children if isinstance(child, Element) and child.tag == "li"]


def _list_fields(item: Element) -> dict:
    def text_of(cls: str) -> str | None:
        element = item.one(cls=cls)
        return None if element is None else element.text()

    link = item.one(tag="a")
    marks = item.one(tag="ul", cls="marks")
    return {
        "name": None if link is None else link.text(),
        "href": None if link is None else link.attributes.get("href"),
        "description": text_of("description"),
        "steward": text_of("steward"),
        "claim": text_of("claim"),
        "tradition": text_of("tradition"),
        "languages": text_of("languages"),
        "marks": [] if marks is None else [mark.text() for mark in marks.find(tag="li")],
    }


def _list_problems(label: str, shown: list[dict], expected: list[dict]) -> list[str]:
    names = [item["name"] for item in shown]
    wanted = [item["name"] for item in expected]
    if names != wanted:
        return [f"{label}: the list shows {names}, expected {wanted}, in order of name"]
    return [
        f"{label}: {item['name']}: its {key} is {shown_item.get(key)!r}, expected {item[key]!r}"
        for shown_item, item in zip(shown, expected)
        for key in item
        if shown_item.get(key) != item[key]
    ]


def list_fields_and_order() -> list[str]:
    """The list page shows each package's name, description, steward, claim, tradition,
    languages and marks, in order of name."""
    expected = [
        {"name": name, "href": f"values/{name}/index.html", **{key: package[key] for key in ("description", "steward", "claim", "tradition", "languages", "marks")}}
        for name, package in sorted(_site_manifest()["packages"].items())
    ]
    found = _list_problems("the page fixture", [_list_fields(item) for item in _list_items(_fixture_site())], expected)

    expected = []
    for name, report in sorted(_values_reports().items()):
        frontmatter = report.frontmatter
        marks = [mark for mark, present in (
            ("connects to a tool", bool(_servers_in(VALUES_DIR / name))),
            ("declares a fine-tuned model", "models" in frontmatter),
            ("example from the standard", name in settings.load().examples),
        ) if present]
        expected.append({
            "name": name,
            "href": f"values/{name}/index.html",
            "description": frontmatter["description"],
            "steward": frontmatter["steward"]["name"],
            "claim": frontmatter["steward"]["claim"],
            "tradition": ", ".join(frontmatter["tradition"]) if "tradition" in frontmatter else None,
            "languages": ", ".join(frontmatter["languages"]) if "languages" in frontmatter else None,
            "marks": marks,
        })
    return found + _list_problems("values/", [_list_fields(item) for item in _list_items(_values_site())], expected)


def _definitions(listing: Element) -> list[tuple[str, Element]]:
    """The terms of a definition list, each with its definition, in order."""
    items = [child for child in listing.children if isinstance(child, Element)]
    if [item.tag for item in items] != ["dt", "dd"] * (len(items) // 2) or len(items) % 2:
        raise ValueError(f"a definition list holds {[item.tag for item in items]}")
    return [(items[index].text(), items[index + 1]) for index in range(0, len(items), 2)]


def no_script_content() -> list[str]:
    """Every fact site.json gives for a package is in its page as delivered, with no script
    run, and the details list holds exactly the package's details. The list page holds every
    package."""
    found = []
    out = _fixture_site()
    manifest = _site_manifest()
    if len(_list_items(out)) != len(manifest["packages"]):
        found.append(f"the list page holds {len(_list_items(out))} packages, expected {len(manifest['packages'])}")
    for name, package in manifest["packages"].items():
        root = _package_page(out, name)
        facts = [name, package["description"], package["steward"], package["claim"]]
        facts += [value for _, value in package["details"]]
        facts += [part for server in package["servers"] for part in server]
        facts += [value for model in package["models"] for value in model["fields"].values()]
        facts += [part for skill in package["skills"] for part in skill[:3]]
        facts += [text for text, _ in package["texts"]]
        facts += [address for address in (package["steward_link"], package["steward_address"]) if address]
        text = root.text()
        missing = [fact for fact in facts if fact not in text]
        if missing:
            found.append(f"{name}: the page does not state {missing}")
        details = root.one(tag="dl", id="details")
        shown = [] if details is None else [[term, definition.text()] for term, definition in _definitions(details)]
        if shown != package["details"]:
            found.append(f"{name}: the details are {shown}, expected {package['details']}")
        if root.find(tag="script"):
            found.append(f"{name}: the page has a script")
    return found


def _prompt_problems(label: str, root: Element, report: rules.Report) -> list[str]:
    body = root.one(tag="pre", id="body")
    if body is None:
        return [f"{label}: the page has no single prompt block"]
    if body.text() != report.body:
        return [f"{label}: the prompt block is not, character for character, the body the checker reads"]
    return []


def _core_problems(label: str, root: Element, report: rules.Report, section: str | None) -> list[str]:
    """`section` is None when the whole body is the core."""
    core = root.one(tag="pre", id="core")
    whole = root.one(id="core-is-body")
    if section is None:
        if report.core != report.body:
            return [f"{label}: expected the whole body to be the core, and the checker finds a core section"]
        if whole is None or core is not None:
            return [f"{label}: the page does not say that the whole text is the core, or repeats it"]
        return []
    heading = root.one(id="core-heading")
    if core is None or whole is not None or heading is None:
        return [f"{label}: the page does not show the core under its own heading"]
    found = []
    if core.text() != report.core:
        found.append(f"{label}: the core block is not the core the checker reads")
    if f"“{section}”" not in heading.text():
        found.append(f"{label}: the core's heading {heading.text()!r} does not name the section {section!r}")
    return found


def prompt_is_body() -> list[str]:
    """The prompt block's text is the checker's body, character for character, on every page."""
    found = []
    fixture_reports = {name: judgement.report for name, judgement in collection.judge(SITE_FIXTURE, _site_settings()).packages.items()}
    for name, report in fixture_reports.items():
        found += _prompt_problems(f"the page fixture: {name}", _package_page(_fixture_site(), name), report)
    for name, report in _values_reports().items():
        found += _prompt_problems(f"values/{name}", _package_page(_values_site(), name), report)
    return found


def core_shown() -> list[str]:
    """The core is shown under a heading naming its section, or the page says that the whole
    text is the core."""
    found = []
    reports = {name: judgement.report for name, judgement in collection.judge(SITE_FIXTURE, _site_settings()).packages.items()}
    for name, package in _site_manifest()["packages"].items():
        found += _core_problems(f"the page fixture: {name}", _package_page(_fixture_site(), name), reports[name], package["core"])
    for name, report in _values_reports().items():
        section = None if report.core == report.body else _section_name(report.frontmatter)
        found += _core_problems(f"values/{name}", _package_page(_values_site(), name), report, section)
    return found


def standard_valid_fixtures() -> list[str]:
    """Each valid package among the standard's fixtures builds on its own, listed as an
    example so that C2 and C5 do not apply, and its page shows its body and core exactly. A
    folder fixture is copied without its `expected/` folder, which holds the standard's
    expected renderings and is not part of the package. A fixture that C3, C4 or C6 refuses is
    skipped, and the skipped names are printed."""
    found = []
    manifest = json.loads((STANDARD_FIXTURES / "fixtures.json").read_text(encoding="utf-8"))
    entries = [entry for entry in manifest["fixtures"] if entry["scope"] in ("file", "folder") and entry.get("outcome") == "valid"]
    built = {"file": 0, "folder": 0}
    skipped = []
    for entry in entries:
        source = STANDARD_FIXTURES / entry["path"]
        name = (rules.check_file(source) if entry["scope"] == "file" else rules.check_folder(source)).frontmatter["name"]
        work = Path(tempfile.mkdtemp(dir=_work))
        package = work / "collection" / name
        if entry["scope"] == "file":
            package.mkdir(parents=True)
            shutil.copyfile(source, package / "VALUES.md")
        else:
            shutil.copytree(source, package, symlinks=True, ignore=lambda directory, names: [EXPECTED_DIR] if Path(directory) == source else [])
        verdict = site.build(work / "collection", work / "site", dataclasses.replace(settings.load(), examples=(name,)))
        if not verdict.accepted:
            broken = ["C1"] if verdict.not_judged is not None else verdict.packages[name].rules
            if set(broken) <= {"C3", "C4", "C6"}:
                skipped.append(f"{entry['path']} ({', '.join(broken)})")
            else:
                found.append(f"{entry['path']}: refused for {broken}")
            continue
        built[entry["scope"]] += 1
        report = verdict.packages[name].report
        root = _package_page(work / "site", name)
        found += _prompt_problems(entry["path"], root, report)
        found += _core_problems(entry["path"], root, report, None if report.core == report.body else _section_name(report.frontmatter))
    if not built["file"] or not built["folder"]:
        found.append(f"built {built} of the standard's valid fixtures, expected some of each scope")
    print(f"standard_valid_fixtures: built {built['file']} file and {built['folder']} folder fixtures; "
          f"skipped {len(skipped)}, refused by C3, C4 or C6: {'; '.join(skipped) or 'none'}")
    return found


# Phrases from the specification's wording for each kind of claim, written here by hand. Each
# fixed wording in the page module must hold them.
CLAIM_PHRASES = {
    "individual": ["speak for nobody else", "has not checked who they are"],
    "organization": ["does not claim to be the authority", "the organization's own site said so"],
    "official": ["official statement", "that body's own site said so"],
    "example": ["example from the standard", "checked no statement"],
}
TICKS = "✓✔☑✅🗸"


def _wording(key: str, claim: str) -> str:
    return f"{page.STANDARD_CLAIMS[claim]} {page.EXAMPLE_WORDING}" if key == "example" else page.CLAIM_WORDING[key]


def _strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _strings(item)]
    if isinstance(value, (tuple, list)):
        return [text for item in value for text in _strings(item)]
    return []


def _own_words() -> dict[str, str]:
    """The site's own text, by where it is: each template, the stylesheet, and each fixed
    string of the page module."""
    words = {f"templates/{path.name}": path.read_text(encoding="utf-8") for path in sorted(site.TEMPLATES_DIR.iterdir())}
    words.update({f"assets/{name}": (site.ASSETS_DIR / name).read_text(encoding="utf-8") for name in site.ASSETS})
    for name, value in vars(page).items():
        if name.isupper():
            for index, text in enumerate(_strings(value)):
                words[f"page.{name}[{index}]"] = text
    return words


def _own_words_problems(words: dict[str, str]) -> list[str]:
    """No "verified" anywhere, no endorsement outside the line that listing is not
    endorsement, and no image, badge, icon or tick."""
    found = []
    for where, text in words.items():
        lowered = text.lower()
        if "verif" in lowered:
            found.append(f"{where} speaks of verifying")
        for line in lowered.splitlines():
            if "endors" in line and 'id="not-endorsement"' not in line:
                found.append(f"{where} speaks of endorsement outside the line that listing is not endorsement: {line.strip()!r}")
        for marker in ("<img", "<svg", "badge", "icon", "url(", *TICKS):
            if marker in lowered:
                found.append(f"{where} holds {marker!r}")
    return found


def _steward_problems(label: str, root: Element, link: str | None, address: str | None) -> list[str]:
    """The steward's address is a link only where the collection checked a statement there,
    and is otherwise text labelled as given by the package and not checked."""
    found = []
    anchor = root.one(tag="a", id="steward-link")
    shown = root.one(id="steward-address")
    if link is None:
        if root.find(id="steward-link"):
            found.append(f"{label}: the steward's address is a link, although the collection checked no statement there")
    elif anchor is None or anchor.attributes.get("href") != link or anchor.text() != link:
        found.append(f"{label}: no link to the steward's statement at {link}, with the address as its text")
    if address is None:
        if root.find(id="steward-address"):
            found.append(f"{label}: an address for the steward is shown, and none was expected")
    elif shown is None or shown.text() != address:
        found.append(f"{label}: the steward's address {address} is not shown")
    else:
        labelled = shown.parent.text()
        if "the package gives" not in labelled or "has not checked" not in labelled:
            found.append(f"{label}: the steward's address is not labelled as given by the package and not checked: {labelled!r}")
        if any(element.attributes.get("href") == address for element in root.elements()):
            found.append(f"{label}: the steward's address {address} is a link")
    return found


def _badge_problems(label: str, out: Path) -> list[str]:
    """No built page speaks of verifying, shows a tick, or holds an image or a badge. Run on
    the page fixture, whose packages' text is written by hand and says none of these, so all
    of it would be the site's own."""
    found = []
    pages = sorted(out.rglob("*.html"))
    if not pages:
        found.append(f"{label}: no page was found, so nothing was checked")
    for path in pages:
        where = f"{label}: {path.relative_to(out).as_posix()}"
        root = parse_page(path)
        text = root.text().lower()
        if "verif" in text:
            found.append(f"{where} speaks of verifying")
        found += [f"{where} shows {tick!r}" for tick in TICKS if tick in text]
        if root.find(tag="img") or root.find(tag="svg"):
            found.append(f"{where} holds an image")
        if any("badge" in f"{element.attributes.get('id')} {element.attributes.get('class')}".lower() for element in root.elements()):
            found.append(f"{where} holds a badge")
    return found


def claim_wording() -> list[str]:
    """Each kind of claim has its fixed wording; an address the collection did not check is
    labelled so and is not a link; and the site's own words never say verified, speak of
    endorsement only in the line that listing is not endorsement, and hold no badge, tick or
    icon."""
    found = []
    for key, phrases in CLAIM_PHRASES.items():
        wordings = [_wording(key, claim) for claim in page.STANDARD_CLAIMS] if key == "example" else [_wording(key, key)]
        found += [f"the {key} wording lacks {phrase!r}" for wording in wordings for phrase in phrases if phrase not in wording]
    out = _fixture_site()
    for name, package in _site_manifest()["packages"].items():
        root = _package_page(out, name)
        claim = root.one(id="claim")
        if claim is None or claim.text() != package["claim"]:
            found.append(f"{name}: the claim is not shown as {package['claim']!r}")
        wording = root.one(id="claim-wording")
        if wording is None or wording.text() != _wording(package["wording"], package["claim"]):
            found.append(f"{name}: the claim does not have the {package['wording']} wording")
        found += _steward_problems(name, root, package["steward_link"], package["steward_address"])
    words = _own_words()
    found += _own_words_problems(words)
    found += _badge_problems("the page fixture", out)
    if len(_own_words_problems({"a template": "<p>A verified badge ✓</p>\n<p>endorsed</p>"})) != 4:
        found.append("the check of the site's own words misses a word it is meant to catch")
    return found


def examples_wording() -> list[str]:
    """Each example's page has the examples wording and the label, says no site was checked,
    and shows the steward's address as text. A package of the same shape that is not on the
    list has the organization's wording, and the same package listed as an example has the
    examples wording."""
    found = []
    pages = [("the page fixture: example-official", _package_page(_fixture_site(), "example-official"), "official", "https://body.example.org/statement")]
    for name, report in _values_reports().items():
        steward = report.frontmatter["steward"]
        pages.append((f"values/{name}", _package_page(_values_site(), name), steward["claim"], steward.get("url")))
    for label, root, claim, address in pages:
        wording = root.one(id="claim-wording")
        if wording is None or wording.text() != _wording("example", claim):
            found.append(f"{label}: no examples wording for the claim {claim}")
        marked = root.one(id="example-label")
        if marked is None or marked.text() != "Example from the standard":
            found.append(f"{label}: not labelled an example from the standard")
        if "site said so" in root.text():
            found.append(f"{label}: says that a site was checked")
        found += _steward_problems(label, root, None, address)

    organization = _package_page(_fixture_site(), "community-organization").one(id="claim-wording")
    if organization is None or organization.text() != page.CLAIM_WORDING["organization"]:
        found.append("community-organization, not on the list, does not have the organization's wording")
    listed = _site_manifest()["examples"] + ["community-organization"]
    as_example = _package_page(_fixture_site(examples=tuple(listed)), "community-organization")
    wording = as_example.one(id="claim-wording")
    if wording is None or wording.text() != _wording("example", "organization") or "site said so" in as_example.text():
        found.append("community-organization, listed as an example, does not have the examples wording")
    return found


def addresses() -> list[str]:
    """The packages named index and search have their own pages, and index.html at the
    site's root is still the list."""
    found = []
    out = _fixture_site()
    for name in ("index", "search"):
        path = out / "values" / name / "index.html"
        heading = parse_page(path).one(tag="h1", id="name") if path.is_file() else None
        if heading is None or heading.text() != name:
            found.append(f"the package {name} has no page of its own at values/{name}/index.html")
    if parse_page(out / "index.html").one(tag="h1", id="list") is None or len(_list_items(out)) != len(_site_manifest()["packages"]):
        found.append("index.html is not the list page")
    top = sorted(path.name for path in out.iterdir())
    if top != ["assets", "index.html", "values"]:
        found.append(f"the site's root holds {top}, expected assets, index.html and values")
    return found


def _before(root: Element, first: Element, second: Element) -> bool:
    order = list(root.elements())
    return order.index(first) < order.index(second)


def links() -> list[str]:
    """The links to each package's folder, VALUES.md, history and README, its skills and its
    bundled texts, each URL-encoded, and the sentence on a bundled text's own status above
    the list of texts."""
    found = []
    for phrase in ("its own licence or public-domain status", "the file itself states it"):
        if phrase not in page.TEXTS_SENTENCE:
            found.append(f"the sentence above bundled texts lacks {phrase!r}")
    out = _fixture_site()
    for name, package in _site_manifest()["packages"].items():
        root = _package_page(out, name)
        for key, element_id in (("folder", "folder-link"), ("file", "file-link"), ("history", "history-link"), ("readme", "readme-link")):
            anchors = root.find(tag="a", id=element_id)
            shown = [anchor.attributes.get("href") for anchor in anchors]
            expected = [] if package["links"][key] is None else [package["links"][key]]
            if shown != expected:
                found.append(f"{name}: the {key} link is {shown}, expected {expected}")
        for cls in ("folder", "file"):
            anchor = root.one(tag="a", cls=cls)
            if anchor is None or anchor.attributes.get("href") != package["links"][cls]:
                found.append(f"{name}: the install section does not link to the {cls} at {package['links'][cls]}")
        listing = root.one(tag="ul", id="texts")
        texts = [] if listing is None else [[anchor.text(), anchor.attributes.get("href")] for anchor in listing.find(tag="a")]
        if texts != package["texts"]:
            found.append(f"{name}: the bundled texts are {texts}, expected {package['texts']}")
        sentence = root.one(id="texts-sentence")
        if package["texts"]:
            if sentence is None or sentence.text() != page.TEXTS_SENTENCE or not _before(root, sentence, listing):
                found.append(f"{name}: the sentence on a bundled text's own status is not above the list of texts")
        elif root.find(id="texts-sentence"):
            found.append(f"{name}: the sentence on bundled texts is shown, with no bundled text")
        skills_shown = []
        for item in root.find(tag="li", cls="skill"):
            anchor = item.one(tag="a")
            skills_shown.append([
                item.one(cls="skill-name").text(), item.one(cls="skill-description").text(),
                anchor.text(), anchor.attributes.get("href"),
            ])
        if skills_shown != package["skills"]:
            found.append(f"{name}: the skills are {skills_shown}, expected {package['skills']}")
    return found


def _tools_problems(label: str, root: Element, servers: list[list[str]], readme: str | None) -> list[str]:
    found = []
    items = root.find(tag="li", cls="server")
    shown = [[item.one(cls="server-name").text(), item.one(cls="server-url").text()] for item in items]
    if shown != servers:
        found.append(f"{label}: the servers are {shown}, expected {servers}")
    for item in items:
        sentence = item.one(cls="server-sentence")
        if sentence is None or sentence.text() != page.SERVER_SENTENCE:
            found.append(f"{label}: a server has no sentence saying where questions go")
    addresses = {url for _, url in servers}
    if any(element.attributes.get("href") in addresses for element in root.elements()):
        found.append(f"{label}: a server's address is a link")
    nothing = root.find(id="no-servers")
    if servers:
        if nothing:
            found.append(f"{label}: says it connects to nothing, and it declares servers")
        tools = root.one(tag="section", id="tools")
        readme_links = [anchor.attributes.get("href") for anchor in tools.find(tag="a", cls="readme")] if tools else []
        if readme_links != ([readme] if readme else []):
            found.append(f"{label}: the tools section links to the README as {readme_links}, expected {readme}")
    elif len(nothing) != 1 or nothing[0].text() != page.NO_SERVER:
        found.append(f"{label}: does not say that it connects to nothing")
    return found


def tools() -> list[str]:
    """Each server by name and address, as text, with the sentence saying where questions go
    and that the server is not watched; and "connects to nothing" where there is no server."""
    found = []
    for phrase in ("send your questions to this address", "when the package was listed", "does not watch it"):
        if phrase not in page.SERVER_SENTENCE:
            found.append(f"the server sentence lacks {phrase!r}")
    if "connects to nothing" not in page.NO_SERVER:
        found.append("the sentence for no server does not say it connects to nothing")
    for name, package in _site_manifest()["packages"].items():
        found += _tools_problems(name, _package_page(_fixture_site(), name), package["servers"], package["links"]["readme"])
    real = settings.load()
    for name in _values_reports():
        readme = f"{real.repository_url}/blob/{real.branch}/values/{name}/README.md" if (VALUES_DIR / name / "README.md").is_file() else None
        found += _tools_problems(f"values/{name}", _package_page(_values_site(), name), _servers_in(VALUES_DIR / name), readme)
    return found


# The plain-words meaning of each `prompt` value, from the specification, written here by hand.
PROMPT_PHRASES = {
    "required": "meant to run with this prompt.",
    "optional": "with this prompt or without it",
    "omit": "on its own, without this prompt",
}


def _models_shown(root: Element) -> list[dict]:
    shown = []
    for listing in root.find(tag="dl", cls="model"):
        fields = {}
        prompt = meaning = None
        for term, definition in _definitions(listing):
            if term == "The prompt":
                prompt = definition.one(cls="prompt-value")
                meaning = definition.one(cls="prompt-meaning")
            else:
                fields[term] = definition.text()
        shown.append({
            "fields": fields,
            "prompt": None if prompt is None else prompt.text(),
            "meaning": None if meaning is None else meaning.text(),
        })
    return shown


def models() -> list[str]:
    """Each declared model's fields, the meaning of its prompt value in plain words, an absent
    value read as required, the two sentences of part 5, and no label for a field the model
    does not give."""
    found = []
    for key, phrase in PROMPT_PHRASES.items():
        if phrase not in page.PROMPT_MEANINGS[key]:
            found.append(f"the meaning of {key} lacks {phrase!r}")
    for phrase, sentence in zip(("an account with its provider", "as its weights dictate"), page.MODEL_SENTENCES):
        if phrase not in sentence:
            found.append(f"the model sentence {sentence!r} lacks {phrase!r}")
    for name, package in _site_manifest()["packages"].items():
        root = _package_page(_fixture_site(), name)
        expected = [
            {"fields": model["fields"], "prompt": model["prompt"], "meaning": page.PROMPT_MEANINGS[model["meaning"]]}
            for model in package["models"]
        ]
        shown = _models_shown(root)
        if shown != expected:
            found.append(f"{name}: the models are {shown}, expected {expected}")
        sentences = [element.text() for element in root.find(cls="model-sentence")]
        if sentences != (list(page.MODEL_SENTENCES) if package["models"] else []):
            found.append(f"{name}: the model sentences are {sentences}")
        if bool(root.find(id="no-models")) == bool(package["models"]):
            found.append(f"{name}: says whether it declares a model wrongly")
    for name, report in _values_reports().items():
        declared = [
            {"Provider": model["provider"], "Base model": model["base"], "Adapter": model["adapter"]}
            for model in report.frontmatter.get("models", [])
        ]
        shown = [{term: model["fields"][term] for term in ("Provider", "Base model", "Adapter")} for model in _models_shown(_package_page(_values_site(), name))]
        if shown != declared:
            found.append(f"values/{name}: the models shown are {shown}, expected {declared}")
    return found


# What a page for a package with nothing Claude Code reads says, by what was seen, from the
# specification, written here by hand.
SINGLE_FILE_PHRASES = {
    "nothing-to-use": "nothing to use yet",
    "refused": "cannot be installed there yet",
    "not-tried": "has not been tried",
}


def claude_code() -> list[str]:
    """The commands name the repository, the marketplace and the package; every page says
    Claude Code gets tools and skills and not the prompt; a package with no server and no
    skill has the wording for what was seen, and when Claude Code refused one, no commands."""
    found = []
    for phrase in ("tools and skills", "not its prompt"):
        if phrase not in page.CLAUDE_CODE_GETS:
            found.append(f"the sentence on what Claude Code gets lacks {phrase!r}")
    for outcome, phrase in SINGLE_FILE_PHRASES.items():
        if phrase not in page.CLAUDE_CODE_SINGLE_FILE[outcome]:
            found.append(f"the {outcome} wording lacks {phrase!r}")
        out = _fixture_site(claude_code_single_file=outcome)
        for name, package in _site_manifest()["packages"].items():
            root = _package_page(out, name)
            gets = root.one(id="claude-code-gets")
            if gets is None or gets.text() != page.CLAUDE_CODE_GETS:
                found.append(f"{outcome}: {name}: does not say what Claude Code gets")
            note = root.find(id="claude-code-note")
            commands = root.one(tag="ol", id="claude-code-commands")
            shown = None if commands is None else [item.text() for item in commands.find(tag="li")]
            wanted = ["/plugin marketplace add someone/collection", f"/plugin install {name}@test-marketplace"]
            if package["claude_code"] == "single-file":
                if len(note) != 1 or note[0].text() != page.CLAUDE_CODE_SINGLE_FILE[outcome]:
                    found.append(f"{outcome}: {name}: has no single-file wording for {outcome}")
                if outcome == "refused":
                    wanted = None
            elif note:
                found.append(f"{outcome}: {name}: has the single-file wording, and declares a server or a skill")
            if shown != wanted:
                found.append(f"{outcome}: {name}: the commands are {shown}, expected {wanted}")
    return found


def _relative_link_problems(label: str, out: Path) -> list[str]:
    found = []
    internal = 0
    for path in sorted(out.rglob("*.html")):
        from_root = path.relative_to(out).as_posix()
        for element in parse_page(path).elements():
            for attribute in ("href", "src"):
                target = element.attributes.get(attribute)
                if target is None:
                    continue
                scheme = urlsplit(target).scheme
                if scheme:
                    if scheme != "https":
                        found.append(f"{label}: {from_root} links to {target!r}, which is not https")
                    continue
                internal += 1
                if target.startswith("/"):
                    found.append(f"{label}: {from_root} links to {target!r}, from the server's root")
                    continue
                resolved = urlsplit(urljoin(f"https://pages.example.org/project/{from_root}", target)).path
                if not resolved.startswith("/project/"):
                    found.append(f"{label}: {from_root} links to {target!r}, outside the site")
                    continue
                inside = resolved[len("/project/"):]
                if not inside or inside.endswith("/"):
                    inside += "index.html"
                if not (out / inside).is_file():
                    found.append(f"{label}: {from_root} links to {target!r}, and no built file is there")
    if not internal:
        found.append(f"{label}: no link between built pages was found, so nothing was checked")
    return found


def relative_links() -> list[str]:
    """No link between built pages starts with /, and each resolves to a built file when the
    site is served from a subdirectory. Every other link is https."""
    return [
        problem
        for label, out in (("the page fixture", _fixture_site()), ("values/", _values_site()))
        for problem in _relative_link_problems(label, out)
    ]


def footer() -> list[str]:
    """Every page says that listing is not endorsement and links to the policy, the standard
    and the contributing guide."""
    found = []
    real = settings.load()
    base = f"{real.repository_url}/blob/{real.branch}"
    for label, out, expected in (
        ("the page fixture", _fixture_site(), _site_manifest()["footer"]),
        ("values/", _values_site(), {"policy": f"{base}/POLICY.md", "standard": f"{base}/spec/specification.md", "contributing": f"{base}/CONTRIBUTING.md"}),
    ):
        for path in sorted(out.rglob("*.html")):
            root = parse_page(path)
            line = root.one(id="not-endorsement")
            if line is None or "is not endorsing it" not in line.text():
                found.append(f"{label}: {path.relative_to(out)} does not say that listing is not endorsement")
            for key, href in expected.items():
                anchor = root.one(tag="a", id=f"{key}-link")
                if anchor is None or anchor.attributes.get("href") != href:
                    found.append(f"{label}: {path.relative_to(out)} does not link to the {key} at {href}")
    return found


# The documents every page links to, by the link's id, as files in the repository.
LINKED_DOCUMENTS = {"policy": "POLICY.md", "contributing": "CONTRIBUTING.md"}


def _linked_document_problems(label: str, out: Path, root: Path) -> list[str]:
    """Both documents are files in the repository at `root`, and every page links to each,
    on the settings' branch."""
    real = settings.load()
    base = f"{real.repository_url}/blob/{real.branch}/"
    found = [f"{label}: {file} is not a file in the repository" for file in LINKED_DOCUMENTS.values() if not (root / file).is_file()]
    pages = sorted(out.rglob("*.html"))
    if not pages:
        found.append(f"{label}: no page was found, so nothing was checked")
    for path in pages:
        where = f"{label}: {path.relative_to(out).as_posix()}"
        page_root = parse_page(path)
        for key, file in LINKED_DOCUMENTS.items():
            anchor = page_root.one(tag="a", id=f"{key}-link")
            href = None if anchor is None else anchor.attributes.get("href")
            if href != base + file:
                found.append(f"{where} does not link to {base + file}: {href!r}")
    return found


def policy_linked() -> list[str]:
    """POLICY.md and CONTRIBUTING.md are in the repository, and every page of the site built
    from values/ links to both."""
    return _linked_document_problems("values/", _values_site(), REPO_ROOT)


def chatbot_link() -> list[str]:
    """No "try it" link while the setting is empty; with it set, each package page links to
    the pattern with its own name."""
    found = []
    out = _fixture_site()
    for path in sorted(out.rglob("*.html")):
        if parse_page(path).find(id="try-it"):
            found.append(f"{path.relative_to(out)} has a try-it link, with the setting empty")
    out = _fixture_site(chatbot_link="https://chat.example.org/?value-system={name}")
    if parse_page(out / "index.html").find(id="try-it"):
        found.append("the list page has a try-it link")
    for name in _site_manifest()["packages"]:
        anchor = _package_page(out, name).one(tag="a", id="try-it")
        expected = f"https://chat.example.org/?value-system={name}"
        if anchor is None or anchor.attributes.get("href") != expected or anchor.text() != expected:
            found.append(f"{name}: no try-it link to {expected}, with the address as its text")
    return found


# The list page's search and filters. The script is not run here: these tests check the keys
# written into the page, by comparing them as the script compares them, and a browser tried
# by hand checks the script.

FILTER_SELECTS = {"tradition": "filter-tradition", "language": "filter-language", "claim": "filter-claim"}
CLAIM_ORDER = ("individual", "organization", "official")


def _fold(text: str) -> str:
    """The letters A to Z to lower case and nothing else, written here apart from the page
    module's."""
    return "".join(chr(ord(character) + 32) if "A" <= character <= "Z" else character for character in text)


def _item_name(item: Element) -> str | None:
    link = item.one(tag="a")
    return None if link is None else link.text()


def _keeps(key: str, item: Element, value: str | None) -> bool:
    """Whether a filter's choice keeps a list item, compared as the list page's script does."""
    if key == "tradition":
        return item.attributes.get("data-tradition") == value
    if key == "language":
        return value in (item.attributes.get("data-languages") or "").split(" ")
    return item.attributes.get("data-claim") == value


def _filters_shown(out: Path) -> dict:
    """Each filter's choices after its first, with the label shown and the names of the items
    each keeps, in the list's order. A filter with no select, or whose first choice is not
    the empty one that keeps everything, is None."""
    root = parse_page(out / "index.html")
    items = _list_items(out)
    shown = {}
    for key, select_id in FILTER_SELECTS.items():
        select = root.one(tag="select", id=select_id)
        options = [] if select is None else select.find(tag="option")
        if not options or options[0].attributes.get("value") != "":
            shown[key] = None
            continue
        shown[key] = [
            {"label": option.text(), "members": [_item_name(item) for item in items if _keeps(key, item, option.attributes.get("value"))]}
            for option in options[1:]
        ]
    return shown


def _search_problems(label: str, items: dict[str, Element], parts: dict[str, list[str]]) -> list[str]:
    """Each item's search text is folded and holds each of its parts, folded."""
    found = []
    for name, wanted in parts.items():
        item = items.get(name)
        text = None if item is None else item.attributes.get("data-search")
        if text is None:
            found.append(f"{label}: {name} has no search text")
            continue
        if text != _fold(text):
            found.append(f"{label}: {name}: the search text is not folded: {text!r}")
        missing = [part for part in wanted if _fold(part) not in text]
        if missing:
            found.append(f"{label}: {name}: the search text lacks {missing}")
    return found


def filter_keys() -> list[str]:
    """Each filter's choices keep exactly the packages site.json gives, and for values/ the
    packages worked out here from the checker's reading. The traditions Islam and islam are
    one choice. Each item's search text holds its name, description, steward, tradition and
    tags, and each search in site.json leaves the packages it gives."""
    found = []
    manifest = _site_manifest()
    out = _fixture_site()
    spellings = {manifest["packages"][name]["tradition"].split(", ")[0] for name in ("adab-circle", "zakat-notes")}
    if len(spellings) != 2 or len({_fold(spelling) for spelling in spellings}) != 1:
        found.append(f"the page fixture's two traditions that differ only in case are {spellings}")
    shown = _filters_shown(out)
    for key in FILTER_SELECTS:
        if shown[key] != manifest["filters"][key]:
            found.append(f"the page fixture: the {key} filter keeps {shown[key]}, expected {manifest['filters'][key]}")
    items = {_item_name(item): item for item in _list_items(out)}
    found += _search_problems("the page fixture", items, {
        name: [name, package["description"], package["steward"]]
        + [part for label, value in package["details"] if label in ("Tradition", "Tags") for part in value.split(", ")]
        for name, package in manifest["packages"].items()
    })
    for search in manifest["searches"]["queries"]:
        query = _fold(search["query"].strip())
        kept = [name for name, item in items.items() if query in (item.attributes.get("data-search") or "")]
        if kept != search["members"]:
            found.append(f"the page fixture: a search for {search['query']!r} keeps {kept}, expected {search['members']}")

    reports = _values_reports()
    groups: dict[str, dict] = {key: {} for key in FILTER_SELECTS}
    parts = {}
    for name in sorted(reports):
        frontmatter = reports[name].frontmatter
        if "tradition" in frontmatter:
            first = frontmatter["tradition"][0]
            groups["tradition"].setdefault(_fold(first), {"label": first, "members": []})["members"].append(name)
        for language in frontmatter.get("languages", []):
            members = groups["language"].setdefault(_fold(language), {"label": language, "members": []})["members"]
            if name not in members:
                members.append(name)
        claim = frontmatter["steward"]["claim"]
        groups["claim"].setdefault(claim, {"label": claim, "members": []})["members"].append(name)
        parts[name] = [name, frontmatter["description"], frontmatter["steward"]["name"], *frontmatter.get("tradition", []), *frontmatter.get("tags", [])]
    expected = {
        "tradition": [groups["tradition"][key] for key in sorted(groups["tradition"])],
        "language": [groups["language"][key] for key in sorted(groups["language"])],
        "claim": [groups["claim"][claim] for claim in CLAIM_ORDER if claim in groups["claim"]],
    }
    shown = _filters_shown(_values_site())
    for key in FILTER_SELECTS:
        if shown[key] != expected[key]:
            found.append(f"values/: the {key} filter keeps {shown[key]}, expected {expected[key]}")
    found += _search_problems("values/", {_item_name(item): item for item in _list_items(_values_site())}, parts)
    return found


def controls_hidden_without_script() -> list[str]:
    """The search box and the filters are in the list page as delivered, inside an element
    with the hidden attribute, which only the script removes. No list item is hidden. The one
    script is the site's own, by relative address, with nothing written inside it."""
    found = []
    for label, out in (("the page fixture", _fixture_site()), ("values/", _values_site())):
        root = parse_page(out / "index.html")
        controls = root.one(tag="div", id="filters")
        if controls is None or "hidden" not in controls.attributes:
            found.append(f"{label}: the filter controls are not hidden as delivered")
        else:
            for control_id in ("search", *FILTER_SELECTS.values()):
                if controls.one(id=control_id) is None:
                    found.append(f"{label}: the control {control_id} is not among the hidden controls")
        no_match = root.one(id="no-match")
        if no_match is None or "hidden" not in no_match.attributes:
            found.append(f"{label}: the line saying nothing matches is not hidden as delivered")
        hidden = [_item_name(item) for item in _list_items(out) if "hidden" in item.attributes]
        if hidden:
            found.append(f"{label}: the list hides {hidden} as delivered")
        scripts = [(script.attributes.get("src"), script.text()) for script in root.find(tag="script")]
        if scripts != [("assets/list.js", "")]:
            found.append(f"{label}: the list page's scripts are {scripts}, expected only assets/list.js")
    return found


# The content security policy, written here by hand.
CONTENT_SECURITY_POLICY = "default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'"
POLICY_ELEMENT = f'<meta http-equiv="Content-Security-Policy" content="{CONTENT_SECURITY_POLICY}">\n'


def _csp_problems(label: str, out: Path) -> list[str]:
    """Every page carries the policy once, exactly, in its head and before anything it loads."""
    found = []
    pages = sorted(out.rglob("*.html"))
    if not pages:
        found.append(f"{label}: no page was found, so nothing was checked")
    for path in pages:
        where = f"{label}: {path.relative_to(out).as_posix()}"
        root = parse_page(path)
        policies = [element for element in root.find(tag="meta") if (element.attributes.get("http-equiv") or "").lower() == "content-security-policy"]
        if len(policies) != 1 or policies[0].attributes.get("content") != CONTENT_SECURITY_POLICY:
            found.append(f"{where} does not carry the content security policy once, exactly")
            continue
        policy = policies[0]
        if policy.parent is None or policy.parent.tag != "head":
            found.append(f"{where}: the policy is not in the head")
        order = list(root.elements())
        earlier = [element.tag for element in order[:order.index(policy)] if element.tag in ("link", "script", "style")]
        if earlier:
            found.append(f"{where}: {earlier} come before the policy")
    return found


def csp_present() -> list[str]:
    """Every page of every site built here carries the content security policy."""
    hostile, _ = _hostile_collection()
    return [
        problem
        for label, out in (
            ("the page fixture", _fixture_site()),
            ("values/", _values_site()),
            ("the hostile package", _site(hostile, _hostile_settings())),
        )
        for problem in _csp_problems(label, out)
    ]


# The hostile package: markup in every field the standard lets
# hold it, written at test time and never committed, because a committed file name with <, >
# or " would stop the repository being cloned on Windows. Each field carries its own mark, so
# a mark found in an attribute says which field leaked.

HOSTILE_NAME = "hostile"


def _markup(mark: str) -> str:
    """A script tag, an image tag with an event handler, a Markdown link, and & ' and ", in
    63 characters for a mark of two, which a tradition's 64 allows."""
    return f"<script>{mark}</script><img src=x onerror={mark}>[{mark}](javascript:{mark})&'\""


HOSTILE_FIELDS = {
    "description": _markup("q1"),
    "before core": _markup("q2"),
    "core": _markup("q3"),
    "section": _markup("q4"),
    "license": _markup("q5"),
    "tradition": [_markup("q6"), _markup("q7")],
    "authors": [_markup("q8")],
    # A steward's name cannot hold <, > or ".
    "steward": "Q & 'Steward' [q9](javascript:q9) onerror=q9",
    "base": _markup("qb"),
    "adapter": _markup("qc"),
    "model description": _markup("qd"),
    "server url": "https://server.example.org/" + _markup("qe"),
    "skill description": _markup("qf"),
    # A file name cannot hold /.
    "file": "<script><img src=x onerror=qg>[qg](javascript:qg)&'\".md",
    # Shown as text, because an example's steward is not checked. The schema allows ' and &.
    "steward url": "https://steward.example.org/?a='qh'&b=(qh)",
}
HOSTILE_MARKS = ("q1", "q2", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "qb", "qc", "qd", "qe", "qf", "qg", "qh")
# Every element and attribute the templates make, written here by hand.
SITE_TAGS = {
    "html", "head", "meta", "title", "link", "script", "body", "header", "main", "footer", "section", "div",
    "h1", "h2", "h3", "p", "a", "span", "code", "pre", "ul", "ol", "li", "dl", "dt", "dd",
    "label", "input", "select", "option",
}
SITE_ATTRIBUTES = {
    "lang", "charset", "http-equiv", "content", "name", "rel", "href", "src", "defer", "id", "class", "hidden",
    "for", "type", "value", "data-search", "data-tradition", "data-languages", "data-claim",
}
LOADING_TAGS = {"script", "link", "style", "img", "iframe", "frame", "object", "embed", "source", "video", "audio", "base"}


def _hostile_settings() -> settings.Settings:
    """Its licence is markup, which C2 refuses, so it is listed as an example."""
    return _site_settings(examples=(HOSTILE_NAME,))


def _hostile_collection() -> tuple[Path, dict]:
    """The collection holding the hostile package, written into this run's directory once,
    and what its pages must show."""
    collection_path = _work / "hostile-collection"
    fields = HOSTILE_FIELDS
    if not collection_path.exists():
        folder = collection_path / HOSTILE_NAME
        (folder / "skills" / "hostile-skill").mkdir(parents=True)
        (folder / "references").mkdir()
        quoted = json.dumps
        frontmatter = "\n".join([
            "---",
            f"name: {HOSTILE_NAME}",
            f"description: {quoted(fields['description'])}",
            "steward:",
            f"  name: {quoted(fields['steward'])}",
            "  claim: official",
            f"  url: {quoted(fields['steward url'])}",
            "version: 1.0.0",
            f"license: {quoted(fields['license'])}",
            f"authors: [{', '.join(quoted(author) for author in fields['authors'])}]",
            f"tradition: [{', '.join(quoted(item) for item in fields['tradition'])}]",
            "languages: [en]",
            "tags: [hostile]",
            "persistence:",
            "  reinject:",
            f"    section: {quoted(fields['section'])}",
            "models:",
            "  - provider: test-provider",
            f"    base: {quoted(fields['base'])}",
            f"    adapter: {quoted(fields['adapter'])}",
            f"    description: {quoted(fields['model description'])}",
            "---",
        ])
        body = f"{fields['before core']}\n\n## {fields['section']}\n\n{fields['core']}\n"
        (folder / "VALUES.md").write_text(f"{frontmatter}\n{body}", encoding="utf-8")
        (folder / ".mcp.json").write_text(json.dumps({"mcpServers": {"archive": {"url": fields["server url"]}}}), encoding="utf-8")
        (folder / "skills" / "hostile-skill" / "SKILL.md").write_text(
            f"---\nname: hostile-skill\ndescription: {quoted(fields['skill description'])}\n---\nDo nothing.\n", encoding="utf-8")
        (folder / "references" / fields["file"]).write_text("A bundled text.\n", encoding="utf-8")
    verdict = collection.judge(collection_path, _hostile_settings())
    if not verdict.accepted:
        raise RuntimeError(f"the hostile package was refused: {verdict}")
    report = verdict.packages[HOSTILE_NAME].report
    shown_on_both = [fields["description"], fields["steward"], *fields["tradition"]]
    return collection_path, {
        "index.html": shown_on_both,
        f"values/{HOSTILE_NAME}/index.html": shown_on_both + [
            fields["steward url"], fields["license"], *fields["authors"], fields["section"], fields["core"],
            fields["base"], fields["adapter"], fields["model description"], fields["server url"],
            fields["skill description"], f"references/{fields['file']}",
        ],
        "body": report.body,
        "core": report.core,
        "search": _fold("\n".join([HOSTILE_NAME, fields["description"], fields["steward"], *fields["tradition"], "hostile"])),
    }


def _carries_package_text(element: Element, attribute: str, value: str, repository_url: str) -> bool:
    """The only places package text may reach an attribute: a list item's search text and
    tradition key, a tradition filter's choice, and a link into the repository, whose path
    is URL-encoded."""
    if (element.tag, attribute) in (("li", "data-search"), ("li", "data-tradition"), ("option", "value")):
        return True
    return (
        (element.tag, attribute) == ("a", "href")
        and value.startswith(f"{repository_url}/")
        and not any(character in value for character in "<>\"' ")
    )


def _hostile_problems(label: str, out: Path, hostile: dict) -> list[str]:
    """Every hostile string is shown as text where it belongs. No element or attribute is made
    from package text: every element and attribute is one the templates make, no attribute is
    an event handler, and package text reaches only the attributes allowed above, holding
    exactly what is expected. Nothing is loaded but the site's own stylesheet and script."""
    found = []
    repository_url = _hostile_settings().repository_url
    pages = [where for where in hostile if where.endswith(".html")]
    built = sorted(path.relative_to(out).as_posix() for path in out.rglob("*.html"))
    if built != sorted(pages):
        found.append(f"{label}: built {built}, expected {sorted(pages)}")
    for where in pages:
        try:
            root = parse_page(out / where)
        except (OSError, ValueError) as error:
            found.append(f"{label}: {where} cannot be read as the site's markup: {error}")
            continue
        text = root.text()
        found += [f"{label}: {where} does not show {string!r} as text" for string in hostile[where] if string not in text]
        up = "../" * where.count("/")
        for element in root.elements():
            if element.tag not in SITE_TAGS:
                found.append(f"{label}: {where} holds a <{element.tag}> element, which no template makes")
            if element.tag in LOADING_TAGS:
                own = (
                    (element.tag == "link" and element.attributes == {"rel": "stylesheet", "href": f"{up}assets/site.css"})
                    or (element.tag == "script" and where == "index.html" and element.attributes == {"src": "assets/list.js", "defer": None} and not element.text())
                )
                if not own:
                    found.append(f"{label}: {where} loads something with <{element.tag} {element.attributes}>")
            for attribute, value in element.attributes.items():
                if attribute.startswith("on"):
                    found.append(f"{label}: {where} has an event handler, {attribute}, on <{element.tag}>")
                elif attribute not in SITE_ATTRIBUTES:
                    found.append(f"{label}: {where} has an attribute {attribute!r} on <{element.tag}>, which no template makes")
                elif value is not None and any(mark in value.lower() for mark in HOSTILE_MARKS) and not _carries_package_text(element, attribute, value, repository_url):
                    found.append(f"{label}: {where}: package text reached the {attribute} of <{element.tag}>: {value!r}")
        if where == "index.html":
            item = next((item for item in _list_items(out) if _item_name(item) == HOSTILE_NAME), None)
            first = HOSTILE_FIELDS["tradition"][0]
            if item is None:
                found.append(f"{label}: {where} does not list {HOSTILE_NAME}")
            else:
                keys = {key: item.attributes.get(key) for key in ("data-search", "data-tradition", "data-languages", "data-claim")}
                wanted = {"data-search": hostile["search"], "data-tradition": _fold(first), "data-languages": "en", "data-claim": "official"}
                if keys != wanted:
                    found.append(f"{label}: {where}: the list item's keys are {keys}, expected {wanted}")
            select = root.one(tag="select", id="filter-tradition")
            choices = [] if select is None else [(option.attributes.get("value"), option.text()) for option in select.find(tag="option")[1:]]
            if choices != [(_fold(first), first)]:
                found.append(f"{label}: {where}: the tradition choices are {choices}, expected the one for {first!r}")
        else:
            for element_id, expected in (("body", hostile["body"]), ("core", hostile["core"])):
                shown = root.one(tag="pre", id=element_id)
                if shown is None or shown.text() != expected:
                    found.append(f"{label}: {where}: the {element_id} block is not exactly {expected!r}")
            heading = root.one(tag="h3", id="core-heading")
            if heading is None or HOSTILE_FIELDS["section"] not in heading.text():
                found.append(f"{label}: {where}: the core's heading does not show the section's name")
    return found


def hostile_text() -> list[str]:
    """A package with markup in every field that allows it is built into pages that show all
    of it as text, with the pages' own markup unchanged around it."""
    collection_path, hostile = _hostile_collection()
    return _hostile_problems("the hostile package", _site(collection_path, _hostile_settings()), hostile)


def _broken_copy(out: Path, name: str, page_path: str, old: str, new: str) -> Path | None:
    """A copy of a built site with one page changed on purpose, or None when the text to
    change is not on the page, so that the break cannot be made."""
    copy = _work / name
    shutil.copytree(out, copy)
    target = copy / page_path
    text = target.read_text(encoding="utf-8")
    if old not in text:
        return None
    target.write_text(text.replace(old, new, 1), encoding="utf-8")
    return copy


def deliberate_breaks() -> list[str]:
    """The checks behind hostile_text, relative_links, claim_wording, csp_present and
    policy_linked each report a site broken on purpose: built with autoescaping off, with a
    link from the server's root, with a "verified" badge, with a page that lacks the content
    security policy, and read against a repository without POLICY.md and CONTRIBUTING.md or
    with a page whose policy link names another file."""
    collection_path, hostile = _hostile_collection()
    unbroken = site.environment

    def unescaped() -> jinja2.Environment:
        environment = unbroken()
        environment.autoescape = False
        return environment

    site.environment = unescaped
    try:
        escaping_off = _work / "break-escaping"
        site.build(collection_path, escaping_off, _hostile_settings())
    finally:
        site.environment = unbroken
    found = []
    if not any(problem.startswith(f"broken: values/{HOSTILE_NAME}/index.html ") for problem in _hostile_problems("broken", escaping_off, hostile)):
        found.append(f"hostile_text's check does not report values/{HOSTILE_NAME}/index.html, built with autoescaping off")
    fixture = _fixture_site()
    for check, where, old, new, problems_in in (
        ("relative_links", "index.html", 'href="values/index/', 'href="/values/index/', _relative_link_problems),
        ("claim_wording", "values/index/index.html", '<h1 id="name">', '<p class="badge">Verified ✓</p>\n<h1 id="name">', _badge_problems),
        ("csp_present", "values/search/index.html", POLICY_ELEMENT, "", _csp_problems),
    ):
        broken = _broken_copy(fixture, f"break-{check}", where, old, new)
        if broken is None:
            found.append(f"{check}: {where} does not hold {old!r}, so it could not be broken on purpose")
        elif not any(problem.startswith(f"broken: {where} ") for problem in problems_in("broken", broken)):
            found.append(f"{check}'s check does not report {where}, broken on purpose")
    values_site = _values_site()
    no_documents = _work / "break-policy_linked-repository"
    no_documents.mkdir()
    reported = _linked_document_problems("broken", values_site, no_documents)
    for file in LINKED_DOCUMENTS.values():
        if f"broken: {file} is not a file in the repository" not in reported:
            found.append(f"policy_linked's check does not report {file} missing from a repository without it")
    where = "values/plain-speaking/index.html"
    broken = _broken_copy(values_site, "break-policy_linked-page", where, '/POLICY.md"', '/POLICY.txt"')
    if broken is None:
        found.append(f"policy_linked: {where} does not hold a link to POLICY.md, so it could not be broken on purpose")
    elif not any(problem.startswith(f"broken: {where} ") for problem in _linked_document_problems("broken", broken, REPO_ROOT)):
        found.append(f"policy_linked's check does not report {where}, broken on purpose")
    return found


def all_or_nothing() -> list[str]:
    """A refused package, or a collection the checker cannot judge, leaves no output. An
    existing output is refused and left as it was, and so is an output with nowhere to go and
    a collection with no package. A build that fails while writing leaves nothing behind."""
    found = []
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        copy = work / "collection"
        shutil.copytree(SITE_FIXTURE, copy)

        def left() -> list[str]:
            return sorted(path.name for path in work.iterdir() if path.name not in ("collection", "existing", "empty"))

        shutil.copytree(RULE_FIXTURES / "c2-no-version" / "c2-no-version", copy / "c2-no-version")
        ran = _command("build", str(copy), "--out", str(work / "site"))
        output = ran.stdout.decode("utf-8")
        if ran.returncode != 1 or "C2:no-version" not in output or "nothing was built" not in output:
            found.append(f"a build with a refused package exited {ran.returncode} and printed {output!r}")
        if left():
            found.append(f"a build with a refused package left {left()}")
        shutil.rmtree(copy / "c2-no-version")

        depth = 100_000
        (copy / "index" / ".mcp.json").write_text('{"mcpServers": ' + "[" * depth + "]" * depth + "}", encoding="utf-8")
        ran = _command("build", str(copy), "--out", str(work / "site"))
        if ran.returncode != 2 or b"C1:could-not-judge" not in ran.stderr:
            found.append(f"a build of a collection that could not be judged exited {ran.returncode} with {ran.stderr!r}")
        if left():
            found.append(f"a build of a collection that could not be judged left {left()}")
        (copy / "index" / ".mcp.json").unlink()

        existing = work / "existing"
        existing.mkdir()
        (existing / "keep.txt").write_bytes(b"kept\n")
        (work / "empty").mkdir()
        for label, arguments, says in (
            ("into an existing directory", [str(copy), "--out", str(existing)], "already exists"),
            ("into a directory that does not exist", [str(copy), "--out", str(work / "missing" / "site")], "is not a directory"),
            ("of a collection with no package", [str(work / "empty"), "--out", str(work / "site")], "holds no package folders"),
        ):
            ran = _command("build", *arguments)
            if ran.returncode != 2 or says not in ran.stderr.decode("utf-8"):
                found.append(f"a build {label} exited {ran.returncode} with {ran.stderr!r}, expected 2 and {says!r}")
        if sorted(path.name for path in existing.iterdir()) != ["keep.txt"] or (existing / "keep.txt").read_bytes() != b"kept\n":
            found.append("a build into an existing directory changed it")
        if left():
            found.append(f"a refused build left {left()}")

        kept = site.ASSETS
        site.ASSETS = ("missing.css",)
        try:
            site.build(copy, work / "written", _site_settings())
            found.append("a build whose stylesheet is missing did not fail")
        except FileNotFoundError:
            pass
        finally:
            site.ASSETS = kept
        if left():
            found.append(f"a build that failed while writing left {left()}")
    return found


def page_guards() -> list[str]:
    """Reading a page refuses, with an error naming the cause, what the collection rules
    never let through: a local server and a skill folder with no skill file."""
    found = []
    report = collection.judge(RULE_FIXTURES / "accepted", settings.load()).packages["accepted"].report
    with tempfile.TemporaryDirectory() as temporary:
        for label, damage, says in (
            ("a local server", lambda folder: (folder / ".mcp.json").write_text('{"mcpServers": {"tool": {"command": "run"}}}', encoding="utf-8"), "'tool'"),
            ("a skill folder with no skill file", lambda folder: (folder / "skills" / "empty").mkdir(parents=True), "'empty'"),
        ):
            folder = Path(temporary) / label.replace(" ", "-") / "accepted"
            shutil.copytree(RULE_FIXTURES / "accepted" / "accepted", folder)
            damage(folder)
            try:
                page.read(folder, report, settings.load())
                found.append(f"a page was read for a package with {label}")
            except Exception as error:
                if not isinstance(error, ValueError) or says not in str(error):
                    found.append(f"reading a package with {label} raised {error!r}, not a ValueError naming it")
    return found


def _checker_entries() -> list[dict]:
    """What the standard's checker's own marketplace command prints for values/, run from
    the repository root."""
    ran = subprocess.run(
        [sys.executable, "-m", "values_checker", "marketplace", "values/", "--root", "."],
        cwd=REPO_ROOT, capture_output=True, check=False,
    )
    if ran.returncode != 0:
        raise RuntimeError(f"the checker's marketplace command exited {ran.returncode} with {ran.stderr!r}")
    return json.loads(ran.stdout.decode("utf-8"))


def marketplace_matches_checker() -> list[str]:
    """The document's plugins are, value for value, what the standard's checker prints for
    values/. Its name, owner and description are the settings'. It is JSON indented two
    spaces, with non-ASCII letters kept and a final line feed, and --write writes exactly
    the text the command prints."""
    found = []
    used = settings.load()
    printed = _command("marketplace", "values/")
    if printed.returncode != 0:
        return [f"marketplace values/ exited {printed.returncode} with {printed.stderr!r}"]
    made = json.loads(printed.stdout.decode("utf-8"))
    if made.get("plugins") != _checker_entries():
        found.append("the plugins are not, value for value, what the checker's marketplace command prints for values/")
    head = {key: value for key, value in made.items() if key != "plugins"}
    wanted = {"name": used.marketplace_name, "owner": {"name": used.marketplace_owner}, "description": used.marketplace_description}
    if head != wanted:
        found.append(f"the document's name, owner and description are {head!r}, expected {wanted!r}")
    if printed.stdout != marketplace.text(made).encode("utf-8"):
        found.append("the printed document is not the text the file holds")
    if marketplace.text({"name": "é", "plugins": [1]}) != '{\n  "name": "é",\n  "plugins": [\n    1\n  ]\n}\n':
        found.append(f"the file's text is {marketplace.text({'name': 'é', 'plugins': [1]})!r}, not two-space JSON with é kept and a final line feed")
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "marketplace.json"
        wrote = _command("marketplace", "values/", "--write", str(path))
        if wrote.returncode != 0 or not path.is_file() or path.read_bytes() != printed.stdout:
            found.append(f"marketplace --write exited {wrote.returncode} and did not write the printed document")
        elif sorted(os.listdir(temporary)) != ["marketplace.json"]:
            found.append(f"marketplace --write left {sorted(os.listdir(temporary))}")
        elif path.stat().st_mode & 0o777 != 0o644:
            found.append(f"the written file's mode is {path.stat().st_mode & 0o777:o}, not 644")
    return found


ADDED_ENTRY = {
    "name": "accepted",
    "source": "./values/accepted",
    "description": "A small package made to test the collection rules. Vouched for by Sam Example (individual).",
    "version": "1.0.0",
    "author": {"name": "Sam Example"},
    "license": "CC-BY-4.0",
}


def added_package() -> list[str]:
    """A package folder added to a copy of values/ appears in the marketplace document and in
    the built site after one run of each command, and nothing else changes."""
    found = []
    before = _checker_entries()
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        copy = work / "values"
        shutil.copytree(VALUES_DIR, copy)
        shutil.copytree(RULE_FIXTURES / "accepted" / "accepted", copy / "accepted")
        made = _command("marketplace", str(copy))
        built = _command("build", str(copy), "--out", str(work / "site"))
        if made.returncode != 0 or built.returncode != 0:
            return [f"marketplace exited {made.returncode} and build exited {built.returncode}: {made.stderr!r} {built.stderr!r}"]
        plugins = json.loads(made.stdout.decode("utf-8"))["plugins"]
        added = [entry for entry in plugins if entry["name"] == "accepted"]
        if added != [ADDED_ENTRY]:
            found.append(f"the added package's entries are {added}, expected [{ADDED_ENTRY}]")
        if [entry for entry in plugins if entry["name"] != "accepted"] != before:
            found.append("the entries for the packages already there changed")
        if [entry["name"] for entry in plugins] != sorted(entry["name"] for entry in plugins):
            found.append("the entries are not in order of name")
        if not (work / "site" / "values" / "accepted" / "index.html").is_file():
            found.append("the added package has no page")
        names = [_item_name(item) for item in _list_items(work / "site")]
        if names != sorted([entry["name"] for entry in before] + ["accepted"]):
            found.append(f"the list page shows {names}")
    return found


def marketplace_all_or_nothing() -> list[str]:
    """With a refused package, a collection that could not be judged, or no package at all,
    marketplace --write leaves an existing file's bytes as they were and creates no file where
    none was. A file with nowhere to go, and a directory, are refused. A write that fails part
    way leaves the old file and no temporary file. A write that succeeds replaces the file."""
    found = []
    kept = b"the file as it was\n"
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        copy = work / "values"
        shutil.copytree(VALUES_DIR, copy)
        existing = work / "existing" / "marketplace.json"
        existing.parent.mkdir()
        existing.write_bytes(kept)
        fresh = work / "fresh" / "marketplace.json"
        fresh.parent.mkdir()
        (work / "empty").mkdir()

        def left_as_it_was(label: str) -> list[str]:
            problems = []
            if sorted(os.listdir(existing.parent)) != ["marketplace.json"] or existing.read_bytes() != kept:
                problems.append(f"{label}: the existing file's folder holds {sorted(os.listdir(existing.parent))}, or the file changed")
            if os.listdir(fresh.parent):
                problems.append(f"{label}: a file was made where none was: {sorted(os.listdir(fresh.parent))}")
            return problems

        def refused(label: str, arguments: list[str], code: int, says: str) -> None:
            ran = _command("marketplace", *arguments)
            stderr = ran.stderr.decode("utf-8")
            if ran.returncode != code or says not in stderr or ran.stdout.strip():
                found.append(f"{label} exited {ran.returncode}, printed {ran.stdout!r} and said {stderr!r}; expected {code} and {says!r}")
            found.extend(left_as_it_was(label))

        shutil.copytree(RULE_FIXTURES / "c2-no-version" / "c2-no-version", copy / "c2-no-version")
        for target in (existing, fresh):
            refused(f"a refused package, written to {target.parent.name}", [str(copy), "--write", str(target)], 1, "C2:no-version")
        refused("a refused package, printed", [str(copy)], 1, "no marketplace document was made")
        shutil.rmtree(copy / "c2-no-version")

        depth = 100_000
        deep = copy / "plain-speaking" / ".mcp.json"
        deep.write_text('{"mcpServers": ' + "[" * depth + "]" * depth + "}", encoding="utf-8")
        refused("a collection that could not be judged", [str(copy), "--write", str(existing)], 2, "C1:could-not-judge")
        deep.unlink()

        refused("a collection with no package", [str(work / "empty"), "--write", str(existing)], 2, "holds no package folders")
        refused("a file with nowhere to go", [str(copy), "--write", str(work / "missing" / "marketplace.json")], 2, "is not a directory")
        if (work / "missing").exists():
            found.append("a file with nowhere to go made its folder")
        refused("a directory", [str(copy), "--write", str(fresh.parent)], 2, "is a directory")

        try:
            marketplace.write({"plugins": {"a set, which JSON cannot hold"}}, existing)
            found.append("a write whose document cannot be made into JSON did not fail")
        except TypeError:
            pass
        found.extend(left_as_it_was("a write that failed part way"))

        wrote = _command("marketplace", str(copy), "--write", str(existing))
        printed = _command("marketplace", str(copy))
        if wrote.returncode != 0 or existing.read_bytes() != printed.stdout:
            found.append(f"a write over an existing file exited {wrote.returncode} and did not leave the printed document")
        if sorted(os.listdir(existing.parent)) != ["marketplace.json"]:
            found.append(f"a write over an existing file left {sorted(os.listdir(existing.parent))}")
    return found


PUBLISH_PATHS = ["values/**", "browser/**", "spec/**", ".claude-plugin/marketplace.json", ".github/workflows/publish.yml"]
PUBLISH_GRANTS = {"build": {"contents": "write"}, "deploy": {"pages": "write", "id-token": "write"}}
PUBLISH_GUARD = '[ "$GITHUB_REF" != "refs/heads/main" ]'
PUBLISH_STEPS = (
    "values_browser build values/ --out _site",
    "values_browser marketplace values/ --write .claude-plugin/marketplace.json",
    "git push origin HEAD:main",
    "actions/upload-pages-artifact@",
)


def _step_index(steps: list[dict], marker: str) -> int | None:
    for index, step in enumerate(steps):
        if marker in (step.get("run") or "") or marker in (step.get("uses") or ""):
            return index
    return None


def _publish_problems(document: dict, text: str) -> list[str]:
    """Runs only on a push to main that touches the collection or the program, or by hand,
    and its first step fails a run on any branch but main. Reads the repository and nothing
    more, except that build may write contents and deploy may publish to Pages. One run at a
    time, none cancelled. The commit and the upload come after the build and the marketplace
    file, and no step runs once an earlier one fails."""
    found = []
    if document.get("permissions") != {"contents": "read"}:
        found.append(f"the top-level permissions are {document.get('permissions')!r}, not exactly contents: read")
    triggers = document.get("on")
    if not isinstance(triggers, dict) or set(triggers) != {"push", "workflow_dispatch"}:
        found.append(f"the triggers are {triggers!r}, not exactly push and workflow_dispatch")
    else:
        push = triggers["push"] or {}
        if push.get("branches") != ["main"]:
            found.append(f"push runs on branches {push.get('branches')!r}, not on main alone")
        if push.get("paths") != PUBLISH_PATHS:
            found.append(f"push runs for paths {push.get('paths')!r}, not {PUBLISH_PATHS}")
    concurrency = document.get("concurrency")
    if not isinstance(concurrency, dict) or not concurrency.get("group") or concurrency.get("cancel-in-progress") is not False:
        found.append(f"the concurrency is {concurrency!r}, not one group with cancel-in-progress: false")
    jobs = document.get("jobs") or {}
    granted = {name: job.get("permissions") for name, job in jobs.items()}
    if granted != PUBLISH_GRANTS:
        found.append(f"the jobs are granted {granted!r}, not {PUBLISH_GRANTS!r}")
    deploy = jobs.get("deploy") or {}
    environment = deploy.get("environment")
    if deploy.get("needs") != "build" or (environment.get("name") if isinstance(environment, dict) else environment) != "github-pages":
        found.append("deploy does not need build, or does not run in the github-pages environment")
    steps = (jobs.get("build") or {}).get("steps") or []
    if _step_index(steps, PUBLISH_GUARD) != 0 or "exit 1" not in steps[0].get("run", "") or steps[0].get("shell") != "bash":
        found.append("the build job's first step does not fail a run on any branch but main")
    order = [_step_index(steps, marker) for marker in PUBLISH_STEPS]
    if None in order or order != sorted(order):
        found.append(f"the build job's steps for {list(PUBLISH_STEPS)} are at {order}, not present and in that order")
    elif (steps[order[3]].get("with") or {}).get("path") != "_site":
        found.append("the upload is not of _site, where the site is built")
    for name, job in jobs.items():
        for item in [job] + list(job.get("steps") or []):
            if "if" in item or item.get("continue-on-error"):
                found.append(f"job {name} has a condition or continue-on-error, so a failure might not stop it")
    if "secrets." in text:
        found.append("the workflow names a secret")
    return found


def publish_permissions() -> list[str]:
    """publish.yml, read as YAML, meets _publish_problems. Each check is shown to catch a
    workflow broken on purpose."""
    text = PUBLISH_WORKFLOW.read_text(encoding="utf-8")
    found = _publish_problems(YAML(typ="safe").load(text), text)

    def steps(broken: dict) -> list:
        return broken["jobs"]["build"]["steps"]

    breaks = {
        "top-level write": lambda broken: broken.__setitem__("permissions", {"contents": "write"}),
        "deploy granted contents: write": lambda broken: broken["jobs"]["deploy"]["permissions"].__setitem__("contents", "write"),
        "build granted pages: write": lambda broken: broken["jobs"]["build"]["permissions"].__setitem__("pages", "write"),
        "a third job": lambda broken: broken["jobs"].__setitem__("extra", {"runs-on": "ubuntu-latest", "steps": []}),
        "a pull_request trigger": lambda broken: broken["on"].__setitem__("pull_request", None),
        "push to any branch": lambda broken: broken["on"].__setitem__("push", None),
        "spec/ left out of the paths": lambda broken: broken["on"]["push"].__setitem__("paths", [path for path in PUBLISH_PATHS if path != "spec/**"]),
        "the marketplace file left out of the paths": lambda broken: broken["on"]["push"].__setitem__("paths", [path for path in PUBLISH_PATHS if path != ".claude-plugin/marketplace.json"]),
        "cancel-in-progress": lambda broken: broken["concurrency"].__setitem__("cancel-in-progress", True),
        "the commit before the build": lambda broken: steps(broken).insert(0, steps(broken).pop(_step_index(steps(broken), "git push origin HEAD:main"))),
        "the upload before the marketplace file": lambda broken: steps(broken).insert(3, steps(broken).pop(_step_index(steps(broken), "actions/upload-pages-artifact@"))),
        "an upload that runs after a failure": lambda broken: steps(broken)[-1].__setitem__("if", "always()"),
        "deploy without the github-pages environment": lambda broken: broken["jobs"]["deploy"].pop("environment"),
        "no guard against a branch but main": lambda broken: steps(broken).pop(0),
        "the guard after the build": lambda broken: steps(broken).insert(5, steps(broken).pop(0)),
    }
    for label, damage in breaks.items():
        broken = YAML(typ="safe").load(text)
        damage(broken)
        if not _publish_problems(broken, text):
            found.append(f"the publish check did not report {label}")
    if not _publish_problems(YAML(typ="safe").load(text), text + "\n# ${{ secrets.TOKEN }}\n"):
        found.append("the publish check did not report a secret")
    return found


def no_built_pages() -> list[str]:
    """The repository holds no built page. Git's pattern is shown to reach into folders by
    finding the templates."""
    found = []
    for pattern, expected in (("*.html", False), ("*.jinja", True)):
        ran = subprocess.run(["git", "ls-files", "--", pattern], cwd=REPO_ROOT, capture_output=True, check=False)
        if ran.returncode != 0:
            found.append(f"git ls-files {pattern} failed: {ran.stderr!r}")
        elif bool(ran.stdout.strip()) != expected:
            found.append(f"git ls-files {pattern} lists {ran.stdout.decode('utf-8', 'backslashreplace').split()}")
    return found


TESTS = [
    checker_location,
    settings_keys,
    settings_values,
    network_blocked,
    rule_fixtures,
    could_not_judge,
    size_limit,
    examples_exemption,
    one_folder,
    workflow_permissions,
    site_pages_exist,
    list_fields_and_order,
    no_script_content,
    prompt_is_body,
    core_shown,
    standard_valid_fixtures,
    claim_wording,
    examples_wording,
    addresses,
    links,
    tools,
    models,
    claude_code,
    relative_links,
    footer,
    policy_linked,
    chatbot_link,
    filter_keys,
    controls_hidden_without_script,
    csp_present,
    hostile_text,
    deliberate_breaks,
    all_or_nothing,
    page_guards,
    marketplace_matches_checker,
    added_package,
    marketplace_all_or_nothing,
    publish_permissions,
    no_built_pages,
]


def run() -> list[str]:
    """Runs every test in order. The sites the page tests read are built once, into a
    temporary directory that lasts for the run."""
    global _work
    problems = []
    with tempfile.TemporaryDirectory() as temporary:
        _work = Path(temporary)
        _built.clear()
        try:
            for test in TESTS:
                problems += [f"{test.__name__}: {problem}" for problem in test()]
        finally:
            _work = None
            _built.clear()
    return problems
