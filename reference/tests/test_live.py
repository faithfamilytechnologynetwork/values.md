"""Checks against the real provider. They run only with `-m live`, need TINKER_API_KEY in the
environment, and make five small requests in all. Each prints what the provider reported, for
the project's record of when they ran and what they found: run them with `-s` to see it."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest

from values_host import collection, pane, provider, turn
from values_host.pane import CHARACTERS_PER_TOKEN, Kind, Pane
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

