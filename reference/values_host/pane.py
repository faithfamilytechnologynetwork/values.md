"""A pane: one conversation with one model, and exactly what it puts in front of that model.

There are three kinds. A plain pane has no system prompt, no tools and no reminder. A package
pane runs the host's own model with the wrapper and reinjection (mode A). A declared-model pane
runs a package's fine-tuned model without the prompt (mode C). A declared model that fails to
load is replaced by its package in mode A.

The host has no tokenizer for the model, so it counts as the standard allows: four characters
to a token. A reminder is due when the characters added since the value system's text was last
placed reach four times the interval. The same count decides whether a request fits."""

from __future__ import annotations

import enum
import json
from dataclasses import dataclass, field
from typing import Protocol

from values_host.collection import DeclaredModel, Package
from values_host.settings import Settings

CHARACTERS_PER_TOKEN = 4


class Kind(enum.Enum):
    PLAIN = "plain"
    PACKAGE = "package"  # mode A
    DECLARED = "declared"  # mode C


class TooLarge(Exception):
    """The request, with room for a reply, would not fit the pane's window."""


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: str


@dataclass(frozen=True)
class ToolUse:
    """A tool call the model made, and the text that went back to it as the call's result. A
    failed call's result says that it failed and why."""

    call: ToolCall
    result: str
    failed: bool = False
    # The tool server that answered, when a server was asked.
    server: str | None = None


def not_offered(call: ToolCall) -> ToolUse:
    """A call to a tool the pane does not offer, which fails."""
    return ToolUse(call, f"The call failed: no tool named {call.name!r} is offered.", failed=True)


class Tools(Protocol):
    """The tools a pane offers the model. `connect` is awaited at the start of each of the pane's
    turns, and only the first connects anything. `definitions` is read for each request, so a
    tool whose server is no longer connected is no longer offered."""

    async def connect(self) -> None: ...

    @property
    def definitions(self) -> list[dict]: ...

    async def call(self, call: ToolCall) -> ToolUse: ...


@dataclass(frozen=True)
class Reply:
    """What the model sent back. Its reasoning is read from the provider but never kept."""

    content: str | None
    tool_calls: tuple[ToolCall, ...] = ()
    reasoning: str | None = None


@dataclass
class Pane:
    kind: Kind
    model: str
    window: int
    reply_limit: int
    package: Package | None = None
    declared: DeclaredModel | None = None
    tools: Tools | None = None
    messages: list[dict] = field(default_factory=list)
    # Characters added since the value system's text was last placed. Kept in mode A only.
    counted: int = 0
    # Set by a turn. Exactly what the model was last sent; why the pane stopped, once it has, in
    # plain words; and the declared model this pane replaced because it failed to load.
    last_request: dict | None = None
    stopped: str | None = None
    failed_to_load: DeclaredModel | None = None

    @property
    def system_prompt(self) -> str | None:
        return self.package.wrapper if self.kind is Kind.PACKAGE else None

    @property
    def generation(self) -> dict:
        """The generation settings, the same in every pane. Anything else is the provider's
        default."""
        return {"max_tokens": self.reply_limit}

    def add_user_message(self, text: str) -> None:
        """A user message is the boundary where a reminder may be placed. The count is read
        before the message's own text is counted."""
        if self.kind is Kind.PACKAGE and self.counted >= CHARACTERS_PER_TOKEN * self.package.interval:
            content: str | list[dict] = [
                {"type": "text", "text": self.package.reminder},
                {"type": "text", "text": text},
            ]
            self.counted = 0
        else:
            content = text
        self.messages.append({"role": "user", "content": content})
        self._count(len(text))

    def add_reply(self, reply: Reply) -> None:
        """Keeps the reply's text and tool calls. Its reasoning is dropped here, so it is never
        sent back and never counted."""
        message: dict = {"role": "assistant", "content": reply.content}
        if reply.tool_calls:
            message["tool_calls"] = [
                {"id": call.id, "type": "function", "function": {"name": call.name, "arguments": call.arguments}}
                for call in reply.tool_calls
            ]
        self.messages.append(message)
        self._count(characters(message))

    def add_tool_result(self, call_id: str, text: str) -> None:
        """A tool result is counted, but it is not a boundary: no reminder is placed after it."""
        message = {"role": "tool", "tool_call_id": call_id, "content": text}
        self.messages.append(message)
        self._count(characters(message))

    def request(self) -> dict:
        """The request for the model's next reply. It is refused, before anything is sent, if it
        would not fit the window with room for a reply. Nothing earlier is dropped to make it
        fit."""
        needed = self.size() + CHARACTERS_PER_TOKEN * self.reply_limit
        if needed > CHARACTERS_PER_TOKEN * self.window:
            raise TooLarge(
                f"The conversation has reached this pane's limit of {self.window:,} tokens, "
                f"with room for a reply of {self.reply_limit:,}."
            )
        system = [] if self.system_prompt is None else [{"role": "system", "content": self.system_prompt}]
        body = {"model": self.model, "messages": system + self.messages, **self.generation}
        definitions = self.definitions
        if definitions:
            body["tools"] = definitions
        return body

    @property
    def definitions(self) -> list[dict]:
        """The definitions of the tools offered now: none in a pane without tools."""
        return [] if self.tools is None else self.tools.definitions

    def size(self) -> int:
        """The characters in everything a request sends: the system prompt, the definitions of
        tools, every message, and tool calls and results."""
        total = len(self.system_prompt or "") + sum(characters(message) for message in self.messages)
        definitions = self.definitions
        if definitions:
            total += len(json.dumps(definitions, ensure_ascii=False))
        return total

    def _count(self, characters: int) -> None:
        if self.kind is Kind.PACKAGE:
            self.counted += characters


def characters(message: dict) -> int:
    """The characters of text a message sends: its content, reminder included, its tool calls,
    and the id of the call a tool result answers. A request's size is the sum of these, and the
    count for reinjection adds them for the model's replies and for tool results."""
    content = message["content"]
    if isinstance(content, list):
        total = sum(len(block["text"]) for block in content)
    else:
        total = len(content or "")
    for call in message.get("tool_calls", []):
        total += len(call["id"]) + len(call["function"]["name"]) + len(call["function"]["arguments"])
    return total + len(message.get("tool_call_id", ""))


def plain(settings: Settings) -> Pane:
    return Pane(Kind.PLAIN, settings.model, settings.context_window, settings.reply_limit)


def with_package(package: Package, settings: Settings) -> Pane:
    """The package on the host's own model, with the wrapper and reinjection (mode A)."""
    return Pane(Kind.PACKAGE, settings.model, settings.context_window, settings.reply_limit, package=package)


def declared_model(package: Package, declared: DeclaredModel, settings: Settings) -> Pane:
    """The package's declared model without the prompt (mode C). Its window is the smaller of
    the setting and the model's declared window, so no package can make a request larger."""
    if declared not in package.offered_models:
        raise ValueError(f"{declared.address} is not a model {package.name} offers")
    window = settings.context_window
    if declared.context_window is not None:
        window = min(window, declared.context_window)
    return Pane(Kind.DECLARED, declared.address, window, settings.reply_limit, package=package, declared=declared)


def fallback(failed: Pane, settings: Settings) -> Pane:
    """What a declared-model pane goes on as when its model fails to load: its package on the
    host's own model, with the wrapper and reinjection (mode A). The conversation so far is
    placed again as mode A places it, so a reminder is where it would have been. Its tools stay
    connected."""
    if failed.kind is not Kind.DECLARED:
        raise ValueError(f"only a declared model falls back to mode A, not a {failed.kind.value} pane")
    replacement = with_package(failed.package, settings)
    replacement.failed_to_load = failed.declared
    replacement.tools = failed.tools
    for message in failed.messages:
        if message["role"] == "user":
            replacement.add_user_message(message["content"])
        elif message["role"] == "assistant":
            calls = tuple(
                ToolCall(call["id"], call["function"]["name"], call["function"]["arguments"])
                for call in message.get("tool_calls", [])
            )
            replacement.add_reply(Reply(message["content"], calls))
        else:
            replacement.add_tool_result(message["tool_call_id"], message["content"])
    return replacement
