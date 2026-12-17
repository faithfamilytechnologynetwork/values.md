"""The host's command line."""

from __future__ import annotations

import sys
from typing import NoReturn

import typer
import uvicorn

from values_host import collection, web
from values_host.ledger import Ledger, LedgerError
from values_host.log import Log, quiet_libraries
from values_host.provider import MissingKey, Provider, key_from_environment
from values_host.settings import SettingError, Settings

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
            for declared in item.package.offered_models:
                typer.echo(f"  declared model, without the prompt: {declared.address}")
        elif item.outcome == collection.INVALID:
            typer.echo(f"{item.folder}: refused, breaks {', '.join(item.rules)}")
        else:
            typer.echo(f"{item.folder}: targets a later version of the standard, which this host cannot judge")


@app.command()
def serve() -> None:
    """Run the service: the page and its requests, at HOST and PORT. It needs the provider's key
    in TINKER_API_KEY, and a data directory for the day's totals."""
    try:
        settings = Settings.from_environment()
        key = key_from_environment()
        ledger = Ledger(settings)
    except (SettingError, MissingKey, LedgerError) as error:
        _cannot_start(error)
    # Before anything is logged or served, the libraries that carry what a model or a tool sends
    # are stopped from logging it.
    quiet_libraries()
    with ledger:
        try:
            application = web.application(
                settings, ledger=ledger, log=Log(sys.stdout), provider=Provider(key, settings.model_deadline)
            )
        except SettingError as error:
            _cannot_start(error)
        # No access log, which would hold visitors' addresses, and the address is the
        # connection's own unless CLIENT_ADDRESS_HEADER names a header to read it from.
        uvicorn.run(
            application,
            host=settings.host,
            port=settings.port,
            access_log=False,
            proxy_headers=False,
            server_header=False,
        )


def _cannot_start(error: Exception) -> NoReturn:
    typer.echo(f"The service cannot start: {error}", err=True)
    raise typer.Exit(1) from None


if __name__ == "__main__":
    app()
