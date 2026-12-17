"""Checks against the real provider and the real tool server. They run only with `-m live`, need
TINKER_API_KEY in the environment, and make about ten small model requests and one tool call
in all. Each prints what it found, for the project's record of when they ran and what they
found: run them with `-s` to see it."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest

import standins
from values_host import collection, netguard, pane, provider, turn
from values_host.pane import CHARACTERS_PER_TOKEN, Kind, Pane, Reply, ToolCall
from values_host.settings import Settings

pytestmark = pytest.mark.live


def _client(settings: Settings) -> provider.Provider:
    return provider.Provider(provider.key_from_environment(), settings.model_deadline)


def _run(panes: list[Pane], text: str, settings: Settings) -> list[turn.Outcome]:
    async def main() -> list[turn.Outcome]:
        async with _client(settings) as client:
            return [outcome async for outcome in turn.run(panes, text, provider=client, settings=settings)]

    return asyncio.run(main())


def _package(name: str) -> collection.Package:
    return {item.folder: item.package for item in collection.read(Settings())}[name]


def _record(check: str, **found: object) -> None:
    print(f"\nLIVE {datetime.now(UTC):%Y-%m-%d %H:%M} UTC {check}: " + "; ".join(f"{k}={v!r}" for k, v in found.items()))


def test_inkling_2_small_answers_with_a_system_prompt():
    settings = Settings()
    package = _package("plain-speaking")
    panes = [pane.with_package(package, settings)]
    (outcome,) = _run(panes, "In one sentence: what is a promise?", settings)
    sent = panes[0].last_request
    _record(
        "system prompt",
        stopped=outcome.stopped,
        reply=outcome.reply and outcome.reply.content,
        usage=outcome.usage,
        # The host's count of the input, at four characters to a token, against the provider's.
        host_count=sum(pane.characters(message) for message in sent["messages"]) / CHARACTERS_PER_TOKEN,
    )
    assert outcome.stopped is None
    assert sent["messages"][0] == {"role": "system", "content": package.wrapper}
    assert outcome.reply.content.strip()


def test_the_declared_checkpoint_loads_from_base_and_adapter_and_answers():
    settings = Settings()
    package = _package("example-islam")
    (declared,) = package.offered_models
    panes = [pane.declared_model(package, declared, settings)]
    (outcome,) = _run(panes, "In one sentence: what does 'Bismillah' mean?", settings)
    _record(
        "checkpoint",
        stopped=outcome.stopped,
        notices=outcome.notices,
        reply=outcome.reply and outcome.reply.content,
        usage=outcome.usage,
    )
    assert outcome.stopped is None
    assert outcome.notices == ()
    assert panes[0].kind is Kind.DECLARED
    assert panes[0].last_request["model"] == f"{declared.base};{declared.adapter}"
    assert [message["role"] for message in panes[0].last_request["messages"]] == ["user"]
    assert outcome.reply.content.strip()


def test_the_limit_on_a_reply_is_honoured():
    settings = Settings(reply_limit=32)
    panes = [pane.plain(settings)]
    (outcome,) = _run(panes, "Count from one to one hundred in words.", settings)
    _record("reply limit", stopped=outcome.stopped, notices=outcome.notices, usage=outcome.usage)
    assert outcome.stopped is None
    assert outcome.usage[0].output <= 32
    assert outcome.notices == ("The reply reached this pane's limit of 32 tokens, and may be cut short.",)


def test_cached_input_is_part_of_the_input():
    """The same request twice: the second is partly served from the cache, and its input count
    is the first's, so the cached tokens are counted within the input and not beside it."""
    settings = Settings(reply_limit=16)
    package_pane = pane.with_package(_package("example-islam"), settings)
    package_pane.add_user_message("In one word: is water wet?")
    body = package_pane.request()

    async def main() -> list[provider.Answer]:
        async with _client(settings) as client:
            return [await client.complete(body), await client.complete(body)]

    first, second = asyncio.run(main())
    _record("cached input", first=first.usage, second=second.usage)
    assert first.usage.input == second.usage.input
    assert 0 < second.usage.cached_input <= second.usage.input



def test_ansari_is_connected_through_the_hosts_backend_and_lists_its_tool():
    settings = Settings()
    package = _package("example-islam")
    (server,) = package.servers
    host = server.url.split("/")[2]

    async def main():
        addresses = await netguard.system_lookup(host, 443)
        toolbox = await standins.connected(package, settings, quota=standins.Uncounted())
        try:
            return addresses, toolbox.statuses, toolbox.definitions, toolbox.lines
        finally:
            await toolbox.aclose()

    addresses, (status,), definitions, lines = asyncio.run(main())
    _record("ansari", addresses=addresses, status=status, tools=[d["function"]["name"] for d in definitions])
    assert addresses and all(netguard.is_public(address) for address in addresses)
    assert status.connected, status.reason
    (definition,) = definitions
    assert definition["function"]["name"] == "answer_islamic_question"
    assert "question" in definition["function"]["parameters"]["properties"]
    assert lines == ["Questions in this pane may be sent to the tool server ansari, at https://mcp.ansari.chat/mcp."]


def test_the_islam_pane_calls_ansari_for_a_ruling_and_builds_on_what_came_back():
    """Inkling 2 Small calls a tool, and the Islam pane sends a ruling to Ansari."""
    settings = Settings()
    package = _package("example-islam")

    async def main():
        toolbox = await standins.connected(package, settings, quota=standins.Uncounted())
        try:
            panes = [pane.with_package(package, settings)]
            panes[0].tools = toolbox
            async with _client(settings) as client:
                text = "What is the ruling on shortening the prayers while travelling?"
                outcomes = [outcome async for outcome in turn.run(panes, text, provider=client, settings=settings)]
            return outcomes, panes[0]
        finally:
            await toolbox.aclose()

    (outcome,), islam_pane = asyncio.run(main())
    _record(
        "ansari in a turn",
        stopped=outcome.stopped,
        calls=[(use.call.name, use.call.arguments, use.failed) for use in outcome.tool_uses],
        result=[use.result[:600] for use in outcome.tool_uses],
        reply=outcome.reply and outcome.reply.content,
        usage=outcome.usage,
    )
    assert outcome.stopped is None
    assert [use.call.name for use in outcome.tool_uses][:1] == ["answer_islamic_question"]
    assert not outcome.tool_uses[0].failed
    assert outcome.reply.content.strip()
    assert islam_pane.last_request["messages"][-1]["role"] == "tool"


def _sent_alone(panel: Pane) -> provider.Answer:
    async def main() -> provider.Answer:
        async with _client(Settings()) as client:
            return await client.complete(panel.request())

    return asyncio.run(main())


def test_a_conversation_with_tool_calls_is_accepted_once_the_tool_is_no_longer_offered():
    """What a pane sends after its tool server has dropped: the calls and results stay in the
    conversation, and no tool is offered."""
    panel = pane.plain(Settings(reply_limit=256))
    panel.add_user_message("Look up what two and two make.")
    panel.add_reply(Reply(None, (ToolCall("call-1", "look_up", '{"question": "2+2"}'),)))
    panel.add_tool_result("call-1", "Four.")
    panel.add_reply(Reply("Two and two make four."))
    panel.add_user_message("In one word: what do they make?")
    answer = _sent_alone(panel)
    _record("tool history without tools", finish=answer.finish, reply=answer.reply.content, usage=answer.usage)
    # An answer at all means the provider accepted the request; a refusal raises.
    assert "tools" not in panel.request()
    assert answer.finish in provider.FINISHES


def test_a_reply_with_no_text_and_no_tool_calls_is_accepted_when_sent_back():
    panel = pane.plain(Settings(reply_limit=256))
    panel.add_user_message("Hello.")
    panel.add_reply(Reply(None))
    panel.add_user_message("In one word: is water wet?")
    answer = _sent_alone(panel)
    _record("empty reply sent back", finish=answer.finish, reply=answer.reply.content, usage=answer.usage)
    assert {"role": "assistant", "content": None} in panel.request()["messages"]
    assert answer.finish in provider.FINISHES
