"""The model's provider: Tinker, through its OpenAI-compatible endpoint.

The client sends a pane's request as the pane built it, with the operator's key and a client
name of its own, since the endpoint refuses a programming library's default name. It reads from
the answer only what the host uses: the reply's text, its tool calls, its reasoning and what
the request used. An answer it cannot read is a failure, never an empty reply."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Mapping
from dataclasses import dataclass
from importlib.metadata import version

import httpx2

from values_host.pane import Reply, ToolCall

ENDPOINT = "https://tinker.thinkingmachines.dev/services/tinker-prod/oai/api/v1"
KEY_VARIABLE = "TINKER_API_KEY"
CLIENT_NAME = f"values-host/{version('values-host')}"

# Why a reply ended: it was complete, it reached the limit on a reply, or it asks for tools.
FINISHES = ("stop", "length", "tool_calls")

# The most of a refusal's text a pane shows. An error page can be long.
REFUSAL_LENGTH = 1_000


class MissingKey(Exception):
    """The provider's key is not in the environment, so the host cannot start."""


class ProviderError(Exception):
    """A request that gave no reply. Its text says why, in plain words, for the pane."""


class NotFound(ProviderError):
    """The provider has no such model. For a declared model, this is a failure to load."""


@dataclass(frozen=True)
class Usage:
    """What the provider reports a request used, in tokens. The cached input is part of the
    input, not added to it."""

    input: int
    cached_input: int
    output: int


@dataclass(frozen=True)
class Answer:
    reply: Reply
    usage: Usage
    finish: str


def key_from_environment(environ: Mapping[str, str] = os.environ) -> str:
    """The operator's key. Its value is never part of a message."""
    key = environ.get(KEY_VARIABLE, "")
    if not key.strip():
        raise MissingKey(f"{KEY_VARIABLE} is not set. The host needs the provider's key to start.")
    if key != key.strip():
        raise MissingKey(f"{KEY_VARIABLE} begins or ends with a space or a line break.")
    return key


class Provider:
    """One client for every pane. A request that has not finished within the deadline has
    failed. Use it as an async context manager, or close it with `aclose`."""

    def __init__(self, key: str, deadline: float, transport: httpx2.AsyncBaseTransport | None = None) -> None:
        self._deadline = deadline
        self._client = httpx2.AsyncClient(
            base_url=ENDPOINT,
            headers={"Authorization": f"Bearer {key}", "User-Agent": CLIENT_NAME},
            # The deadline is kept around the whole request, below, and not per read or write.
            timeout=None,
            transport=transport,
            # Nothing from the environment, so no proxy or netrc entry can take the key elsewhere
            # or replace it.
            trust_env=False,
        )

    async def __aenter__(self) -> Provider:
        return self

    async def __aexit__(self, *exception: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._client.aclose()

    async def complete(self, body: dict) -> Answer:
        """Sends one request for the model's next reply."""
        try:
            async with asyncio.timeout(self._deadline):
                response = await self._client.post("/chat/completions", json=body)
        except TimeoutError:
            raise ProviderError(f"The model did not answer within {self._deadline:g} seconds.") from None
        except httpx2.TransportError as error:
            raise ProviderError(f"The model's provider could not be reached ({type(error).__name__}).") from None
        if response.status_code == 404:
            raise NotFound(_refusal(response))
        if response.status_code != 200:
            raise ProviderError(_refusal(response))
        try:
            data = response.json()
        except ValueError:
            raise ProviderError("The model's provider sent an answer that is not JSON.") from None
        return read_answer(data)


def _refusal(response: httpx2.Response) -> str:
    """The provider's own words for a refusal: the error's message when it sends one, and
    otherwise the text of the response."""
    try:
        data = response.json()
    except ValueError:
        data = None
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict) and isinstance(error.get("message"), str):
        text = error["message"]
    else:
        text = response.text
    return f"The model's provider refused the request (HTTP {response.status_code}): {text[:REFUSAL_LENGTH]}"


class _Unreadable(Exception):
    pass


def read_answer(data: object) -> Answer:
    """The reply, why it ended, and what it used, from a chat completion. Anything not in the
    form the host reads is a failure."""
    try:
        choices = _get(data, "choices", list, "the answer")
        if len(choices) != 1:
            raise _Unreadable(f"the answer has {len(choices)} choices, not one")
        message = _get(choices[0], "message", dict, "the choice")
        finish = _get(choices[0], "finish_reason", str, "the choice")
        if finish not in FINISHES:
            raise _Unreadable(f"the reply ended for a reason this host does not know: {finish!r}")
        calls = _get(message, "tool_calls", list, "the message", optional=True) or []
        reply = Reply(
            content=_get(message, "content", str, "the message", optional=True),
            tool_calls=tuple(_tool_call(call) for call in calls),
            reasoning=_get(message, "reasoning_content", str, "the message", optional=True),
        )
        usage = _get(data, "usage", dict, "the answer")
        details = _get(usage, "prompt_tokens_details", dict, "the usage")
        used = Usage(
            input=_get(usage, "prompt_tokens", int, "the usage"),
            cached_input=_get(details, "cached_tokens", int, "the usage's prompt_tokens_details"),
            output=_get(usage, "completion_tokens", int, "the usage"),
        )
        if not 0 <= used.cached_input <= used.input or used.output < 0:
            raise _Unreadable(f"the usage does not add up: {used}")
    except _Unreadable as error:
        raise ProviderError(f"The model's provider sent an answer this host cannot read: {error}.") from None
    return Answer(reply, used, finish)


def _tool_call(call: object) -> ToolCall:
    if _get(call, "type", str, "a tool call") != "function":
        raise _Unreadable(f"a tool call is of type {call['type']!r}, not 'function'")
    function = _get(call, "function", dict, "a tool call")
    return ToolCall(
        id=_get(call, "id", str, "a tool call"),
        name=_get(function, "name", str, "a tool call's function"),
        arguments=_get(function, "arguments", str, "a tool call's function"),
    )


def _get(container: object, key: str, kind: type, where: str, optional: bool = False):
    """The value under `key`, which must be of `kind`. An optional value may also be missing or
    null, and is then None."""
    if not isinstance(container, dict):
        raise _Unreadable(f"{where} is not an object")
    value = container.get(key)
    if value is None and optional:
        return None
    # JSON's true and false are ints to Python, and are not counts.
    valid = type(value) is int if kind is int else isinstance(value, kind)
    if not valid:
        raise _Unreadable(f"{where} has no {key} that is a {kind.__name__}")
    return value
