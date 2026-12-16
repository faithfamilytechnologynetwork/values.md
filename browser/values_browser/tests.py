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

import values_checker
from ruamel.yaml import YAML
from values_checker import rules

from values_browser import changes, collection, page, settings, site

BROWSER_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BROWSER_DIR.parent
FIXTURES_DIR = BROWSER_DIR / "fixtures"
RULE_FIXTURES = FIXTURES_DIR / "rules"
SITE_FIXTURE = FIXTURES_DIR / "site"
STANDARD_FIXTURES = REPO_ROOT / "spec" / "fixtures"
VALUES_DIR = REPO_ROOT / "values"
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


def settings_values() -> list[str]:
    """A setting the program cannot use stops it with an error naming the setting: an
    outcome for Claude Code that is not one of the three, and a chatbot link with no place
    for the package's name."""
    found = []
    real = settings.load()
    for key, value in (("claude_code_single_file", "installed"), ("chatbot_link", "https://chat.example.org/")):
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
    for command in ("values_browser check values/", "values_browser build values/ --out", "values_browser tests"):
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
    """A list page, one page for each package and the stylesheet, and nothing else."""
    found = []
    for label, out, names in (
        ("the page fixture", _fixture_site(), list(_site_manifest()["packages"])),
        ("values/", _values_site(), list(settings.load().examples)),
    ):
        built = sorted(path.relative_to(out).as_posix() for path in out.rglob("*") if path.is_file())
        expected = sorted(["index.html", "assets/site.css"] + [f"values/{name}/index.html" for name in names])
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
    fixture that C3 or C4 refuses is skipped, and the skipped names are printed."""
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
            shutil.copytree(source, package, symlinks=True)
        verdict = site.build(work / "collection", work / "site", dataclasses.replace(settings.load(), examples=(name,)))
        if not verdict.accepted:
            broken = ["C1"] if verdict.not_judged is not None else verdict.packages[name].rules
            if set(broken) <= {"C3", "C4"}:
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
          f"skipped {len(skipped)}, refused by C3 or C4: {'; '.join(skipped) or 'none'}")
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
    for path in sorted(out.rglob("*.html")):
        if parse_page(path).find(tag="img") or parse_page(path).find(tag="svg"):
            found.append(f"{path.relative_to(out)} holds an image")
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


def relative_links() -> list[str]:
    """No link between built pages starts with /, and each resolves to a built file when the
    site is served from a subdirectory. Every other link is https."""
    found = []
    for label, out in (("the page fixture", _fixture_site()), ("values/", _values_site())):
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
    chatbot_link,
    all_or_nothing,
    page_guards,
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
