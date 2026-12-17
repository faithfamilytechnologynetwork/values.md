"""Command line for the Claude Code adapter."""

from __future__ import annotations

import json
import sys
from typing import Annotated

import typer

from claude_code_adapter import hooks

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    pretty_exceptions_enable=False,
    help="Places a values.md package's wrapper and reminder in a Claude Code conversation through hooks.",
)

PackagePath = Annotated[str, typer.Argument(help="A package folder, or a VALUES.md file.", show_default=False)]


def emit(result: dict | None) -> None:
    if result is not None:
        sys.stdout.write(json.dumps(result) + "\n")


@app.command()
def hook(package: PackagePath) -> None:
    """Run by Claude Code on SessionStart and UserPromptSubmit, with the hook input on standard
    input. Emits the package's wrapper or reminder when one is due, and nothing otherwise."""
    emit(hooks.hook(package, sys.stdin.buffer.read()))


@app.command()
def test() -> None:
    """Run the adapter's own tests, with the network blocked. Exits 1 if any fails."""
    from claude_code_adapter import checks  # only here, so that a hook run does not load the tests

    problems = checks.run()
    for problem in problems:
        typer.echo(problem)
    if problems:
        typer.echo(f"{len(problems)} problem(s)")
        raise typer.Exit(1)
    typer.echo(f"all {len(checks.CHECKS)} checks passed")
