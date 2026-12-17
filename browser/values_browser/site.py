"""Builds the browser: a static site with a list page and one page for each package.

The site is all of the collection or none of it. The collection rules run first, and when any
package is refused, or the collection could not be judged, nothing is written. The pages are
rendered into a new directory beside the output and moved into place only once every page is
written, so a failed build leaves nothing behind.

Every template is rendered with autoescaping on, so text from a package is always text.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import jinja2
from values_checker import fixtures as checker_fixtures

from values_browser import collection as collection_module
from values_browser import page
from values_browser.settings import Settings

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
ASSETS_DIR = Path(__file__).resolve().parent / "assets"
ASSETS = ("site.css", "list.js")
LIST_PAGE = "index.html"


class Unbuildable(Exception):
    """The build cannot start: the output already exists, or has nowhere to go, or the
    collection holds no package."""


def environment() -> jinja2.Environment:
    return jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATES_DIR),
        autoescape=True,
        undefined=jinja2.StrictUndefined,
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def build(collection: Path, out: Path, settings: Settings) -> collection_module.Verdict:
    """Builds the site for a collection into `out`, which must not exist yet. Returns the
    collection's verdict. The site is written only when the verdict accepts every package."""
    checker_fixtures.block_network()
    if os.path.lexists(out):
        raise Unbuildable(f"{out} already exists, and the site is only ever built into a new directory")
    if not out.parent.is_dir():
        raise Unbuildable(f"{out.parent}, which would hold {out.name}, is not a directory")
    verdict = collection_module.judge(collection, settings)
    if not verdict.accepted:
        return verdict
    if not verdict.packages:
        raise Unbuildable(f"{collection} holds no package folders")
    packages = [page.read(collection / folder, judgement.report, settings) for folder, judgement in verdict.packages.items()]

    staging = Path(tempfile.mkdtemp(prefix=f".{out.name}.", dir=out.parent))
    try:
        os.chmod(staging, 0o755)  # mkdtemp makes it private to its owner, and a site is for reading
        _write(staging, packages, page.footer_links(settings))
        os.rename(staging, out)
    except BaseException:
        shutil.rmtree(staging)
        raise
    return verdict


def _write(site: Path, packages: list[page.Package], footer: dict[str, str]) -> None:
    templates = environment()
    (site / "assets").mkdir()
    for asset in ASSETS:
        shutil.copyfile(ASSETS_DIR / asset, site / "assets" / asset)
    _render(templates, "list.html.jinja", site / LIST_PAGE, root="", footer=footer, packages=packages, filters=page.filters(packages))
    for package in packages:
        target = site / package.page
        target.parent.mkdir(parents=True)
        _render(templates, "package.html.jinja", target, root="../" * package.page.count("/"), footer=footer, package=package, words=page)


def _render(templates: jinja2.Environment, template: str, target: Path, **context) -> None:
    target.write_bytes(templates.get_template(template).render(**context).encode("utf-8"))
