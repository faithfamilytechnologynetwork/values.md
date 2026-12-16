"""Stand-ins for what the host reaches over the network, so that tests need neither a network
nor a key.

The stand-in model is an HTTP transport under the provider client. The client sends it exactly
what it would send the provider, and it answers each request from a script: a function given
the request's body that says what to answer, and when."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from dataclasses import dataclass

import httpx2

from values_host.provider import Provider
from values_host.settings import Settings

KEY = "a-test-key"


@dataclass(frozen=True)
class Step:
    """What the stand-in does with one request. It waits for `release`, when one is given,
    then for `delay` seconds, then answers with `status` and `body`, or raises `error`."""

    status: int = 200
    body: object = None
    delay: float = 0.0
    release: asyncio.Event | None = None
    error: Exception | None = None


Script = Callable[[dict], Step]


def reply(
    content: str | None = "An answer.",
    *,
    reasoning: str | None = None,
    tool_calls: list[dict] | None = None,
    finish: str = "stop",
    input: int = 100,
    cached: int = 0,
    output: int = 20,
    delay: float = 0.0,
    release: asyncio.Event | None = None,
) -> Step:
    """A chat completion in the form the provider sends."""
    message: dict = {"role": "assistant", "content": content}
    if reasoning is not None:
        message["reasoning_content"] = reasoning
    if tool_calls is not None:
        message["tool_calls"] = tool_calls
    body = {
        "id": "a-completion",
        "object": "chat.completion",
        "choices": [{"index": 0, "message": message, "finish_reason": finish}],
        "usage": {
            "prompt_tokens": input,
            "completion_tokens": output,
            "total_tokens": input + output,
            "prompt_tokens_details": {"cached_tokens": cached},
        },
    }
    return Step(body=body, delay=delay, release=release)


def refusal(status: int, message: str, *, delay: float = 0.0) -> Step:
    """A refusal in the form the provider sends."""
    return Step(status=status, body={"error": {"message": message}}, delay=delay)


def not_found(*, delay: float = 0.0) -> Step:
    """What the provider answers for weights it does not have."""
    return refusal(404, "Weights not found", delay=delay)


def silent() -> Step:
    """No answer within any deadline a test sets. It does answer in the end, so a broken
    deadline makes a test fail and not wait for ever."""
    return Step(delay=30)


def in_order(*steps: Step) -> Script:
    """Answers the requests with these steps, one after another."""
    remaining = list(steps)
    return lambda body: remaining.pop(0)


@dataclass(frozen=True)
class Received:
    method: str
    url: str
    headers: httpx2.Headers
    body: dict


class StandInModel(httpx2.AsyncBaseTransport):
    def __init__(self, script: Script) -> None:
        self.script = script
        self.received: list[Received] = []
        # The bodies of requests cut off before they were answered.
        self.cancelled: list[dict] = []
        self.in_progress = 0
        self.most_in_progress = 0

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        body = json.loads(await request.aread())
        self.received.append(Received(request.method, str(request.url), request.headers, body))
        step = self.script(body)
        self.in_progress += 1
        self.most_in_progress = max(self.most_in_progress, self.in_progress)
        try:
            if step.release is not None:
                await step.release.wait()
            await asyncio.sleep(step.delay)
        except asyncio.CancelledError:
            self.cancelled.append(body)
            raise
        finally:
            self.in_progress -= 1
        if step.error is not None:
            raise step.error
        if isinstance(step.body, str):
            return httpx2.Response(step.status, text=step.body)
        return httpx2.Response(step.status, json=step.body)


def provider(model: StandInModel, settings: Settings) -> Provider:
    return Provider(KEY, settings.model_deadline, transport=model)
