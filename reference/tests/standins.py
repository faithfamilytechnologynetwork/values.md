"""Stand-ins for what the host reaches over the network, so that tests need neither a network
nor a key: the model, and tool servers.

The stand-in model is an HTTP transport under the provider client. The client sends it exactly
what it would send the provider, and it answers each request from a script: a function given
the request's body that says what to answer, and when."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import tempfile
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass

import httpcore2
import httpx2
import mcp_types
import uvicorn
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from values_host import netguard, tools
from values_host.collection import Package
from values_host.pane import ToolCall, ToolUse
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


# Tool servers. A stand-in network answers the backend's lookups and connections: each name
# resolves to the addresses a test gives, and each address leads to a stand-in server or to
# nothing. A stand-in server is the MCP SDK's own server, run in this process on a local socket,
# so no network socket is opened. TLS is not started for real: the stand-in connection records
# the name it was asked to start TLS with, and goes on in plain HTTP.

PUBLIC_V4 = "93.184.216.34"
PUBLIC_V6 = "2606:2800:220:1:248:1893:25c8:1946"
PRIVATE_V4 = "10.0.0.7"
SERVER_NAME = "tools.example"


class Connection(httpcore2.AsyncNetworkStream):
    """A stand-in connection: to a stand-in server's local socket, or to nothing."""

    def __init__(self, network: Network, inner: httpcore2.AsyncNetworkStream | None) -> None:
        self._network = network
        self._inner = inner

    async def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        return await self._inner.read(max_bytes, timeout)

    async def write(self, buffer: bytes, timeout: float | None = None) -> None:
        await self._inner.write(buffer, timeout)

    async def aclose(self) -> None:
        if self._inner is not None:
            await self._inner.aclose()

    async def start_tls(self, ssl_context, server_hostname: str | None = None, timeout: float | None = None):
        self._network.tls.append(server_hostname)
        if self._inner is None:
            # Nothing is behind this connection, so the request goes no further than TLS.
            raise httpcore2.ConnectError("a stand-in connection with no server behind it")
        return self

    def get_extra_info(self, info: str):
        return None if self._inner is None else self._inner.get_extra_info(info)


class Network:
    """`names` gives, for each name, what each lookup of it answers, one after another; the last
    answer is repeated. `servers` gives the local socket each address leads to. An address with
    no server is connected to nothing, one in `unreachable` cannot be connected to, and those in
    `own` are this machine's."""

    def __init__(
        self,
        names: dict[str, list[list[str]]],
        servers: dict[str, str] | None = None,
        unreachable: tuple[str, ...] = (),
        own: tuple[str, ...] = (),
    ) -> None:
        self.names = {name: list(answers) for name, answers in names.items()}
        self.servers = servers or {}
        self.unreachable = unreachable
        self.own = own
        self.lookups: list[str] = []
        self.connected: list[tuple[str, int]] = []
        self.tls: list[str | None] = []

    async def lookup(self, name: str, port: int) -> list[str]:
        self.lookups.append(name)
        answers = self.names[name]
        return answers.pop(0) if len(answers) > 1 else answers[0]

    async def connect(self, address, port, timeout, local_address, socket_options) -> Connection:
        if address in self.unreachable:
            raise httpcore2.ConnectError(f"{address} cannot be reached")
        self.connected.append((address, port))
        path = self.servers.get(address)
        inner = None if path is None else await httpcore2.AnyIOBackend().connect_unix_socket(path)
        return Connection(self, inner)

    def backend(self) -> netguard.Backend:
        return netguard.Backend(self.lookup, self.connect, lambda address: address in self.own)


@dataclass
class ToolServer:
    """A stand-in tool server. `calls` holds the arguments of each call it received."""

    kind: str
    path: str
    calls: list[dict]

    @property
    def url(self) -> str:
        return f"https://{SERVER_NAME}/{'sse' if self.kind == 'sse' else 'mcp'}"


def _mcp_app(kind: str, calls: list[dict]):
    server = MCPServer("stand-in", log_level="WARNING")

    @server.tool()
    def look_up(question: str) -> str:
        """Looks a question up in the stand-in's sources."""
        calls.append({"tool": "look_up", "question": question})
        return f"The stand-in's sources say: {question}"

    @server.tool()
    async def wait() -> str:
        """Answers in the end, after any deadline a test sets."""
        calls.append({"tool": "wait"})
        await asyncio.sleep(30)
        return "Too late."

    @server.tool()
    def capabilities(ctx: Context) -> str:
        """The capabilities the client declared, and its name."""
        calls.append({"tool": "capabilities"})
        declared = ctx.session.client_capabilities
        client = ctx.session.client_params.client_info.name
        return json.dumps({"client": client, "capabilities": declared.model_dump(mode="json", exclude_none=True)})

    @server.tool()
    def picture() -> list:
        """Sends text and an image."""
        calls.append({"tool": "picture"})
        return [
            mcp_types.TextContent(type="text", text="A picture follows."),
            mcp_types.ImageContent(type="image", data="aW1hZ2U=", mime_type="image/png"),
        ]

    @server.tool()
    def fail() -> str:
        """Reports an error."""
        calls.append({"tool": "fail"})
        raise ValueError("the stand-in's sources are closed")

    # The stand-in is reached under a name of its own, not on localhost.
    security = TransportSecuritySettings(enable_dns_rebinding_protection=False)
    if kind == "sse":
        return server.sse_app(transport_security=security)
    return server.streamable_http_app(transport_security=security)


def network_for(*servers: ToolServer) -> Network:
    """A network on which the stand-in server's name leads to the first server given."""
    return Network({SERVER_NAME: [[PUBLIC_V4]]}, servers={PUBLIC_V4: servers[0].path} if servers else {})


def asking(*calls: tuple[str, str]) -> Step:
    """A reply that asks for these tool calls, each a name and its arguments."""
    return reply(
        None,
        tool_calls=[
            {"id": f"call-{number}", "type": "function", "function": {"name": name, "arguments": arguments}}
            for number, (name, arguments) in enumerate(calls, start=1)
        ],
        finish="tool_calls",
    )


def redirecting(location: str):
    """A server that answers every request with a redirect to `location`."""

    async def app(scope, receive, send) -> None:
        if scope["type"] == "lifespan":
            await _lifespan(receive, send)
            return
        await send({"type": "http.response.start", "status": 307, "headers": [(b"location", location.encode())]})
        await send({"type": "http.response.body", "body": b""})

    return app


def not_answering():
    """A server that accepts a connection and does not answer within any deadline a test sets."""

    async def app(scope, receive, send) -> None:
        if scope["type"] == "lifespan":
            await _lifespan(receive, send)
            return
        await asyncio.sleep(30)
        await send({"type": "http.response.start", "status": 503, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    return app


def held(release: asyncio.Event, arrived: asyncio.Event):
    """The stand-in's own server, which sets `arrived` at each request and answers none until
    `release` is set."""
    inner = _mcp_app("http", [])

    async def app(scope, receive, send) -> None:
        if scope["type"] == "http":
            arrived.set()
            await release.wait()
        await inner(scope, receive, send)

    return app


async def _lifespan(receive, send) -> None:
    while True:
        message = await receive()
        if message["type"] == "lifespan.startup":
            await send({"type": "lifespan.startup.complete"})
        elif message["type"] == "lifespan.shutdown":
            await send({"type": "lifespan.shutdown.complete"})
            return


@contextlib.asynccontextmanager
async def tool_server(kind: str = "http", app=None) -> AsyncIterator[ToolServer]:
    """A stand-in tool server of `kind`, `http` or `sse`, or one that runs `app` instead."""
    calls: list[dict] = []
    with tempfile.TemporaryDirectory() as directory:
        path = os.path.join(directory, "server")
        config = uvicorn.Config(app or _mcp_app(kind, calls), uds=path, log_config=None, log_level="warning")
        server = uvicorn.Server(config)
        task = asyncio.create_task(server.serve())
        try:
            while not server.started:
                if task.done():
                    task.result()
                await asyncio.sleep(0.01)
            yield ToolServer(kind, path, calls)
        finally:
            server.should_exit = True
            server.force_exit = True
            await task


async def connected(
    package: Package, settings: Settings, backend: netguard.Backend | None = None, *, quota: tools.Quota
) -> tools.Toolbox:
    """The package's tools with its servers connected, as a pane's first turn connects them."""
    toolbox = tools.Toolbox(package, settings, backend, quota=quota)
    await toolbox.connect()
    return toolbox


def holding() -> list[asyncio.Task]:
    """The tasks that hold a tool server's connection, made or still being made."""
    return [task for task in asyncio.all_tasks() if getattr(task.get_coro(), "__qualname__", None) == "_Connection._hold"]


class Uncounted:
    """A daily count of tool calls with no limit, for tests of tools and not of their count. It
    keeps the address of each server a call was counted for."""

    def __init__(self) -> None:
        self.taken: list[str] = []

    def take_tool_call(self, server: str) -> bool:
        self.taken.append(server)
        return True

    def tool_calls_spent(self, server: str) -> bool:
        return False


class FixedTools:
    """Tools whose definitions are given, and whose calls are answered from a script: a function
    given the call that says what goes back."""

    def __init__(self, definitions: list[dict], answer: Callable[[ToolCall], ToolUse] | None = None) -> None:
        self.definitions = definitions
        self.answer = answer or (lambda call: ToolUse(call, f"A result for {call.name}."))
        self.calls: list[ToolCall] = []

    async def connect(self) -> None:
        pass

    async def call(self, call: ToolCall) -> ToolUse:
        self.calls.append(call)
        return self.answer(call)
