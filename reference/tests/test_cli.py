"""The command line: `offers` lists what the collection in COLLECTION offers."""

from __future__ import annotations

from conftest import STEWARD, write_package
from typer.testing import CliRunner

from values_host.__main__ import app

DECLARED = """\
models:
  - provider: tinker
    base: thinkingmachines/Inkling-2-Small
    adapter: tinker://run/sampler_weights/final
    prompt: omit
"""


def test_offers_lists_each_folder_as_the_checker_judges_it(tmp_path):
    write_package(tmp_path, "a-valid-package", STEWARD + DECLARED, "Be kind.\n")
    write_package(tmp_path, "b-later-version", STEWARD + 'spec-version: "0.2"\n', "Be kind.\n")
    (tmp_path / "c-broken").mkdir()
    (tmp_path / "c-broken" / "VALUES.md").write_text("Be kind, with no frontmatter.\n", encoding="utf-8")
    result = CliRunner().invoke(app, ["offers"], env={"COLLECTION": str(tmp_path)})
    assert result.exit_code == 0, result.output
    assert result.output.splitlines() == [
        "a-valid-package: can be activated",
        "  declared model, without the prompt: thinkingmachines/Inkling-2-Small;tinker://run/sampler_weights/final",
        "b-later-version: targets a later version of the standard, which this host cannot judge",
        "c-broken: refused, breaks V1",
    ]


def test_offers_stops_on_a_setting_that_cannot_be_used(tmp_path):
    result = CliRunner().invoke(app, ["offers"], env={"COLLECTION": str(tmp_path / "missing")})
    assert result.exit_code != 0
    assert "COLLECTION is not a directory" in str(result.exception)
