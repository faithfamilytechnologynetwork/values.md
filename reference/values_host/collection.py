"""What the collection offers. Every folder is checked against the standard by its own checker
each time the list is asked for, and nothing is kept between one reading and the next."""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from values_checker import render, rules

from values_host.settings import Settings

# The host talks to one provider, and a declared model matches only on it.
PROVIDER = "tinker"

# The standard's defaults: the reinjection interval, and what an entry's `prompt` means when
# it is absent. The schema states both in its descriptions, and a test compares them.
DEFAULT_INTERVAL = 5_000
DEFAULT_PROMPT = "required"

# The kind of remote server a package declares when it gives no `type`.
DEFAULT_SERVER_TYPE = "http"

# The entries a host may run without the prompt (mode C). This host offers no other mode for a
# declared model.
WITHOUT_PROMPT = ("omit", "optional")

VALID = rules.VALID
INVALID = rules.INVALID
UNSUPPORTED_VERSION = rules.UNSUPPORTED_VERSION


@dataclass(frozen=True)
class DeclaredModel:
    """A `models` entry, as the package declares it. `prompt` is None when it is not given."""

    provider: str
    base: str
    adapter: str
    prompt: str | None
    context_window: int | None
    description: str | None
    trained_on: str | None

    @property
    def address(self) -> str:
        """How the provider is asked for these weights: the base, a semicolon, the adapter."""
        return f"{self.base};{self.adapter}"


@dataclass(frozen=True)
class DeclaredServer:
    """A server in the package's `.mcp.json`, as declared. A remote server has `url` and a
    `type`, which is `http` when the package gives none. A local server has `command`."""

    name: str
    url: str | None
    type: str | None
    command: str | None
    args: tuple[str, ...]

    @property
    def remote(self) -> bool:
        return self.url is not None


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
    # Every model the package declares, and those of them this host offers as panes of their own.
    models: tuple[DeclaredModel, ...]
    offered_models: tuple[DeclaredModel, ...]
    # The servers its `.mcp.json` declares, in the order it declares them.
    servers: tuple[DeclaredServer, ...]

    # Each is rendered once, when it is first asked for, so a pane's prompt and reminder stay the
    # same for the life of its conversation and are not read from disk for every request.
    @cached_property
    def wrapper(self) -> str:
        return render.wrapper(self.name, self.steward_name, self.body)

    @cached_property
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
    models = tuple(_model(entry) for entry in frontmatter.get("models", []))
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
        models=models,
        offered_models=tuple(model for model in models if _offered(model, settings)),
        servers=_servers(folder),
    )


def _model(entry: dict) -> DeclaredModel:
    return DeclaredModel(
        provider=entry["provider"],
        base=entry["base"],
        adapter=entry["adapter"],
        prompt=entry.get("prompt"),
        context_window=entry.get("context-window"),
        description=entry.get("description"),
        trained_on=entry.get("trained-on"),
    )


def _servers(folder: Path) -> tuple[DeclaredServer, ...]:
    """The servers in `.mcp.json`. The checker has found the file valid, or absent."""
    path = folder / rules.MCP_FILE
    if not path.is_file():
        return ()
    declared = json.loads(path.read_bytes().decode("utf-8"))["mcpServers"]
    return tuple(_server(name, entry) for name, entry in declared.items())


def _server(name: str, entry: dict) -> DeclaredServer:
    if "url" in entry:
        return DeclaredServer(name, entry["url"], entry.get("type", DEFAULT_SERVER_TYPE), None, ())
    return DeclaredServer(name, None, None, entry["command"], tuple(entry.get("args", [])))


def _offered(model: DeclaredModel, settings: Settings) -> bool:
    """Whether a declared model is offered as a pane of its own: it matches the host's provider
    and model exactly, may run without the prompt, and the operator allows declared models."""
    return (
        settings.declared_models
        and model.provider == PROVIDER
        and model.base == settings.model
        and (model.prompt or DEFAULT_PROMPT) in WITHOUT_PROMPT
    )
