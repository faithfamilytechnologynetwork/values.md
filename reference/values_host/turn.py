"""A turn: one message sent to every pane at once, each pane on its own task.

Each pane's outcome is handed on as soon as that pane is done, so a slow pane holds up no
other. A pane that fails stops alone, and says why in plain words. A pane that has stopped
stays stopped for the rest of its conversation, because its conversation now lacks a reply the
other panes have. The turn has a deadline, and every pane is done by it.

Before each model request, the turn asks a spending gate whether the request may be sent. The
gate answers with what to tell it once the request is over: the usage the provider reported,
or None when it reported none."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass

from values_host.pane import Kind, Pane, Reply, TooLarge, fallback
from values_host.provider import Answer, NotFound, Provider, ProviderError, Usage
from values_host.settings import Settings

Settle = Callable[[Usage | None], None]
Gate = Callable[[Pane], Settle]


class Refused(Exception):
    """The spending gate does not let a request be sent. Its text says why, for the pane."""


def open_gate(pane: Pane) -> Settle:
    """A gate with no limit on spending: every request may be sent."""
    return _settled


def _settled(usage: Usage | None) -> None:
    pass


@dataclass(frozen=True)
class Outcome:
    """How a turn ended in one pane: with a reply, or stopped with the reason. Notices are what
    else the pane says, such as a declared model that failed to load. `usage` holds what each
    request of the turn used, as the provider reported it."""

    index: int
    reply: Reply | None = None
    stopped: str | None = None
    notices: tuple[str, ...] = ()
    usage: tuple[Usage, ...] = ()


async def run(
    panes: list[Pane],
    text: str,
    *,
    provider: Provider,
    settings: Settings,
    gate: Gate = open_gate,
) -> AsyncIterator[Outcome]:
    """Sends `text` to every pane and yields each pane's outcome as it is complete. A pane whose
    declared model fails to load is replaced in `panes` by its package in mode A."""
    deadline = asyncio.get_running_loop().time() + settings.turn_deadline
    tasks = [
        asyncio.create_task(_in_pane(index, panes, text, provider, settings, gate, deadline))
        for index in range(len(panes))
    ]
    try:
        for finished in asyncio.as_completed(tasks):
            yield await finished
    finally:
        # Reached early only when whoever is reading the outcomes stops, or a pane's task raised.
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def _in_pane(
    index: int,
    panes: list[Pane],
    text: str,
    provider: Provider,
    settings: Settings,
    gate: Gate,
    deadline: float,
) -> Outcome:
    pane = panes[index]
    if pane.stopped is not None:
        return Outcome(index, stopped=pane.stopped)
    pane.add_user_message(text)
    notices: list[str] = []
    usage: list[Usage] = []
    try:
        async with asyncio.timeout_at(deadline):
            while True:
                try:
                    answer = await _request(pane, provider, gate)
                except NotFound as error:
                    if pane.kind is not Kind.DECLARED:
                        raise
                    pane = panes[index] = fallback(pane, settings)
                    notices.append(
                        f"The fine-tuned model {pane.failed_to_load.address} could not be loaded, so this pane "
                        f"goes on as {pane.package.name} on {pane.model}, with the prompt and reinjection. {error}"
                    )
                    continue
                usage.append(answer.usage)
                break
    except TimeoutError:
        reason = f"This turn reached its limit of {settings.turn_deadline:g} seconds before this pane finished."
        return _stop(index, pane, reason, notices, usage)
    except (TooLarge, Refused, ProviderError) as error:
        return _stop(index, pane, str(error), notices, usage)
    if answer.reply.tool_calls:
        return _stop(index, pane, "The model asked to call a tool, and this pane has no tools.", notices, usage)
    pane.add_reply(answer.reply)
    if answer.finish == "length":
        notices.append(f"The reply reached this pane's limit of {pane.reply_limit:,} tokens, and may be cut short.")
    return Outcome(index, reply=answer.reply, notices=tuple(notices), usage=tuple(usage))


async def _request(pane: Pane, provider: Provider, gate: Gate) -> Answer:
    """One model request. It is built, and so checked against the window, before the gate is
    asked, and the gate is told how it ended however it ends."""
    body = pane.request()
    settle = gate(pane)
    usage = None
    try:
        pane.last_request = body
        answer = await provider.complete(body)
        usage = answer.usage
        return answer
    finally:
        settle(usage)


def _stop(index: int, pane: Pane, reason: str, notices: list[str], usage: list[Usage]) -> Outcome:
    pane.stopped = reason
    return Outcome(index, stopped=reason, notices=tuple(notices), usage=tuple(usage))
