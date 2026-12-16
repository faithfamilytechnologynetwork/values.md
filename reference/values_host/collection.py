"""What the collection offers. Every folder is checked against the standard by its own checker
each time the list is asked for, and nothing is kept between one reading and the next."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from values_checker import render, rules

from values_host.settings import Settings

# The host talks to one provider, and a declared model matches only on it.
PROVIDER = "tinker"

# The standard's defaults: the reinjection interval, and what an entry's `prompt` means when
# it is absent.
DEFAULT_INTERVAL = 5_000
DEFAULT_PROMPT = "required"

# The entries a host may run without the prompt (mode C). This host offers no other mode for a
# declared model.
WITHOUT_PROMPT = ("omit", "optional")

VALID = rules.VALID
INVALID = rules.INVALID
UNSUPPORTED_VERSION = rules.UNSUPPORTED_VERSION


@dataclass(frozen=True)
class DeclaredModel:
    """A `models` entry that matches the host's model and may run without the prompt."""

    base: str
    adapter: str
    prompt: str
    context_window: int | None
    description: str | None

    @property
    def address(self) -> str:
        """How the provider is asked for these weights: the base, a semicolon, the adapter."""
        return f"{self.base};{self.adapter}"


@dataclass(frozen=True)
class Package:
    """A valid package, as read from its folder."""

    folder: Path
    name: str
    description: str
    steward_name: str
    steward_claim: str
    steward_url: str | None
    version: str | None
    body: str
    core: str
    interval: int
    declared_models: tuple[DeclaredModel, ...]

    @property
    def wrapper(self) -> str:
        return render.wrapper(self.name, self.steward_name, self.body)

    @property
    def reminder(self) -> str:
        return render.reminder(self.name, self.core)


@dataclass(frozen=True)
class Listing:
    """One folder of the collection: valid with its package, refused with the rules it breaks,
    or targeting a later version of the standard, which this host cannot judge."""

    folder: str
    outcome: str
    rules: tuple[str, ...] = ()
    package: Package | None = None


def read(settings: Settings) -> list[Listing]:
    """Every folder in the collection, in order of folder name."""
    reports = rules.check_collection(settings.collection)
    return [listing(settings.collection / folder, report, settings) for folder, report in reports.items()]


def listing(folder: Path, report: rules.Report, settings: Settings) -> Listing:
    if report.outcome == VALID:
        return Listing(folder.name, VALID, package=_package(folder, report, settings))
    if report.outcome == INVALID:
        return Listing(folder.name, INVALID, rules=tuple(report.rules))
    if report.outcome == UNSUPPORTED_VERSION:
        return Listing(folder.name, UNSUPPORTED_VERSION)
    raise ValueError(f"the checker gave {folder.name} an outcome this host does not know: {report.outcome!r}")


def _package(folder: Path, report: rules.Report, settings: Settings) -> Package:
    frontmatter = report.frontmatter
    steward = frontmatter["steward"]
    reinject = frontmatter.get("persistence", {}).get("reinject", {})
    return Package(
        folder=folder,
        name=frontmatter["name"],
        description=frontmatter["description"],
        steward_name=steward["name"],
        steward_claim=steward["claim"],
        steward_url=steward.get("url"),
        version=frontmatter.get("version"),
        body=report.body,
        core=report.core,
        interval=reinject.get("every-tokens", DEFAULT_INTERVAL),
        declared_models=_offered_models(frontmatter.get("models", []), settings),
    )


def _offered_models(entries: list[dict], settings: Settings) -> tuple[DeclaredModel, ...]:
    """The entries offered as panes of their own: those that match the host's provider and
    model exactly and may run without the prompt. None when the operator has switched declared
    models off."""
    if not settings.declared_models:
        return ()
    return tuple(
        DeclaredModel(
            base=entry["base"],
            adapter=entry["adapter"],
            prompt=entry["prompt"],
            context_window=entry.get("context-window"),
            description=entry.get("description"),
        )
        for entry in entries
        if entry["provider"] == PROVIDER
        and entry["base"] == settings.model
        and entry.get("prompt", DEFAULT_PROMPT) in WITHOUT_PROMPT
    )
