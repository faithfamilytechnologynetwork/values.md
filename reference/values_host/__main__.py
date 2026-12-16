"""The host's command line."""

from __future__ import annotations

import typer

from values_host import collection
from values_host.settings import Settings

app = typer.Typer(add_completion=False, no_args_is_help=True)


@app.callback()
def main() -> None:
    """The reference host for the values.md standard."""


@app.command()
def offers() -> None:
    """List what the collection offers: each folder, whether it can be activated, and the
    declared models that can be added as panes of their own."""
    settings = Settings.from_environment()
    for item in collection.read(settings):
        if item.package is not None:
            typer.echo(f"{item.folder}: can be activated")
            for declared in item.package.declared_models:
                typer.echo(f"  declared model, without the prompt: {declared.address}")
        elif item.outcome == collection.INVALID:
            typer.echo(f"{item.folder}: refused, breaks {', '.join(item.rules)}")
        else:
            typer.echo(f"{item.folder}: targets a later version of the standard, which this host cannot judge")


if __name__ == "__main__":
    app()
