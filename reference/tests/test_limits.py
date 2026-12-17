"""The limits on use and the admission of a turn: each refusal and its message, the
conversations and their idle limit, the places for model requests, the spending limits at
admission and between the requests of a turn, the day's calls to a tool server, and many turns
at once against the stand-in model."""

from __future__ import annotations

import asyncio
import contextlib
import json
from decimal import Decimal

import pytest
from conftest import clock, tool_package
from standins import StandInModel, Step, in_order, network_for, reply, tool_server

import standins
from values_host import collection, ledger, pane, tools, turn
from values_host.limits import (
    BUSY,
    FULL,
    IN_PROGRESS,
    OFF,
    Busy,
    Full,
    LiveChatOff,
    ServiceAllowance,
    TooLong,
    TurnInProgress,
    VisitorAllowance,
)
from values_host.ledger import Totals
from values_host.pane import Pane, ToolUse
from values_host.provider import Usage
from values_host.settings import Settings
from values_host.turn import Outcome

ADDRESS = "192.0.2.1"
OTHER = "198.51.100.2"
QUICK = {"model_deadline": 5, "turn_deadline": 10, "tool_connect_deadline": 5, "tool_call_deadline": 5}
TOOLS = [{"type": "function", "function": {"name": "look_up", "description": "Looks it up.", "parameters": {}}}]
VISITOR_AT_LIMIT = (
    "You have used today's allowance on this service. It starts again at midnight UTC, in 2 hours and "
    "12 minutes. Everyone who shares your network address shares one allowance."
)
SERVICE_AT_LIMIT = "The service has used its allowance for today. It starts again at midnight UTC, in 2 hours and 12 minutes."


def _first_panes(settings: Settings) -> list[Pane]:
    """The panes a visitor sees first: the plain pane and the three examples in mode A."""
    examples = {item.folder: item.package for item in collection.read(Settings())}
    return [pane.plain(settings)] + [
        pane.with_package(examples[name], settings)
        for name in ("example-islam", "example-roman-catholic", "example-principled-pluralism")
    ]


def _asking_at_a_cost(input: int, output: int) -> Step:
    """A reply asking for one tool call, which reports this usage."""
    call = {"id": "call-1", "type": "function", "function": {"name": "look_up", "arguments": "{}"}}
    return reply(None, tool_calls=[call], finish="tool_calls", input=input, output=output)


async def _turn(service, address: str, panes: list[Pane], text: str, model: StandInModel) -> list[Outcome]:
    admission = service.limits.admit(address, text, len(panes))
    async with standins.provider(model, service.settings) as client:
        return [outcome async for outcome in admission.run(panes, text, provider=client)]


def test_with_live_chat_off_no_turn_starts(service):
    s = service(live_chat=False)
    with pytest.raises(LiveChatOff) as refused:
        s.limits.admit(ADDRESS, "Hello", 4)
    assert str(refused.value) == OFF
    assert s.limits.places == 0


def test_a_message_over_the_limit_is_refused(service):
    s = service()
    s.limits.admit(ADDRESS, "x" * 4_000, 1).release()
    with pytest.raises(TooLong) as refused:
        s.limits.admit(ADDRESS, "x" * 4_001, 1)
    assert str(refused.value) == "A message may be at most 4,000 characters. This one has 4,001."


def test_a_visitor_s_second_turn_at_once_is_refused_until_the_first_ends(service):
    s = service()
    first = s.limits.admit(ADDRESS, "Hello", 1)
    # The same address written another way is the same visitor.
    for same in (ADDRESS, "::ffff:192.0.2.1"):
        with pytest.raises(TurnInProgress) as refused:
            s.limits.admit(same, "Again", 1)
        assert str(refused.value) == IN_PROGRESS
    s.limits.admit(OTHER, "Hello", 1).release()
    first.release()
    s.limits.admit(ADDRESS, "Again", 1).release()


def test_a_second_release_gives_back_nothing_more(service):
    s = service()
    admission = s.limits.admit(ADDRESS, "Hello", 4)
    s.limits.admit(OTHER, "Hello", 4)
    admission.release()
    admission.release()
    assert s.limits.places == 4
    with pytest.raises(TurnInProgress):
        s.limits.admit(OTHER, "Again", 1)


def test_a_turn_that_needs_a_17th_model_request_is_refused_as_busy_and_starts_no_pane(service):
    s = service(**QUICK)
    for number in range(1, 4):
        s.limits.admit(f"192.0.2.{number}", "Hello", 4)
    s.limits.admit("192.0.2.4", "Hello", 2)
    assert s.limits.places == 14
    model = StandInModel(lambda body: reply())
    with pytest.raises(Busy) as refused:
        s.limits.admit(OTHER, "Hello", 4)
    assert str(refused.value) == BUSY
    assert (s.limits.places, model.received) == (14, [])
    # With every place taken, a turn of one pane would be the 17th request.
    sixteen = s.limits.admit("203.0.113.3", "Hello", 2)
    with pytest.raises(Busy):
        s.limits.admit(OTHER, "Hello", 1)
    sixteen.release()
    # A turn with a place for every pane starts, and gives its places back when it ends.
    outcomes = asyncio.run(_turn(s, OTHER, _first_panes(s.settings)[:2], "Hello", model))
    assert all(outcome.reply is not None for outcome in outcomes)
    assert len(model.received) == 2
    assert s.limits.places == 14


def test_a_51st_conversation_and_a_visitor_s_fifth_are_refused_as_full(service):
    s = service()
    first = s.limits.open(ADDRESS, "conversation 1")
    for number in range(2, 5):
        s.limits.open(ADDRESS, f"conversation {number}")
    with pytest.raises(Full) as refused:
        s.limits.open(ADDRESS, "a fifth")
    assert str(refused.value) == FULL
    for number in range(46):
        s.limits.open(f"10.0.{number // 4}.{number % 4}", number)
    assert s.limits.conversations == 50
    with pytest.raises(Full) as refused:
        s.limits.open(OTHER, "a 51st")
    assert str(refused.value) == FULL
    s.limits.close(first)
    assert s.dropped == ["conversation 1"]
    s.limits.open(OTHER, "a 50th again")


def test_a_conversation_replaced_is_not_counted_and_is_closed_as_the_new_one_opens(service):
    s = service()
    kept = [s.limits.open(ADDRESS, f"conversation {number}") for number in range(1, 5)]
    replacement = s.limits.open(ADDRESS, "a replacement", replacing=kept[0])
    assert s.dropped == ["conversation 1"]
    assert s.limits.get(kept[0]) is None and s.limits.get(replacement) == "a replacement"
    assert s.limits.conversations == 4


def test_a_replacement_refused_as_full_leaves_the_visitor_s_conversation(service):
    """The visitor's address changed since their conversation opened, and the new address
    already has four: the replacement is refused, and the conversation they had is kept."""
    s = service()
    theirs = s.limits.open(ADDRESS, "theirs")
    for number in range(4):
        s.limits.open(OTHER, f"other {number}")
    with pytest.raises(Full):
        s.limits.open(OTHER, "a replacement", replacing=theirs)
    assert s.dropped == []
    assert s.limits.get(theirs) == "theirs"


def test_a_conversation_idle_for_30_minutes_is_gone(service):
    now = clock()
    s = service(now)
    kept = s.limits.open(ADDRESS, "kept")
    idle = s.limits.open(OTHER, "idle")
    now.advance(minutes=29, seconds=59)
    assert s.limits.get(kept) == "kept"
    assert s.dropped == []
    now.advance(seconds=1)
    assert s.limits.get(idle) is None
    assert s.dropped == ["idle"]
    assert s.limits.get(kept) == "kept"
    # The sweep drops what is idle with no request for it.
    now.advance(minutes=30)
    s.limits.sweep()
    assert s.dropped == ["idle", "kept"]
    assert s.limits.conversations == 0
    assert s.limits.get("never-kept") is None


def test_closing_every_conversation_drops_each_once(service):
    s = service()
    first = s.limits.open(ADDRESS, "first")
    s.limits.open(OTHER, "second")
    s.limits.close(first)
    s.limits.close_all()
    assert s.dropped == ["first", "second"]
    assert s.limits.conversations == 0


def test_a_turn_and_the_conversations_from_before_midnight_still_count_after_it(service):
    now = clock(23, 59)
    s = service(now)
    for number in range(4):
        s.limits.open(ADDRESS, number)
    s.limits.admit(ADDRESS, "Hello", 1)
    now.advance(minutes=2)
    with pytest.raises(TurnInProgress):
        s.limits.admit(ADDRESS, "Again", 1)
    with pytest.raises(Full):
        s.limits.open(ADDRESS, "a fifth")


def test_a_request_made_after_midnight_is_charged_to_the_visitor_s_new_day(service):
    now = clock(23, 59)
    s = service(now, **QUICK)
    panes = _first_panes(s.settings)[2:3]

    def answer_after_midnight(call) -> ToolUse:
        now.advance(minutes=2)
        return ToolUse(call, "A result.")

    panes[0].tools = standins.FixedTools(TOOLS, answer_after_midnight)
    model = StandInModel(in_order(_asking_at_a_cost(input=100, output=20), reply(input=200, output=20)))
    before_midnight = s.ledger.visitor(ADDRESS)
    (outcome,) = asyncio.run(_turn(s, ADDRESS, panes, "Hello", model))
    assert outcome.reply is not None
    # The first request was charged to the day before, which is gone; the second to today.
    second = ledger.cost(Usage(200, 0, 20), s.settings)
    assert s.ledger.totals(ADDRESS) == Totals(second, second)
    # The turn's line, timed when it began, has the stored form of the day it began in, so a
    # stored form appears only in lines of its own day.
    (line,) = s.lines
    assert line["visitor"] == before_midnight != s.ledger.visitor(ADDRESS)


def test_a_visitor_at_their_limit_cannot_start_a_turn_and_another_visitor_is_unaffected(service):
    s = service(clock(21, 48))
    # What is left is exactly the least a request reserves, so a turn may start.
    s.ledger.reserve(ADDRESS, Decimal("0.50") - ledger.least(s.settings))
    s.limits.admit(ADDRESS, "Hello", 4).release()
    s.ledger.reserve(ADDRESS, Decimal("0.000001"))
    with pytest.raises(VisitorAllowance) as refused:
        s.limits.admit(ADDRESS, "Hello", 4)
    assert str(refused.value) == VISITOR_AT_LIMIT
    assert s.limits.places == 0
    s.limits.admit(OTHER, "Hello", 4).release()


def test_at_the_service_s_limit_every_visitor_is_refused(service):
    s = service(clock(21, 48), service_daily_limit=Decimal("0.05"))
    s.ledger.reserve("203.0.113.9", Decimal("0.045"))
    for anyone in (ADDRESS, OTHER, "203.0.113.9"):
        with pytest.raises(ServiceAllowance) as refused:
            s.limits.admit(anyone, "Hello", 1)
        assert str(refused.value) == SERVICE_AT_LIMIT


def test_a_visitor_refused_one_day_can_start_a_turn_the_next(service):
    now = clock(23, 0)
    s = service(now, visitor_daily_limit=Decimal("0.01"))
    s.ledger.reserve(ADDRESS, Decimal("0.005"))
    with pytest.raises(VisitorAllowance) as refused:
        s.limits.admit(ADDRESS, "Hello", 4)
    assert "It starts again at midnight UTC, in 1 hour. Everyone" in str(refused.value)
    now.advance(hours=1)
    s.limits.admit(ADDRESS, "Hello", 4).release()


def test_the_time_until_midnight_is_rounded_up_to_a_minute(service):
    now = clock(23, 59)
    now.advance(seconds=30)
    s = service(now, service_daily_limit=Decimal("0.005"))
    with pytest.raises(ServiceAllowance) as refused:
        s.limits.admit(ADDRESS, "Hello", 1)
    assert str(refused.value).endswith("It starts again at midnight UTC, in 1 minute.")


@pytest.mark.parametrize(
    ("limits", "message", "refusal"),
    [
        ({"visitor_daily_limit": Decimal("0.01")}, VISITOR_AT_LIMIT, VisitorAllowance),
        ({"service_daily_limit": Decimal("0.01")}, SERVICE_AT_LIMIT, ServiceAllowance),
    ],
)
def test_when_the_first_request_of_a_turn_reaches_a_limit_the_request_after_its_tool_call_is_not_sent(
    service, limits, message, refusal
):
    s = service(clock(21, 48), reply_limit=1_000, **limits, **QUICK)
    panes = _first_panes(s.settings)[2:3]
    tools_offered = standins.FixedTools(TOOLS)
    panes[0].tools = tools_offered
    # The first request costs $0.009 for its input and $0.001 for its output: the whole limit.
    model = StandInModel(in_order(_asking_at_a_cost(input=30_000, output=1_000), reply()))
    (outcome,) = asyncio.run(_turn(s, ADDRESS, panes, "Hello", model))
    assert outcome.stopped == message
    assert outcome.cause == turn.SPENDING
    assert len(tools_offered.calls) == len(outcome.tool_uses) == 1
    assert len(model.received) == 1
    assert s.ledger.totals(ADDRESS).visitor == Decimal("0.01")
    # Their next turn is refused before it starts.
    with pytest.raises(refusal):
        s.limits.admit(ADDRESS, "Again", 1)


def _usage(body: dict) -> Usage:
    """What the stand-in reports a request used: more for a longer request, a third cached."""
    size = len(json.dumps(body["messages"]))
    return Usage(size // 4, size // 12, 40)


def test_many_turns_started_at_once_never_have_more_than_16_requests_in_progress_and_the_totals_are_what_was_spent(
    service,
):
    s = service(**QUICK)

    def answer(body: dict) -> Step:
        used = _usage(body)
        return reply(input=used.input, cached=used.cached_input, output=used.output, delay=0.02)

    model = StandInModel(answer)
    addresses = [f"192.0.2.{number}" for number in range(1, 13)]
    busy: list[str] = []

    async def visitor(address: str, client) -> list[Outcome]:
        panes = _first_panes(s.settings)
        text = f"Hello from {address}"
        while True:
            try:
                admission = s.limits.admit(address, text, len(panes))
                break
            except Busy:
                busy.append(address)
                await asyncio.sleep(0.005)
        return [outcome async for outcome in admission.run(panes, text, provider=client)]

    async def main() -> list[list[Outcome]]:
        async with standins.provider(model, s.settings) as client:
            return await asyncio.gather(*(visitor(address, client) for address in addresses))

    results = asyncio.run(main())
    assert all(outcome.reply is not None for outcomes in results for outcome in outcomes)
    assert len(model.received) == 48
    assert model.most_in_progress == 16
    assert busy
    assert s.limits.places == 0
    assert len(s.lines) == 12

    def spent(text: str | None) -> Decimal:
        return sum(
            (
                ledger.cost(_usage(received.body), s.settings)
                for received in model.received
                if text is None or received.body["messages"][-1]["content"] == text
            ),
            Decimal(0),
        )

    for address in addresses:
        assert s.ledger.totals(address).visitor == spent(f"Hello from {address}") > 0
    assert s.ledger.totals(ADDRESS).service == spent(None)


def test_a_turn_its_reader_stops_reading_is_released_and_logged(service):
    s = service(**QUICK)
    panes = _first_panes(s.settings)[:2]
    # The plain pane answers at once and the other does not answer before the turn is cut short.
    model = StandInModel(lambda body: reply(delay=0 if body["messages"][0]["role"] == "user" else 30))

    async def main() -> Outcome:
        admission = s.limits.admit(ADDRESS, "Hello", 2)
        async with standins.provider(model, s.settings) as client:
            async with contextlib.aclosing(admission.run(panes, "Hello", provider=client)) as outcomes:
                async for outcome in outcomes:
                    return outcome

    first = asyncio.run(main())
    assert first.index == 0
    assert len(model.cancelled) == 1
    assert s.limits.places == 0
    (line,) = s.lines
    assert [each["outcome"] for each in line["panes"]] == ["reply", "unfinished"]
    # The request cut off reported nothing, so its reservation stays and is charged.
    assert Decimal(line["charged"]) == s.ledger.totals(ADDRESS).visitor > ledger.least(s.settings)
    s.limits.admit(ADDRESS, "Again", 2).release()


def test_the_501st_call_in_a_day_to_a_tool_server_is_not_made_and_its_tools_are_shown_as_not_available(
    tmp_path, service
):
    now = clock(21, 48)
    s = service(now, **QUICK)
    spent_line = (
        "The tool server stand-in, at https://tools.example/mcp, is not available for the rest of today: this "
        "service makes at most 500 calls a day to one tool server, and has made them to this one today. It is "
        "available again after midnight UTC."
    )

    async def main():
        async with tool_server("http") as server:
            package = tool_package(tmp_path / "collection", {"stand-in": {"url": server.url}})
            for _ in range(499):
                s.ledger.take_tool_call(server.url)
            toolbox = await standins.connected(package, s.settings, network_for(server).backend(), quota=s.ledger)
            try:
                panes = [pane.with_package(package, s.settings)]
                panes[0].tools = toolbox
                calls = [
                    {"id": f"call-{number}", "type": "function", "function": {"name": "look_up", "arguments": question}}
                    for number, question in ((500, '{"question": "Q500"}'), (501, '{"question": "Q501"}'))
                ]
                model = StandInModel(in_order(reply(None, tool_calls=calls, finish="tool_calls"), reply()))
                (outcome,) = await _turn(s, ADDRESS, panes, "Hello", model)
                spent = (toolbox.lines, toolbox.definitions)
                now.advance(hours=3)
                offered_again = [definition["function"]["name"] for definition in toolbox.definitions]
                return server, outcome, model, spent, offered_again
            finally:
                await toolbox.aclose()

    server, outcome, model, (lines, definitions), offered_again = asyncio.run(main())
    assert server.calls == [{"tool": "look_up", "question": "Q500"}]
    made, refused = outcome.tool_uses
    assert not made.failed
    assert refused.failed
    assert refused.result == (
        "The call was not made: this service makes at most 500 calls a day to one tool server, and has made "
        "them to this one today. It is available again after midnight UTC."
    )
    assert lines == [spent_line]
    assert definitions == []
    # The request after the calls offered the model no tools.
    assert "tools" in model.received[0].body
    assert "tools" not in model.received[1].body
    assert outcome.reply is not None
    assert "look_up" in offered_again


def test_a_server_that_has_had_the_day_s_calls_is_said_before_the_pane_s_first_turn(tmp_path, service):
    s = service(tool_calls_per_day=1)
    package = tool_package(tmp_path / "collection", {"stand-in": {"url": "https://tools.example/mcp"}})
    toolbox = tools.Toolbox(package, s.settings, quota=s.ledger)
    before = toolbox.lines
    s.ledger.take_tool_call("https://tools.example/mcp")
    assert before == ["Questions in this pane may be sent to the tool server stand-in, at https://tools.example/mcp."]
    assert toolbox.lines == [
        "The tool server stand-in, at https://tools.example/mcp, is not available for the rest of today: this "
        "service makes at most 1 calls a day to one tool server, and has made them to this one today. It is "
        "available again after midnight UTC."
    ]
