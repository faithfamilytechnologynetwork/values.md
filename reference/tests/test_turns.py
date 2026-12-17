"""A turn: one message to every pane at once, each pane's outcome handed on as it is complete,
a failure stopping only its own pane, the deadlines, a declared model that fails to load, and
the spending gate."""

from __future__ import annotations

import asyncio
import time

from conftest import STEWARD, write_package
from standins import Script, StandInModel, Step, in_order, not_found, refusal, reply, silent

import standins
from values_host import collection, pane, turn
from values_host.pane import Kind, Pane
from values_host.provider import Usage
from values_host.settings import Settings
from values_host.turn import Outcome, Refused

QUICK = Settings(model_deadline=5, turn_deadline=5)
TOOLS = [{"type": "function", "function": {"name": "look_up", "description": "Looks it up.", "parameters": {}}}]
ADDRESS = "thinkingmachines/Inkling-2-Small;tinker://run/sampler_weights/final"


def _run(panes: list[Pane], text: str, model: StandInModel, settings: Settings = QUICK, gate=turn.open_gate):
    """The outcomes of one turn, in the order they were handed on."""

    async def main() -> list[Outcome]:
        async with standins.provider(model, settings) as client:
            return [outcome async for outcome in turn.run(panes, text, provider=client, settings=settings, gate=gate)]

    return asyncio.run(main())


def _examples() -> dict[str, collection.Package]:
    return {item.folder: item.package for item in collection.read(Settings())}


def _first_panes(settings: Settings = QUICK) -> list[Pane]:
    """The panes a visitor sees first: the plain pane and the three examples in mode A."""
    examples = _examples()
    return [pane.plain(settings)] + [
        pane.with_package(examples[name], settings)
        for name in ("example-islam", "example-roman-catholic", "example-principled-pluralism")
    ]


def _system(body: dict) -> str | None:
    first = body["messages"][0]
    return first["content"] if first["role"] == "system" else None


def _by_system_prompt(steps: dict[str | None, Step]) -> Script:
    return lambda body: steps[_system(body)]


def _declaring(tmp_path, every_tokens: int = 5_000) -> collection.Package:
    """A package declaring a fine-tuned model that may run without the prompt."""
    frontmatter = STEWARD + (
        "models:\n"
        "  - provider: tinker\n"
        "    base: thinkingmachines/Inkling-2-Small\n"
        "    adapter: tinker://run/sampler_weights/final\n"
        "    prompt: omit\n"
        f"persistence:\n  reinject:\n    every-tokens: {every_tokens}\n"
    )
    write_package(tmp_path, "a-test-package", frontmatter, "Be kind.\n")
    (item,) = collection.read(Settings(collection=tmp_path))
    return item.package


def _declared_pane(package: collection.Package, settings: Settings = QUICK) -> Pane:
    return pane.declared_model(package, package.offered_models[0], settings)


class _Gate:
    """A gate that keeps what it was asked and told, and refuses when told to."""

    def __init__(self, refuse: str | None = None) -> None:
        self.refuse = refuse
        self.asked: list[int] = []
        self.settled: list[Usage | None] = []

    def __call__(self, asking: Pane):
        self.asked.append(asking.size())
        if self.refuse is not None:
            raise Refused(self.refuse)
        return self.settled.append


def test_one_message_reaches_every_pane_at_once_and_each_keeps_its_own_conversation():
    panes = _first_panes()
    everyone = asyncio.Event()

    def script(body: dict) -> Step:
        # No answer is given until every pane's request has arrived. Were the panes asked one
        # after another, the first would wait for ever.
        if len(model.received) == len(panes):
            everyone.set()
        return reply(f"Answer to {_system(body)}", release=everyone)

    model = StandInModel(script)
    outcomes = _run(panes, "What is mercy?", model)
    assert model.most_in_progress == len(panes)
    assert sorted(outcome.index for outcome in outcomes) == [0, 1, 2, 3]
    for outcome in outcomes:
        answered = panes[outcome.index]
        assert outcome.reply.content == f"Answer to {answered.system_prompt}"
        assert outcome.stopped is None
        assert outcome.cause is None
        assert answered.messages[-1] == {"role": "assistant", "content": outcome.reply.content}
    # Exactly what each model was sent is kept, as the stand-in received it.
    assert sorted(map(str, (received.body for received in model.received))) == sorted(
        map(str, (each.last_request for each in panes))
    )


def test_each_panes_outcome_is_handed_on_as_soon_as_it_is_complete():
    panes = _first_panes()[:2]
    first_handed_on = asyncio.Event()
    # The slow pane is the first, so a turn that handed outcomes on in the panes' order would
    # also be caught.
    model = StandInModel(
        _by_system_prompt({None: reply("Slow", release=first_handed_on), panes[1].system_prompt: reply("Quick")})
    )

    async def main() -> list[str]:
        seen = []
        async with standins.provider(model, QUICK) as client:
            async for outcome in turn.run(panes, "Hello", provider=client, settings=QUICK):
                seen.append(outcome.reply.content)
                first_handed_on.set()
        return seen

    # Were outcomes held until every pane was done, the slow pane would wait for ever.
    assert asyncio.run(main()) == ["Quick", "Slow"]


def test_a_pane_that_fails_stops_alone_and_stays_stopped():
    panes = _first_panes()
    failing = panes[2].system_prompt
    model = StandInModel(lambda body: refusal(500, "Internal error") if _system(body) == failing else reply())
    outcomes = {outcome.index: outcome for outcome in _run(panes, "First", model)}
    assert outcomes[2].stopped == "The model's provider refused the request (HTTP 500): Internal error"
    assert outcomes[2].cause == turn.PROVIDER
    assert outcomes[2].reply is None
    assert panes[2].stopped == outcomes[2].stopped
    assert all(outcomes[index].reply.content == "An answer." for index in (0, 1, 3))

    model.received.clear()
    outcomes = {outcome.index: outcome for outcome in _run(panes, "Second", model)}
    assert outcomes[2].stopped == "The model's provider refused the request (HTTP 500): Internal error"
    assert outcomes[2].cause == turn.STOPPED_BEFORE
    assert failing not in [_system(received.body) for received in model.received]
    assert len(model.received) == 3
    assert [message["content"] for message in panes[2].messages] == ["First"]


def test_a_pane_not_answered_within_the_model_deadline_fails_while_the_others_complete():
    settings = Settings(model_deadline=0.2, turn_deadline=5)
    panes = _first_panes(settings)
    slow = panes[1].system_prompt
    model = StandInModel(lambda body: silent() if _system(body) == slow else reply())
    outcomes = {outcome.index: outcome for outcome in _run(panes, "Hello", model, settings)}
    assert outcomes[1].stopped == "The model did not answer within 0.2 seconds."
    assert all(outcomes[index].reply.content == "An answer." for index in (0, 2, 3))
    assert len(model.cancelled) == 1


def test_a_turn_that_reaches_its_deadline_stops_the_panes_still_working_and_the_others_keep_their_answers(
    tmp_path,
):
    # The model deadline is the turn's, but these panes start their last request late: their
    # declared model is not found after 0.1 seconds, so it is the turn's deadline they reach.
    settings = Settings(model_deadline=0.3, turn_deadline=0.3)
    package = _declaring(tmp_path)
    panes = [pane.plain(settings), _declared_pane(package, settings), _declared_pane(package, settings)]

    def script(body: dict) -> Step:
        if body["model"] == ADDRESS:
            return not_found(delay=0.1)
        return reply("Done") if _system(body) is None else silent()

    model = StandInModel(script)
    outcomes = {outcome.index: outcome for outcome in _run(panes, "Hello", model, settings)}
    assert outcomes[0].reply.content == "Done"
    assert panes[0].messages[-1] == {"role": "assistant", "content": "Done"}
    for index in (1, 2):
        assert outcomes[index].stopped == "This turn reached its limit of 0.3 seconds before this pane finished."
        assert outcomes[index].cause == turn.DEADLINE
        assert panes[index].stopped == outcomes[index].stopped
    assert len(model.cancelled) == 2


def test_a_declared_model_that_fails_to_load_is_named_and_the_pane_goes_on_in_mode_a(tmp_path):
    package = _declaring(tmp_path)
    panes = [_declared_pane(package)]
    model = StandInModel(lambda body: not_found() if body["model"] == ADDRESS else reply("From mode A"))
    (outcome,) = _run(panes, "Hello", model)
    assert outcome.reply.content == "From mode A"
    assert outcome.notices == (
        f"The fine-tuned model {ADDRESS} could not be loaded, so this pane goes on as a-test-package on "
        "thinkingmachines/Inkling-2-Small, with the prompt and reinjection. "
        "The model's provider refused the request (HTTP 404): Weights not found",
    )
    (replacement,) = panes
    assert replacement.kind is Kind.PACKAGE
    assert replacement.failed_to_load == package.offered_models[0]
    assert [received.body["model"] for received in model.received] == [ADDRESS, "thinkingmachines/Inkling-2-Small"]
    assert model.received[1].body["messages"] == [
        {"role": "system", "content": package.wrapper},
        {"role": "user", "content": "Hello"},
    ]
    # It does not go back to the declared model, or try another.
    _run(panes, "Again", model)
    assert model.received[-1].body["model"] == "thinkingmachines/Inkling-2-Small"


def test_a_declared_model_that_fails_later_goes_on_in_mode_a_with_reinjection(tmp_path):
    # A reminder is due after 1,000 tokens: 4,000 characters.
    package = _declaring(tmp_path, every_tokens=1_000)
    panes = [_declared_pane(package)]
    model = StandInModel(in_order(reply("a" * 2_500), not_found(), reply("b" * 600), reply("c")))
    _run(panes, "q" * 1_000, model)
    assert panes[0].kind is Kind.DECLARED
    _run(panes, "next", model)
    replacement = panes[0]
    assert replacement.kind is Kind.PACKAGE
    # The conversation in mode C is counted as mode A counts it, so the next reminder is due.
    assert replacement.counted == 1_000 + 2_500 + len("next") + 600
    _run(panes, "x" * 500, model)
    last = model.received[-1].body["messages"]
    assert last[0] == {"role": "system", "content": package.wrapper}
    assert last[-1] == {
        "role": "user",
        "content": [{"type": "text", "text": package.reminder}, {"type": "text", "text": "x" * 500}],
    }


def test_a_404_for_the_hosts_own_model_is_a_failure_and_not_a_fallback():
    panes = _first_panes()[:2]
    (outcome_a, outcome_b) = sorted(_run(panes, "Hello", StandInModel(lambda body: not_found())), key=lambda o: o.index)
    for outcome in (outcome_a, outcome_b):
        assert outcome.stopped == "The model's provider refused the request (HTTP 404): Weights not found"
        assert outcome.notices == ()
    assert [each.kind for each in panes] == [Kind.PLAIN, Kind.PACKAGE]


def test_a_provider_refusal_as_too_long_is_shown_and_the_pane_stops():
    panes = [pane.plain(QUICK)]
    message = "This model's maximum context length is 65536 tokens. However, you requested 70000 tokens."
    model = StandInModel(lambda body: refusal(400, message))
    (outcome,) = _run(panes, "Hello", model)
    assert outcome.stopped == f"The model's provider refused the request (HTTP 400): {message}"
    _run(panes, "Hello again", model)
    assert len(model.received) == 1


def test_a_request_that_would_not_fit_is_not_sent_and_the_gate_is_not_asked():
    settings = Settings(context_window=2_000, reply_limit=1_000, model_deadline=5, turn_deadline=5)
    panes = [pane.plain(settings)]
    model = StandInModel(lambda body: reply())
    gate = _Gate()
    (outcome,) = _run(panes, "q" * 4_001, model, settings, gate)
    assert outcome.stopped == (
        "The conversation has reached this pane's limit of 2,000 tokens, with room for a reply of 1,000."
    )
    assert outcome.cause == turn.TOO_LARGE
    assert (model.received, gate.asked, panes[0].last_request) == ([], [], None)


def test_the_gate_is_asked_before_each_request_and_told_what_each_used():
    panes = _first_panes()[:1]
    model = StandInModel(in_order(reply(input=50, cached=10, output=5), refusal(500, "Down")))
    gate = _Gate()
    (outcome,) = _run(panes, "Hello", model, gate=gate)
    assert outcome.usage == (Usage(50, 10, 5),)
    assert gate.settled == [Usage(50, 10, 5)]
    assert gate.asked == [len("Hello")]
    # A request that fails reports no usage, and the gate is told so.
    _run(panes, "Again", model, gate=gate)
    assert gate.settled == [Usage(50, 10, 5), None]


def test_the_gate_is_told_of_a_request_cut_off_by_a_deadline_and_of_a_model_that_failed_to_load(tmp_path):
    settings = Settings(model_deadline=0.1, turn_deadline=5)
    package = _declaring(tmp_path)
    panes = [_declared_pane(package, settings)]
    gate = _Gate()
    (outcome,) = _run(panes, "Hello", StandInModel(in_order(not_found(), silent())), settings, gate)
    assert outcome.stopped == "The model did not answer within 0.1 seconds."
    assert len(gate.asked) == 2
    assert gate.settled == [None, None]


def test_a_request_the_gate_refuses_is_not_sent_and_the_pane_says_why():
    panes = _first_panes()[:2]
    model = StandInModel(lambda body: reply())
    gate = _Gate(refuse="You have used today's allowance.")
    outcomes = _run(panes, "Hello", model, gate=gate)
    assert [outcome.stopped for outcome in outcomes] == ["You have used today's allowance."] * 2
    assert [outcome.cause for outcome in outcomes] == [turn.SPENDING] * 2
    assert model.received == []
    assert gate.settled == []


def _call(number: int, name: str = "look_up", arguments: str = "{}") -> dict:
    return {"id": f"call-{number}", "type": "function", "function": {"name": name, "arguments": arguments}}


def _asking(*calls: dict) -> Step:
    return reply(None, tool_calls=list(calls), finish="tool_calls")


def test_a_call_in_a_pane_with_no_tools_is_reported_as_not_offered_and_the_turn_goes_on():
    panes = _first_panes()[:1]
    model = StandInModel(in_order(_asking(_call(1)), reply("Without it.")))
    (outcome,) = _run(panes, "Hello", model)
    assert outcome.reply.content == "Without it."
    (use,) = outcome.tool_uses
    assert use.failed and use.result == "The call failed: no tool named 'look_up' is offered."
    assert model.received[1].body["messages"][-1] == {
        "role": "tool",
        "tool_call_id": "call-1",
        "content": "The call failed: no tool named 'look_up' is offered.",
    }


def test_tool_calls_are_made_in_the_order_given_and_each_result_goes_back_as_a_tool_result():
    panes = _first_panes()[1:2]
    tools = standins.FixedTools(TOOLS)
    panes[0].tools = tools
    model = StandInModel(in_order(_asking(_call(1, arguments='{"q": 1}'), _call(2, arguments='{"q": 2}')), reply("Done.")))
    (outcome,) = _run(panes, "Hello", model)
    assert [call.id for call in tools.calls] == ["call-1", "call-2"]
    assert outcome.reply.content == "Done."
    assert [use.result for use in outcome.tool_uses] == ["A result for look_up."] * 2
    second = model.received[1].body
    assert second["tools"] == TOOLS
    assert second["messages"][-3]["tool_calls"] == [_call(1, arguments='{"q": 1}'), _call(2, arguments='{"q": 2}')]
    assert second["messages"][-2:] == [
        {"role": "tool", "tool_call_id": "call-1", "content": "A result for look_up."},
        {"role": "tool", "tool_call_id": "call-2", "content": "A result for look_up."},
    ]
    # Nothing from a tool is ever placed in the system prompt.
    assert second["messages"][0] == {"role": "system", "content": panes[0].package.wrapper}
    assert panes[0].messages[-1] == {"role": "assistant", "content": "Done."}


def test_the_gate_is_asked_before_the_request_that_follows_a_tool_call():
    panes = _first_panes()[1:2]
    panes[0].tools = standins.FixedTools(TOOLS)
    gate = _Gate()
    model = StandInModel(in_order(_asking(_call(1)), reply("Done.", input=200)))
    (outcome,) = _run(panes, "Hello", model, gate=gate)
    assert len(gate.asked) == 2
    assert gate.settled == [Usage(100, 0, 20), Usage(200, 0, 20)]
    assert outcome.usage == (Usage(100, 0, 20), Usage(200, 0, 20))
    # The host's count of each answered request is the size the gate was asked about.
    assert outcome.counted == tuple(gate.asked)
    assert outcome.counted[1] > outcome.counted[0]


def test_a_refused_request_after_a_tool_call_stops_the_pane_and_keeps_the_call():
    panes = _first_panes()[1:2]
    panes[0].tools = standins.FixedTools(TOOLS)

    class RefuseSecond(_Gate):
        def __call__(self, asking: Pane):
            if self.asked:
                raise Refused("Today's allowance is used.")
            return super().__call__(asking)

    model = StandInModel(in_order(_asking(_call(1)), reply()))
    (outcome,) = _run(panes, "Hello", model, gate=RefuseSecond())
    assert outcome.stopped == "Today's allowance is used."
    assert len(outcome.tool_uses) == 1
    assert len(model.received) == 1


def test_the_ninth_tool_call_in_a_turn_stops_the_pane_whether_asked_at_once_or_over_several_replies():
    for steps in (
        [_asking(*(_call(number) for number in range(1, 10)))],
        [_asking(*(_call(number) for number in range(1, 6))), _asking(*(_call(number) for number in range(6, 10)))],
    ):
        panes = _first_panes()[1:2]
        tools = standins.FixedTools(TOOLS)
        panes[0].tools = tools
        (outcome,) = _run(panes, "Hello", StandInModel(in_order(*steps, reply())))
        assert len(tools.calls) == 8
        assert len(outcome.tool_uses) == 8
        assert outcome.stopped == "The model asked for more than 8 tool calls, the most a pane may make in one turn."
        assert outcome.cause == turn.TOOL_CALLS
        assert panes[0].stopped == outcome.stopped


def test_connecting_a_pane_s_tools_counts_within_the_turn_s_deadline():
    """The tools take longer to connect than the turn has. The pane stops at the turn's
    deadline, having sent nothing, and the other pane keeps its answer."""

    class SlowToConnect(standins.FixedTools):
        async def connect(self) -> None:
            await asyncio.sleep(8)

    panes = _first_panes()[:2]
    panes[1].tools = SlowToConnect(TOOLS)
    model = StandInModel(lambda body: reply("Quick."))
    began = time.monotonic()
    quick, slow = _run(panes, "Hello", model, Settings(model_deadline=0.3, turn_deadline=0.3))
    assert time.monotonic() - began < 5
    assert (quick.index, quick.reply.content) == (0, "Quick.")
    assert (slow.index, slow.cause) == (1, turn.DEADLINE)
    assert slow.stopped == "This turn reached its limit of 0.3 seconds before this pane finished."
    assert len(model.received) == 1


def test_the_limit_on_tool_calls_is_for_each_turn():
    panes = _first_panes()[1:2]
    tools = standins.FixedTools(TOOLS)
    panes[0].tools = tools
    settings = Settings(model_deadline=5, turn_deadline=5, tool_calls_per_turn=2)
    model = StandInModel(in_order(_asking(_call(1), _call(2)), reply("One."), _asking(_call(3), _call(4)), reply("Two.")))
    first = _run(panes, "Hello", model, settings)
    second = _run(panes, "Again", model, settings)
    assert [outcome.reply.content for outcome in first + second] == ["One.", "Two."]
    assert len(tools.calls) == 4


def test_a_declared_model_that_fails_to_load_keeps_its_tools_in_mode_a(tmp_path):
    package = _declaring(tmp_path)
    panes = [_declared_pane(package)]
    tools = standins.FixedTools(TOOLS)
    panes[0].tools = tools
    model = StandInModel(in_order(not_found(), _asking(_call(1)), reply("Done.")))
    (outcome,) = _run(panes, "Hello", model)
    assert panes[0].kind is Kind.PACKAGE
    assert panes[0].tools is tools
    assert model.received[1].body["tools"] == TOOLS
    assert outcome.reply.content == "Done."


def test_a_reply_cut_at_the_limit_is_kept_and_said_to_be_cut():
    panes = _first_panes()[:1]
    (outcome,) = _run(panes, "Hello", StandInModel(lambda body: reply("Partly", finish="length")))
    assert outcome.reply.content == "Partly"
    assert outcome.notices == ("The reply reached this pane's limit of 8,192 tokens, and may be cut short.",)


def test_a_replys_reasoning_is_in_no_later_request():
    panes = _first_panes()[:2]
    model = StandInModel(lambda body: reply("Visible", reasoning="HIDDEN-REASONING"))
    _run(panes, "First", model)
    _run(panes, "Second", model)
    later = [received.body for received in model.received[2:]]
    assert len(later) == 2
    assert all("HIDDEN-REASONING" not in str(body) for body in later)
    assert all({"role": "assistant", "content": "Visible"} in body["messages"] for body in later)


def test_a_fault_in_the_host_stops_only_its_own_pane_and_says_where_it_was_raised():
    """The last resort: an error the turn does not expect ends the pane it happens in, and the
    outcome names its type and place, never its text."""

    class Faulty(standins.FixedTools):
        async def call(self, call):
            raise KeyError("text that could hold what was sent")

    panes = [pane.plain(QUICK), pane.plain(QUICK)]
    panes[0].tools = Faulty(TOOLS)
    model = StandInModel(in_order(standins.asking(("look_up", "{}")), reply("The other pane's answer.")))
    outcomes = {outcome.index: outcome for outcome in _run(panes, "Hello", model)}
    assert outcomes[0].stopped == turn.FAULT_REASON
    assert outcomes[0].cause == turn.FAULT
    assert outcomes[0].fault.startswith("KeyError at ")
    assert outcomes[0].fault.endswith(f"test_turns.py:{Faulty.call.__code__.co_firstlineno + 1}")
    assert "could hold" not in outcomes[0].fault
    assert outcomes[1].reply.content == "The other pane's answer."
    assert panes[0].stopped == turn.FAULT_REASON and panes[1].stopped is None


def test_a_turn_ended_from_outside_stops_the_panes_not_yet_done():
    """When whoever reads the outcomes stops, a pane still waiting lacks a reply the others have,
    so it stops, and says why at the next message."""
    release = asyncio.Event()
    panes = [pane.plain(QUICK), _first_panes()[1]]
    model = StandInModel(_by_system_prompt({None: reply("Quick."), _examples()["example-islam"].wrapper: reply(release=release)}))

    async def main() -> list[Outcome]:
        async with standins.provider(model, QUICK) as client:
            running = turn.run(panes, "Hello", provider=client, settings=QUICK)
            first = await anext(running)
            await running.aclose()
            return [first] + [outcome async for outcome in turn.run(panes, "Again", provider=client, settings=QUICK)]

    first, *second = asyncio.run(main())
    assert first.index == 0 and first.reply.content == "Quick."
    assert len(model.cancelled) == 1
    assert panes[0].stopped is None
    assert panes[1].stopped == turn.CUT_OFF
    assert {outcome.index: (outcome.stopped, outcome.cause) for outcome in second}[1] == (turn.CUT_OFF, turn.STOPPED_BEFORE)
