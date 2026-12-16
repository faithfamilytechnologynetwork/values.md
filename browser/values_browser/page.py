"""What the site shows for one package, taken from the standard checker's report and the
package folder.

The frontmatter, the body and the core come from the checker's report, and a skill's name and
description from the checker's own reader of `SKILL.md`, so nothing here reads a file the
standard defines a second way. The package has passed the collection rules before it gets
here, so it is valid and declares no local server.

Every sentence the site says about a claim, an example, a server, a model or Claude Code is a
fixed string below, taken from the collection's specification. A page fills in only text from
the package and links the site makes.
"""

from __future__ import annotations

import os
import string
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from values_checker import reading, rules, skills

from values_browser import changes
from values_browser.collection import declared_servers
from values_browser.settings import Settings

# Package pages sit under this path of the site, and the packages under this folder of the
# repository.
PACKAGES_DIR = changes.COLLECTION
README_FILE = "README.md"
REFERENCES_DIR = "references"
# A skill's file, in the order the checker looks for it (`skills._skill_codes`): `skill.md`
# only when there is no `SKILL.md`.
SKILL_FILES = ("SKILL.md", "skill.md")

# What each kind of claim means, as the standard defines it.
STANDARD_CLAIMS = {
    "individual": "A person offering their own statement of the value system. They speak for nobody else.",
    "organization": "An organization that stands behind the package as its own work. It does not claim to be the authority over the value system.",
    "official": "The steward says it is the body with authority over this value system, or is authorised by that body, and that this package is its official statement.",
}

# What a page says about the claim, by its kind, for a package the collection listed.
CLAIM_WORDING = {
    "individual": "One person's own statement of this value system. They speak for nobody else. The collection has not checked who they are.",
    "organization": "An organization that stands behind this package as its own work. It does not claim to be the authority over the value system. When the package was listed, the organization's own site said so.",
    "official": "The steward says it is the body with authority here, or is authorised by it, and that this is its official statement. When the package was listed, that body's own site said so.",
}

# What a page says about the claim of one of the standard's own examples, after the
# standard's meaning of its kind of claim.
EXAMPLE_WORDING = "This is an example from the standard, and the collection checked no statement for it."
EXAMPLE_LABEL = "Example from the standard"

# Before the steward's address: as a link for an organization or an official body the
# collection checked, and as text otherwise.
EVIDENCE_LABEL = "The steward's own site, for you to check:"
ADDRESS_LABEL = "An address the package gives for the steward, which the collection has not checked:"

SERVER_SENTENCE = (
    "Installing this value system lets an assistant send your questions to this address. "
    "The collection looked at the server when the package was listed, and does not watch it."
)
NO_SERVER = "This value system connects to nothing: it declares no server."

NO_SKILLS = "This package has no skills."
NO_TEXTS = "This package bundles no texts."
TEXTS_SENTENCE = (
    "A bundled text may carry its own licence or public-domain status, different from the "
    "package's licence. Where it does, the file itself states it."
)

# What a declared model's `prompt` value means, in plain words. An absent value is read as
# `required`, the standard's default.
PROMPT_DEFAULT = "required"
PROMPT_MEANINGS = {
    "required": "It is meant to run with this prompt.",
    "optional": "It is meant to run with this prompt or without it.",
    "omit": "It is meant to run on its own, without this prompt.",
}
PROMPT_NOT_GIVEN = "not given, so required, the standard's default"
MODEL_SENTENCES = (
    "Using one of these models needs an account with its provider.",
    "A model run without the prompt behaves as its weights dictate.",
)
NO_MODELS = "This value system declares no fine-tuned model."

CLAUDE_CODE_GETS = (
    "Claude Code gets this package's tools and skills, and not its prompt, because Claude Code "
    "does not read VALUES.md."
)
# For a package with no declared server and no skill, by what was seen when one was
# installed in Claude Code.
NOTHING_CLAUDE_CODE_READS = "This package has no tools and no skills, so it has nothing Claude Code reads."
CLAUDE_CODE_SINGLE_FILE = {
    "nothing-to-use": f"{NOTHING_CLAUDE_CODE_READS} Installing it gives Claude Code nothing to use yet.",
    "refused": f"{NOTHING_CLAUDE_CODE_READS} Claude Code refuses to install such a package, so it cannot be installed there yet.",
    "not-tried": f"{NOTHING_CLAUDE_CODE_READS} What Claude Code does when asked to install it has not been tried.",
}

MARK_SERVER = "connects to a tool"
MARK_MODEL = "declares a fine-tuned model"
MARK_EXAMPLE = "example from the standard"

# The list page's search and filters compare keys made here. Each is folded: the letters A to
# Z go to lower case and nothing else changes, as the checker compares section names. The
# list page's script folds what a visitor types the same way and compares, and does nothing
# else.
FOLD = str.maketrans(string.ascii_uppercase, string.ascii_lowercase)
# Between the parts of the search text. A search box drops a newline from what is typed, so a
# search never runs from one part into the next.
SEARCH_SEPARATOR = "\n"


def fold(text: str) -> str:
    return text.translate(FOLD)


@dataclass(frozen=True)
class Link:
    href: str
    text: str


@dataclass(frozen=True)
class Server:
    name: str
    url: str


@dataclass(frozen=True)
class Model:
    provider: str
    base: str
    adapter: str
    context_window: str | None
    description: str | None
    prompt: str
    meaning: str


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    link: Link


@dataclass(frozen=True)
class Package:
    name: str
    description: str
    example: bool
    steward_name: str
    claim: str
    claim_wording: str
    steward_link: Link | None
    steward_address: str | None
    details: tuple[tuple[str, str], ...]
    body: str
    core: str
    core_section: str
    servers: tuple[Server, ...]
    skills: tuple[Skill, ...]
    texts: tuple[Link, ...]
    models: tuple[Model, ...]
    folder: Link
    file: Link
    history: Link
    readme: Link | None
    claude_code_note: str | None
    claude_code_commands: tuple[str, ...]
    try_it: Link | None
    tradition: tuple[str, ...]
    languages: tuple[str, ...]
    # The search text, folded: the name, the description, the steward, the tradition and the
    # tags, one to a line.
    search_text: str

    @property
    def tradition_key(self) -> str:
        """The first item of the tradition, folded, which names the package's group; empty
        for a package with no tradition, which is in no group."""
        return fold(self.tradition[0]) if self.tradition else ""

    @property
    def language_keys(self) -> tuple[str, ...]:
        """Each language tag, folded, once. A tag holds no space, by the standard's pattern."""
        return tuple(dict.fromkeys(fold(language) for language in self.languages))

    @property
    def page(self) -> str:
        """The page's address from the site's root."""
        return f"{PACKAGES_DIR}/{self.name}/index.html"

    @property
    def core_is_body(self) -> bool:
        """With no core section, the whole body is the core. A core section never includes
        its own heading line, so a core taken from a section is never the whole body."""
        return self.core == self.body

    @property
    def marks(self) -> tuple[str, ...]:
        return tuple(
            mark for mark, present in (
                (MARK_SERVER, bool(self.servers)),
                (MARK_MODEL, bool(self.models)),
                (MARK_EXAMPLE, self.example),
            ) if present
        )


def repository_link(settings: Settings, kind: str, path: str) -> str:
    """A link into the repository: `tree` for a folder, `blob` for a file and `commits` for
    a history. Each segment of the path is URL-encoded, keeping `/`."""
    return f"{settings.repository_url}/{kind}/{settings.branch}/{quote(path, safe='/')}"


def footer_links(settings: Settings) -> dict[str, str]:
    return {
        "policy": repository_link(settings, "blob", "POLICY.md"),
        "standard": repository_link(settings, "blob", "spec/specification.md"),
        "contributing": repository_link(settings, "blob", "CONTRIBUTING.md"),
    }


def read(folder: Path, report: rules.Report, settings: Settings) -> Package:
    """The page of one package that the collection rules accepted."""
    frontmatter = report.frontmatter
    name = frontmatter["name"]
    where = f"{PACKAGES_DIR}/{name}"
    example = name in settings.examples
    steward = frontmatter["steward"]
    claim = steward["claim"]
    checked = claim in ("organization", "official") and not example
    servers = tuple(_server(server_name, server) for server_name, server in declared_servers(folder))
    package_skills = _skills(folder, where, settings)
    present = set(os.listdir(folder))
    readme = (
        Link(repository_link(settings, "blob", f"{where}/{README_FILE}"), README_FILE)
        if README_FILE in present and (folder / README_FILE).is_file()
        else None
    )
    single_file = not servers and not package_skills
    return Package(
        name=name,
        description=frontmatter["description"],
        example=example,
        steward_name=steward["name"],
        claim=claim,
        claim_wording=f"{STANDARD_CLAIMS[claim]} {EXAMPLE_WORDING}" if example else CLAIM_WORDING[claim],
        steward_link=Link(steward["url"], steward["url"]) if checked else None,
        steward_address=steward["url"] if "url" in steward and not checked else None,
        details=_details(frontmatter),
        body=report.body,
        core=report.core,
        core_section=frontmatter.get("persistence", {}).get("reinject", {}).get("section", reading.DEFAULT_SECTION),
        servers=servers,
        skills=package_skills,
        texts=_texts(folder, where, settings),
        models=tuple(_model(model) for model in frontmatter.get("models", [])),
        folder=Link(repository_link(settings, "tree", where), "the package's folder"),
        file=Link(repository_link(settings, "blob", f"{where}/{rules.FILE_NAME}"), rules.FILE_NAME),
        history=Link(repository_link(settings, "commits", where), "its history"),
        readme=readme,
        claude_code_note=CLAUDE_CODE_SINGLE_FILE[settings.claude_code_single_file] if single_file else None,
        claude_code_commands=(
            ()
            if single_file and settings.claude_code_single_file == "refused"
            else (f"/plugin marketplace add {settings.repository}", f"/plugin install {name}@{settings.marketplace_name}")
        ),
        try_it=(
            Link(settings.chatbot_link.replace("{name}", name), settings.chatbot_link.replace("{name}", name))
            if settings.chatbot_link
            else None
        ),
        tradition=tuple(frontmatter.get("tradition", ())),
        languages=tuple(frontmatter.get("languages", ())),
        search_text=fold(SEARCH_SEPARATOR.join([
            name, frontmatter["description"], steward["name"],
            *frontmatter.get("tradition", ()), *frontmatter.get("tags", ()),
        ])),
    )


@dataclass(frozen=True)
class Option:
    key: str
    label: str


@dataclass(frozen=True)
class Filters:
    traditions: tuple[Option, ...]
    languages: tuple[Option, ...]
    claims: tuple[Option, ...]


def filters(packages: list[Package]) -> Filters:
    """The choices of the list page's three filters, each a key with the label shown for it.
    A tradition or a language is labelled as the first package that has it, in order of name,
    spells it, and the choices are in order of key. The kinds of claim are those some package
    makes, in the standard's order."""
    traditions: dict[str, str] = {}
    languages: dict[str, str] = {}
    for package in sorted(packages, key=lambda package: package.name):
        if package.tradition:
            traditions.setdefault(package.tradition_key, package.tradition[0])
        for language in package.languages:
            languages.setdefault(fold(language), language)
    made = {package.claim for package in packages}
    return Filters(
        traditions=tuple(Option(key, traditions[key]) for key in sorted(traditions)),
        languages=tuple(Option(key, languages[key]) for key in sorted(languages)),
        claims=tuple(Option(claim, claim) for claim in STANDARD_CLAIMS if claim in made),
    )


def _details(frontmatter: dict) -> tuple[tuple[str, str], ...]:
    """The version, the licence, the authors, the tradition, the languages and the tags, each
    one the package gives."""
    shown = []
    for key, label in (
        ("version", "Version"), ("license", "Licence"), ("authors", "Authors"),
        ("tradition", "Tradition"), ("languages", "Languages"), ("tags", "Tags"),
    ):
        if key in frontmatter:
            value = frontmatter[key]
            shown.append((label, ", ".join(value) if isinstance(value, list) else value))
    return tuple(shown)


def _server(name: str, server: dict) -> Server:
    if "url" not in server:
        raise ValueError(f"server {name!r} is not remote, and the collection rules accept no other")
    return Server(name, server["url"])


def _model(model: dict) -> Model:
    prompt = model.get("prompt", PROMPT_DEFAULT)
    window = model.get("context-window")
    return Model(
        provider=model["provider"],
        base=model["base"],
        adapter=model["adapter"],
        context_window=f"{window:,} tokens" if window is not None else None,
        description=model.get("description"),
        prompt=model["prompt"] if "prompt" in model else PROMPT_NOT_GIVEN,
        meaning=PROMPT_MEANINGS[prompt],
    )


def _skills(folder: Path, where: str, settings: Settings) -> tuple[Skill, ...]:
    """Each folder under `skills/`, in order of folder name, by the name and description its
    skill file gives. A `skills` that is a file holds no skill, as the checker reads it."""
    directory = folder / skills.SKILLS_DIR
    if not directory.is_dir():
        return ()
    found = []
    for skill_dir in sorted(entry for entry in os.listdir(directory) if (directory / entry).is_dir()):
        present = os.listdir(directory / skill_dir)
        file_name = next((name for name in SKILL_FILES if name in present), None)
        if file_name is None:
            raise ValueError(f"skill folder {skill_dir!r} has no skill file, which a valid package always has")
        frontmatter = skills._frontmatter(directory / skill_dir / file_name)
        link = repository_link(settings, "blob", f"{where}/{skills.SKILLS_DIR}/{skill_dir}/{file_name}")
        found.append(Skill(frontmatter["name"], frontmatter["description"], Link(link, f"{skills.SKILLS_DIR}/{skill_dir}/{file_name}")))
    return tuple(found)


def _texts(folder: Path, where: str, settings: Settings) -> tuple[Link, ...]:
    """Every file under `references/`, at any depth, in order of its path in the package."""
    directory = folder / REFERENCES_DIR
    if not directory.is_dir():
        return ()
    paths = []
    for parent, subdirectories, files in os.walk(directory):
        for name in files:
            paths.append((Path(parent) / name).relative_to(folder).as_posix())
    return tuple(Link(repository_link(settings, "blob", f"{where}/{path}"), path) for path in sorted(paths))
