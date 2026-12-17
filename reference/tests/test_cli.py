"""The command line: `offers` lists what the collection in COLLECTION offers, and `serve` runs the
service."""

from __future__ import annotations

import asyncio
import json
import logging

import httpx2
import pytest
import uvicorn
from conftest import STEWARD, write_package
from typer.testing import CliRunner

from values_host import log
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


def test_serve_refuses_to_start_without_the_key_and_says_what_is_missing(tmp_path):
    result = CliRunner().invoke(
        app, ["serve"], env={"TINKER_API_KEY": None, "DATA_DIRECTORY": str(tmp_path), "OPERATOR": "An operator"}
    )
    assert result.exit_code == 1
    assert result.output == (
        "The service cannot start: TINKER_API_KEY is not set. The host needs the provider's key to start.\n"
    )


def test_serve_refuses_to_start_without_its_data_directory(tmp_path):
    result = CliRunner().invoke(
        app,
        ["serve"],
        env={"TINKER_API_KEY": "a-key", "DATA_DIRECTORY": str(tmp_path / "missing"), "OPERATOR": "An operator"},
    )
    assert result.exit_code == 1
    assert result.output == f"The service cannot start: DATA_DIRECTORY is not a directory: {tmp_path / 'missing'}\n"


def test_serve_refuses_to_start_without_an_operator_while_live_chat_is_on(tmp_path):
    result = CliRunner().invoke(
        app, ["serve"], env={"TINKER_API_KEY": "a-key", "DATA_DIRECTORY": str(tmp_path), "OPERATOR": None}
    )
    assert result.exit_code == 1
    assert result.output == "The service cannot start: OPERATOR must be set while LIVE_CHAT is on\n"


@pytest.fixture
def levels():
    """The libraries' log levels, put back after the test."""
    before = {name: logging.getLogger(name).level for name in log.LIBRARIES}
    yield
    for name, level in before.items():
        logging.getLogger(name).setLevel(level)


def test_serve_quietens_the_libraries_and_serves_with_no_access_log(tmp_path, monkeypatch, levels):
    """`serve` hands the service to uvicorn with no access log and no reading of proxy headers.
    The stand-in for uvicorn starts the service, asks it what it offers, and stops it."""
    served = {}

    def run(application, **options):
        served.update(options)
        served["quiet"] = [logging.getLogger(name).level for name in log.LIBRARIES]

        async def main():
            async with application.router.lifespan_context(application):
                transport = httpx2.ASGITransport(app=application, client=("192.0.2.1", 1234))
                async with httpx2.AsyncClient(transport=transport, base_url="https://testserver") as client:
                    served["offers"] = (await client.get("/api/offers")).status_code

        asyncio.run(main())

    monkeypatch.setattr(uvicorn, "run", run)
    result = CliRunner().invoke(
        app,
        ["serve"],
        env={"TINKER_API_KEY": "a-key", "DATA_DIRECTORY": str(tmp_path), "PORT": "8123", "OPERATOR": "An operator"},
    )
    assert result.exit_code == 0, result.output
    assert served == {
        "host": "127.0.0.1",
        "port": 8123,
        "access_log": False,
        "proxy_headers": False,
        "server_header": False,
        "quiet": [logging.CRITICAL + 1] * len(log.LIBRARIES),
        "offers": 200,
    }
    # The start-up lines, one for each package, were written before anything was served.
    events = [json.loads(line)["event"] for line in result.output.splitlines()]
    assert events == ["package"] * 4
    assert "a-key" not in result.output
