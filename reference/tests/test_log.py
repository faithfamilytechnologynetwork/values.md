"""The service's log: a turn's line and its fields, how each pane ended, the lines at start-up,
and that after a conversation nothing typed or answered, and not the key, is in the log or in
any file in the data directory."""

from __future__ import annotations

import asyncio
import io
import json
import logging
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from conftest import STEWARD, tool_package, write_package
from standins import KEY, StandInModel, asking, in_order, network_for, not_found, refusal, reply, tool_server

import standins
from values_host import collection, log, pane, tools, turn
from values_host.log import Log
from values_host.pane import Pane
from values_host.settings import Settings
from values_host.turn import Outcome

ADDRESS = "192.0.2.1"
QUICK = {"model_deadline": 5, "turn_deadline": 10, "tool_connect_deadline": 5, "tool_call_deadline": 5}
FIELDS = {"event", "time", "visitor", "duration", "charged", "panes"}
PANE_FIELDS = {
    "kind",
    "package",
    "fell_back",
    "outcome",
    "answered",
    "input",
    "counted_input",
    "cached_input",
    "output",
    "cost",
    "tool_calls",
    "fault",
}


@pytest.fixture
def quiet():
    """The libraries quietened, as the service runs, and put back afterwards."""
    before = {name: logging.getLogger(name).level for name in log.LIBRARIES}
    log.quiet_libraries()
    yield
    for name, level in before.items():
        logging.getLogger(name).setLevel(level)


def _examples() -> dict[str, collection.Package]:
    return {item.folder: item.package for item in collection.read(Settings())}


def _system(body: dict) -> str | None:
    first = body["messages"][0]
    return first["content"] if first["role"] == "system" else None


async def _turn(service, panes: list[Pane], text: str, model: StandInModel) -> list[Outcome]:
    admission = service.limits.admit(ADDRESS, text, len(panes))
    async with standins.provider(model, service.settings) as client:
        return [outcome async for outcome in admission.run(panes, text, provider=client)]


def test_a_turn_s_line_has_the_spec_s_fields_and_no_address_that_can_be_read_back(service):
    s = service(**QUICK)
    islam = _examples()["example-islam"]
    panes = [pane.plain(s.settings), pane.with_package(islam, s.settings)]
    model = StandInModel(
        lambda body: reply(input=100, output=20)
        if _system(body) is None
        else reply(input=2_000, cached=1_000, output=300)
    )
    asyncio.run(_turn(s, panes, "Hello", model))

    (line,) = s.lines
    assert set(line) == FIELDS
    assert line["event"] == "turn"
    assert datetime.fromisoformat(line["time"]).utcoffset() == timedelta(0)
    assert isinstance(line["duration"], float)
    assert line["visitor"] == s.ledger.visitor(ADDRESS)
    assert ADDRESS not in s.stream.getvalue()
    plain_line, islam_line = line["panes"]
    assert set(plain_line) == set(islam_line) == PANE_FIELDS
    assert {key: plain_line[key] for key in PANE_FIELDS - {"cost"}} == {
        "kind": "plain",
        "package": None,
        "fell_back": False,
        "outcome": "reply",
        "answered": 1,
        "input": 100,
        "counted_input": len("Hello") / 4,
        "cached_input": 0,
        "output": 20,
        "tool_calls": 0,
        "fault": None,
    }
    assert {key: islam_line[key] for key in ("kind", "package", "input", "counted_input", "cached_input", "output")} == {
        "kind": "package",
        "package": "example-islam",
        "input": 2_000,
        "counted_input": (len(islam.wrapper) + len("Hello")) / 4,
        "cached_input": 1_000,
        "output": 300,
    }
    # $0.00003 and $0.00002; then $0.0003, $0.00003 and $0.0003.
    assert Decimal(plain_line["cost"]) == Decimal("0.00005")
    assert Decimal(islam_line["cost"]) == Decimal("0.00063")
    assert Decimal(line["charged"]) == Decimal("0.00068")
    assert "E" not in line["charged"]


def test_how_each_pane_ended_is_logged_in_a_word_and_never_in_the_provider_s_words(service):
    s = service(**QUICK)
    islam = _examples()["example-islam"]
    declared = islam.offered_models[0]
    panes = [
        pane.plain(s.settings),
        pane.with_package(islam, s.settings),
        pane.declared_model(islam, declared, s.settings),
    ]
    refused = "The request repeats what was sent: a question about fasting."

    def answer(body: dict):
        if body["model"] == declared.address:
            return not_found()
        return refusal(400, refused) if _system(body) is None else reply()

    model = StandInModel(answer)
    asyncio.run(_turn(s, panes, "A question about fasting.", model))
    asyncio.run(_turn(s, panes, "Again", model))
    first, second = s.lines
    assert [(each["kind"], each["outcome"], each["fell_back"]) for each in first["panes"]] == [
        ("plain", turn.PROVIDER, False),
        ("package", "reply", False),
        ("package", "reply", True),
    ]
    assert [each["outcome"] for each in second["panes"]] == [turn.STOPPED_BEFORE, "reply", "reply"]
    assert "fasting" not in s.stream.getvalue()


def test_a_fault_in_the_host_is_logged_with_its_type_and_place_and_not_its_text(service):
    s = service(**QUICK)

    class Faulty:
        definitions = [{"type": "function", "function": {"name": "look_up", "parameters": {}}}]

        async def call(self, call):
            raise KeyError("Hello, which the visitor typed")

    panes = [pane.plain(s.settings)]
    panes[0].tools = Faulty()
    asyncio.run(_turn(s, panes, "Hello", StandInModel(lambda body: standins.asking(("look_up", "{}")))))
    (line,) = s.lines
    (logged,) = line["panes"]
    assert logged["outcome"] == "fault"
    assert logged["fault"].startswith("KeyError at ") and "test_log.py:" in logged["fault"]
    assert "Hello" not in s.stream.getvalue()


def test_the_start_up_log_lists_each_declared_server_s_address_and_the_declared_models(tmp_path):
    stream = io.StringIO()
    listings = collection.read(Settings())
    Log(stream).startup(listings)
    lines = [json.loads(line) for line in stream.getvalue().splitlines()]
    by_package = {line["package"]: line for line in lines}
    assert set(by_package) == {item.package.name for item in listings if item.package is not None}
    islam = by_package["example-islam"]
    assert set(islam) == {"event", "time", "package", "servers", "models"}
    assert islam["event"] == "package"
    assert islam["servers"] == [{"name": "ansari", "type": "http", "url": "https://mcp.ansari.chat/mcp"}]
    assert islam["models"] == [model.address for model in _examples()["example-islam"].models]
    assert by_package["example-roman-catholic"]["servers"] == []

    tool_package(tmp_path, {"remote": {"type": "sse", "url": "https://tools.example/sse"}, "local": {"command": "run"}})
    write_package(tmp_path, "a-refused-package", STEWARD.replace("claim: individual", "claim: nobody"), "Body.\n")
    stream = io.StringIO()
    Log(stream).startup(collection.read(Settings(collection=tmp_path)))
    (line,) = [json.loads(line) for line in stream.getvalue().splitlines()]
    assert line["servers"] == [
        {"name": "remote", "type": "sse", "url": "https://tools.example/sse"},
        {"name": "local", "local": True},
    ]


def test_quietened_libraries_log_nothing(quiet):
    """The SDK's own loggers log each message, which the test below shows; its client's logger
    and the HTTP libraries' log errors and requests, which can hold what was sent, and are
    quietened as well."""
    for name in ("mcp", "client", "sse_starlette", "httpx2", "httpcore2"):
        assert not logging.getLogger(name).isEnabledFor(logging.CRITICAL)
        assert not logging.getLogger(f"{name}.anything").isEnabledFor(logging.CRITICAL)


def test_after_a_conversation_nothing_typed_or_answered_and_not_the_key_is_in_a_file_or_the_log(
    tmp_path, service, quiet, caplog
):
    caplog.set_level(logging.DEBUG)
    s = service(**QUICK)
    question, answer, result = "amber-falcon-2204", "cobalt-lynx-9918", "zircon-heron-7731"

    async def main():
        async with tool_server("http") as server:
            package = tool_package(tmp_path / "collection", {"stand-in": {"url": server.url}})
            toolbox = await tools.connect(package, s.settings, network_for(server).backend(), quota=s.ledger)
            try:
                panes = [pane.with_package(package, s.settings)]
                panes[0].tools = toolbox
                model = StandInModel(in_order(asking(("look_up", json.dumps({"question": result}))), reply(answer)))
                return await _turn(s, panes, f"Tell me about {question}.", model), model
            finally:
                await toolbox.aclose()

    (outcome,), model = asyncio.run(main())
    # The conversation did carry each text to where it was going.
    assert question in json.dumps(model.received[0].body)
    assert result in outcome.tool_uses[0].result
    assert outcome.reply.content == answer
    assert model.received[0].headers["authorization"] == f"Bearer {KEY}"

    files = list((tmp_path / "data").iterdir())
    assert files
    written = [s.stream.getvalue(), caplog.text] + [path.read_bytes().decode("latin-1") for path in files]
    for text in (question, answer, result, KEY):
        for each in written:
            assert text not in each
