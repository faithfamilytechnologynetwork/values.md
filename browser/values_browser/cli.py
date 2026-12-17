"""Command line for the collection: its rules, the browser and the marketplace file."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated

import typer
from values_checker import fixtures as checker_fixtures

from values_browser import changes as changes_module
from values_browser import collection as collection_module
from values_browser import marketplace as marketplace_module
from values_browser import settings as settings_module
from values_browser import site as site_module

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Applies the collection rules to a collection of values.md packages, and builds its browser and its marketplace file.",
)


def _show(label: str, judgement: collection_module.Judgement, err: bool = False) -> None:
    if judgement.accepted:
        typer.echo(f"accepted: {label}", err=err)
        return
    typer.echo(f"refused: {label} breaks {', '.join(judgement.rules)}", err=err)
    for failure in judgement.failures:
        typer.echo(f"  {failure.code}: {failure.message}", err=err)
        if failure.code == "C1:invalid":
            for detail in judgement.report.failures:
                typer.echo(f"    {detail.code}: {detail.message}", err=err)


@app.command()
def check(
    collection: Annotated[Path, typer.Argument(help="A collection of package folders, such as values/.")],
) -> None:
    """Apply the standard's checks and the collection rules, C1 to C6, to every package in a
    collection. Exits 0 when every package is accepted, 1 when any is refused, and 2 when the
    collection could not be judged or the path is not a collection."""
    if not collection.is_dir():
        raise typer.BadParameter(f"{collection} is not a directory")
    checker_fixtures.block_network()
    verdict = collection_module.judge(collection, settings_module.load())
    if verdict.not_judged is not None:
        typer.echo(f"could not judge: {verdict.not_judged.code}: {verdict.not_judged.message}", err=True)
        raise typer.Exit(2)
    if not verdict.packages:
        raise typer.BadParameter(f"{collection} holds no package folders")
    for folder, judgement in verdict.packages.items():
        _show(str(collection / folder), judgement)
    raise typer.Exit(0 if verdict.accepted else 1)


@app.command()
def build(
    collection: Annotated[Path, typer.Argument(help="A collection of package folders, such as values/.")],
    out: Annotated[Path, typer.Option("--out", help="A directory to build the site into. It must not exist yet.")],
) -> None:
    """Build the browser for a collection: a list page and one page for each package. The
    collection rules run first, and nothing is written unless every package is accepted.
    Exits 0 when the site is built, 1 when any package is refused, and 2 when the collection
    could not be judged or a path is not usable."""
    if not collection.is_dir():
        raise typer.BadParameter(f"{collection} is not a directory")
    try:
        verdict = site_module.build(collection, out, settings_module.load())
    except site_module.Unbuildable as reason:
        typer.echo(f"cannot build: {reason}", err=True)
        raise typer.Exit(2) from None
    if verdict.not_judged is not None:
        typer.echo(f"could not judge: {verdict.not_judged.code}: {verdict.not_judged.message}", err=True)
        typer.echo("nothing was built", err=True)
        raise typer.Exit(2)
    if not verdict.accepted:
        for folder, judgement in verdict.packages.items():
            _show(str(collection / folder), judgement)
        typer.echo("nothing was built")
        raise typer.Exit(1)
    typer.echo(f"built the list page and {len(verdict.packages)} package page(s) into {out}")


@app.command()
def marketplace(
    collection: Annotated[Path, typer.Argument(help="A collection of package folders, such as values/.")],
    write: Annotated[
        Path | None,
        typer.Option("--write", help="A file to write the document to, such as .claude-plugin/marketplace.json, in place of printing it."),
    ] = None,
) -> None:
    """Make the Claude Code marketplace document for a collection, and print it or write it.
    Its entries are the standard's checker's own, with paths from the collection's parent, so
    the file belongs in .claude-plugin/ there. The collection rules run first, and nothing is
    printed or written unless every package is accepted. Exits 0 when the document is made, 1
    when any package is refused, and 2 when the collection could not be judged or a path is
    not usable."""
    if not collection.is_dir():
        raise typer.BadParameter(f"{collection} is not a directory")
    try:
        if write is not None:
            marketplace_module.check_target(write)
        verdict, made = marketplace_module.document(collection, settings_module.load())
    except marketplace_module.Unwritable as reason:
        typer.echo(f"cannot make the marketplace document: {reason}", err=True)
        raise typer.Exit(2) from None
    if verdict.not_judged is not None:
        typer.echo(f"could not judge: {verdict.not_judged.code}: {verdict.not_judged.message}", err=True)
        typer.echo("no marketplace document was made", err=True)
        raise typer.Exit(2)
    if made is None:
        for folder, judgement in verdict.packages.items():
            _show(str(collection / folder), judgement, err=True)
        typer.echo("no marketplace document was made", err=True)
        raise typer.Exit(1)
    if write is None:
        typer.echo(marketplace_module.text(made), nl=False)
        return
    marketplace_module.write(made, write)
    typer.echo(f"wrote the marketplace document for {len(made['plugins'])} package(s) to {write}")


@app.command()
def changes() -> None:
    """Apply the one-folder rule to the changed paths on standard input, separated by NUL as
    `git diff -z --name-only --no-renames` writes them. Exits 0 when the rule holds and 1 when
    it does not."""
    paths = changes_module.parse(sys.stdin.buffer.read())
    typer.echo(f"{len(paths)} changed path(s):")
    for path in paths:
        typer.echo(f"  {changes_module.shown(path)}")
    found = changes_module.problems(paths)
    if found:
        for problem in found:
            typer.echo(f"one-folder rule broken: {problem}")
        raise typer.Exit(1)
    typer.echo("one-folder rule holds")


@app.command()
def tests() -> None:
    """Run the browser's own tests, with the network blocked."""
    from values_browser import tests as tests_module

    checker_fixtures.block_network()
    problems = tests_module.run()
    for problem in problems:
        typer.echo(problem)
    if problems:
        typer.echo(f"{len(problems)} problem(s)")
        raise typer.Exit(1)
    typer.echo(f"tests pass: all {len(tests_module.TESTS)} tests")
