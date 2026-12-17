"""A turn: one message sent to every pane at once, each pane on its own task.

Each pane's outcome is handed on as soon as that pane is done, so a slow pane holds up no
other. A pane that fails stops alone, and says why in plain words. A pane that has stopped
stays stopped for the rest of its conversation, because its conversation now lacks a reply the
other panes have. The turn has a deadline, and every pane is done by it. A turn ended from
outside before a pane is done stops that pane, for the same reason.

A pane's tools are connected at the start of its first turn, on the pane's own task and within
the turn's deadline, so a slow tool server holds up no other pane. A turn ended from outside
while they connect ends only once they are closed.

A reply that asks for tools has them called, one after another in the order the model gives
them, and each result goes back to the model as a tool result. A pane makes at most the set
number of tool calls in one turn, and the call that would pass it stops the pane.

Before each model request, including the one that follows a tool call, the turn asks a spending
gate whether the request may be sent. The gate answers with what to tell it once the request is
over: the usage the provider reported, or None when it reported none.

An error the turn does not expect, which is a fault in the host, stops only the pane it happens
in. The pane says so, and the outcome names the error's type and where it was raised, without
its text, which can hold what was sent."""

from __future__ import annotations

import asyncio
import traceback
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass

from values_host.pane import Kind, Pane, Reply, TooLarge, ToolCall, ToolUse, fallback, not_offered
from values_host.provider import Answer, NotFound, Provider, ProviderError, Usage
from values_host.settings import Settings

Settle = Callable[[Usage | None], None]
Gate = Callable[[Pane], Settle]

# Why a pane stopped, in a word, for the log. The reason the pane shows can hold the provider's
# own words, and the log keeps none of those.
STOPPED_BEFORE = "stopped-before"
DEADLINE = "deadline"
TOOL_CALLS = "tool-calls"
TOO_LARGE = "too-large"
SPENDING = "spending"
PROVIDER = "provider"
FAULT = "fault"

FAULT_REASON = "This pane stopped because of a fault in the service. The service's log records where it happened."
CUT_OFF = "This pane's last answer was cut off before it was complete, when the page that asked for it stopped waiting."


class Refused(Exception):
    """The spending gate does not let a request be sent. Its text says why, for the pane."""


def open_gate(pane: Pane) -> Settle:
    """A gate with no limit on spending: every request may be sent."""
    return _settled


def _settled(usage: Usage | None) -> None:
    pass


@dataclass(frozen=True)
class Outcome:
    """How a turn ended in one pane: with a reply, or stopped with the reason and its cause.
    Notices are what else the pane says, such as a declared model that failed to load. `usage`
    holds what each request of the turn used, as the provider reported it, and `counted` the
    size of each of those requests by the host's count, in characters. `tool_uses` holds each
    tool call the turn made, with what went back to the model. `fault` says where a fault in the
    host stopped the pane."""

    index: int
    reply: Reply | None = None
    stopped: str | None = None
    cause: str | None = None
    notices: tuple[str, ...] = ()
    usage: tuple[Usage, ...] = ()
    counted: tuple[int, ...] = ()
    tool_uses: tuple[ToolUse, ...] = ()
    fault: str | None = None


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
        return Outcome(index, stopped=pane.stopped, cause=STOPPED_BEFORE)
    pane.add_user_message(text)
    notices: list[str] = []
    usage: list[Usage] = []
    counted: list[int] = []
    uses: list[ToolUse] = []
    try:
        async with asyncio.timeout_at(deadline):
            if pane.tools is not None:
                await pane.tools.connect()
            while True:
                try:
                    answer, size = await _request(pane, provider, gate)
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
                counted.append(size)
                if not answer.reply.tool_calls:
                    break
                pane.add_reply(answer.reply)
                for call in answer.reply.tool_calls:
                    if len(uses) == settings.tool_calls_per_turn:
                        reason = (
                            f"The model asked for more than {settings.tool_calls_per_turn} tool calls, "
                            "the most a pane may make in one turn."
                        )
                        return _stop(index, pane, reason, TOOL_CALLS, notices, usage, counted, uses)
                    use = await _call(pane, call)
                    uses.append(use)
                    pane.add_tool_result(call.id, use.result)
    except TimeoutError:
        reason = f"This turn reached its limit of {settings.turn_deadline:g} seconds before this pane finished."
        return _stop(index, pane, reason, DEADLINE, notices, usage, counted, uses)
    except TooLarge as error:
        return _stop(index, pane, str(error), TOO_LARGE, notices, usage, counted, uses)
    except Refused as error:
        return _stop(index, pane, str(error), SPENDING, notices, usage, counted, uses)
    except ProviderError as error:
        return _stop(index, pane, str(error), PROVIDER, notices, usage, counted, uses)
    except asyncio.CancelledError:
        # The turn was ended from outside before this pane was done, and the pane now lacks a
        # reply the other panes may have.
        pane.stopped = CUT_OFF
        raise
    except Exception as error:
        # The last resort: a fault in the host ends this pane and no other.
        return _stop(index, pane, FAULT_REASON, FAULT, notices, usage, counted, uses, fault=_fault(error))
    pane.add_reply(answer.reply)
    if answer.finish == "length":
        notices.append(f"The reply reached this pane's limit of {pane.reply_limit:,} tokens, and may be cut short.")
    return Outcome(
        index,
        reply=answer.reply,
        notices=tuple(notices),
        usage=tuple(usage),
        counted=tuple(counted),
        tool_uses=tuple(uses),
    )


async def _call(pane: Pane, call: ToolCall) -> ToolUse:
    """One tool call. In a pane without tools, the call fails as a call to a tool not offered."""
    if pane.tools is None:
        return not_offered(call)
    return await pane.tools.call(call)


async def _request(pane: Pane, provider: Provider, gate: Gate) -> tuple[Answer, int]:
    """One model request, and its size by the host's count. It is built, and so checked against
    the window, before the gate is asked, and the gate is told how it ended however it ends."""
    body = pane.request()
    size = pane.size()
    settle = gate(pane)
    usage = None
    try:
        pane.last_request = body
        answer = await provider.complete(body)
        usage = answer.usage
        return answer, size
    finally:
        settle(usage)


def _stop(
    index: int,
    pane: Pane,
    reason: str,
    cause: str,
    notices: list[str],
    usage: list[Usage],
    counted: list[int],
    uses: list[ToolUse],
    fault: str | None = None,
) -> Outcome:
    pane.stopped = reason
    return Outcome(
        index,
        stopped=reason,
        cause=cause,
        notices=tuple(notices),
        usage=tuple(usage),
        counted=tuple(counted),
        tool_uses=tuple(uses),
        fault=fault,
    )


def _fault(error: Exception) -> str:
    """The type of an unexpected error and the place it was raised, but not its text."""
    frames = traceback.extract_tb(error.__traceback__)
    where = f" at {frames[-1].filename}:{frames[-1].lineno}" if frames else ""
    return f"{type(error).__name__}{where}"
