"""A package's tool servers, connected in a pane's first turn and offered to the model.

The host connects each remote server the package declares, `http` (also when no `type` is
given) and `sse`, through the MCP SDK, over the client `netguard` builds. It starts no local
server. It offers a server no capabilities, so anything a server asks of the host is declined.

Nothing is connected when a pane is set up, because setting up panes costs a visitor nothing
and would otherwise open connections to somebody else's server without limit. The servers are
connected once, when the pane's first turn has been admitted, and stay connected for the
conversation. A turn given up while they connect does not end until they are closed.

Connecting a server and listing its tools has the connect deadline, and each call the call
deadline. A server that cannot be connected, or whose connection drops, is not connected, and
its tools are not offered. A call that fails is reported to the model as failed, with why.

Two servers of one package may offer a tool of the same name. The model is offered the tool of
the server declared first, and the other is not offered.

The service makes at most the set number of calls a day to any one server, counted by its
address in the ledger. A call is counted when it is sent. Once a server has had the day's
calls, its tools are not offered for the rest of the day, and a call to one is not made."""

from __future__ import annotations

import asyncio
import contextlib
import json
from dataclasses import dataclass
from importlib.metadata import version
from typing import Protocol

import httpx2
import mcp_types
from mcp.client.session import ClientSession
from mcp.client.sse import sse_client
from mcp.client.streamable_http import streamable_http_client

from values_host import netguard
from values_host.collection import DeclaredServer, Package
from values_host.pane import ToolCall, ToolUse, not_offered
from values_host.settings import Settings

CLIENT_INFO = mcp_types.Implementation(name="values-host", version=version("values-host"))

CLOSED = "its connection was closed."


class Quota(Protocol):
    """The day's calls to each tool server, by its address. The ledger keeps them."""

    def take_tool_call(self, server: str) -> bool: ...

    def tool_calls_spent(self, server: str) -> bool: ...


@dataclass(frozen=True)
class Status:
    """Whether a declared server is connected now, and if it could not be or no longer is, why
    not, in plain words. Before the pane's first turn a remote server is not connected and has no
    reason. A server that has had the day's calls is `spent`, and is not used until the next
    day."""

    server: DeclaredServer
    connected: bool
    reason: str | None = None
    spent: bool = False

    @property
    def line(self) -> str:
        """What the pane says about this server, in one plain line."""
        server = self.server
        if not server.remote:
            return f"The local tool server {server.name} was not started: this host starts no local server."
        if self.spent:
            return f"The tool server {server.name}, at {server.url}, is not available for the rest of today: {self.reason}"
        if self.reason is not None:
            return f"The tool server {server.name}, at {server.url}, is not connected: {self.reason}"
        return f"Questions in this pane may be sent to the tool server {server.name}, at {server.url}."


class Toolbox:
    """The tools of one package. Making one connects nothing: `connect` does, and `aclose`
    closes what it connected, when the conversation ends."""

    def __init__(
        self, package: Package, settings: Settings, backend: netguard.Backend | None = None, *, quota: Quota
    ) -> None:
        backend = backend or netguard.Backend()
        self._servers = package.servers
        self._connections = [_Connection(server, settings, backend) for server in package.servers if server.remote]
        self._settings = settings
        self._quota = quota
        self._asked = False

    async def connect(self) -> None:
        """Connects every remote server the package declares, all at once, each within the
        connect deadline. A server that cannot be connected is shown as such, and the others are
        used. Only the first call connects anything.

        Given up part way, as when the visitor leaves, it returns only once every connection it
        opened is closed, so whoever waits for it knows that none is left open."""
        if self._asked:
            return
        self._asked = True
        try:
            await asyncio.gather(*(connection.open() for connection in self._connections))
        except BaseException:
            await self.aclose()
            raise

    @property
    def statuses(self) -> list[Status]:
        """Every server the package declares, in its order, as it stands now. A local server is
        never connected."""
        connections = {connection.server.name: connection for connection in self._connections}
        return [self._status(connections[server.name]) if server.remote else Status(server, False) for server in self._servers]

    def _status(self, connection: _Connection) -> Status:
        status = connection.status
        if status.reason is None and self._quota.tool_calls_spent(connection.server.url):
            return Status(connection.server, status.connected, _spent(self._settings), spent=True)
        return status

    @property
    def lines(self) -> list[str]:
        return [status.line for status in self.statuses]

    @property
    def definitions(self) -> list[dict]:
        """The tools offered now: those of each connected server that has not had the day's
        calls."""
        return [
            _definition(tool)
            for tool, connection in self._offered().values()
            if not self._quota.tool_calls_spent(connection.server.url)
        ]

    def _offered(self) -> dict[str, tuple[mcp_types.Tool, _Connection]]:
        """Each tool of a connected server, by name, with the connection that runs it."""
        offered: dict[str, tuple[mcp_types.Tool, _Connection]] = {}
        for connection in self._connections:
            if connection.connected:
                for tool in connection.tools:
                    offered.setdefault(tool.name, (tool, connection))
        return offered

    async def call(self, call: ToolCall) -> ToolUse:
        found = self._offered().get(call.name)
        if found is None:
            return not_offered(call)
        _, connection = found
        try:
            arguments = json.loads(call.arguments) if call.arguments.strip() else {}
        except ValueError:
            arguments = None
        if not isinstance(arguments, dict):
            return _failed(call, connection, "its arguments are not a JSON object.")
        return await connection.call(call, arguments, self._quota)

    async def aclose(self) -> None:
        await asyncio.gather(*(connection.close() for connection in self._connections))


class _Connection:
    """One server's connection. The SDK's contexts must be entered and left in one task, so a
    task of its own holds them open until the connection is closed or drops."""

    def __init__(self, server: DeclaredServer, settings: Settings, backend: netguard.Backend) -> None:
        self.server = server
        self.tools: list[mcp_types.Tool] = []
        self._settings = settings
        self._backend = backend
        self._session: ClientSession | None = None
        self._reason: str | None = None
        self._ready = asyncio.Event()
        self._closing = asyncio.Event()
        self._task: asyncio.Task | None = None

    @property
    def connected(self) -> bool:
        return self._session is not None

    @property
    def status(self) -> Status:
        return Status(self.server, self.connected, None if self.connected else self._reason)

    async def open(self) -> None:
        self._task = asyncio.create_task(self._hold())
        await self._ready.wait()

    async def close(self) -> None:
        """Closes the connection, or one still being made as soon as it is made, and returns when
        it is closed."""
        self._closing.set()
        if self._task is not None and not self._task.done():
            # Closing a session tells the server; a server that does not answer is not waited for:
            # past the deadline the task is cancelled, which closes the connection all the same.
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._task, self._settings.tool_connect_deadline)

    async def call(self, call: ToolCall, arguments: dict, quota: Quota) -> ToolUse:
        session = self._session
        if session is None:
            return _failed(call, self, "its server is no longer connected.")
        if not quota.take_tool_call(self.server.url):
            return ToolUse(call, f"The call was not made: {_spent(self._settings)}", failed=True, server=self.server.name)
        deadline = self._settings.tool_call_deadline
        try:
            async with asyncio.timeout(deadline):
                result = await session.call_tool(call.name, arguments)
        except TimeoutError:
            return _failed(call, self, f"the tool did not answer within {deadline:g} seconds.")
        except Exception as error:
            # Whatever the SDK raises for this call, the call has failed, and the model is told.
            return _failed(call, self, f"{_describe(error)}.")
        text = result_text(result)
        if result.is_error:
            return ToolUse(call, f"The tool reported an error: {text}", failed=True, server=self.server.name)
        return ToolUse(call, text, server=self.server.name)

    async def _hold(self) -> None:
        deadline = self._settings.tool_connect_deadline
        try:
            async with contextlib.AsyncExitStack() as stack:
                try:
                    async with asyncio.timeout(deadline):
                        session = await self._session_on(stack)
                        await session.initialize()
                        self.tools = await _list_tools(session)
                except TimeoutError:
                    raise _NotConnected(f"it did not connect and list its tools within {deadline:g} seconds.") from None
                self._session = session
                self._ready.set()
                await self._closing.wait()
        except Exception as error:
            self._reason = _reason(error, connected=self._session is not None)
        finally:
            self._session = None
            if self._reason is None:
                self._reason = CLOSED
            self._ready.set()

    async def _session_on(self, stack: contextlib.AsyncExitStack) -> ClientSession:
        """A session with the server, over the transport its type names, and no capabilities."""
        if self.server.type == "sse":
            streams = await stack.enter_async_context(
                sse_client(self.server.url, httpx_client_factory=lambda **_: netguard.client(self._backend))
            )
        else:
            client = await stack.enter_async_context(netguard.client(self._backend))
            streams = await stack.enter_async_context(streamable_http_client(self.server.url, http_client=client))
        return await stack.enter_async_context(ClientSession(streams[0], streams[1], client_info=CLIENT_INFO))


class _NotConnected(Exception):
    pass


async def _list_tools(session: ClientSession) -> list[mcp_types.Tool]:
    """Every tool the server lists, page by page."""
    tools: list[mcp_types.Tool] = []
    cursor = None
    while True:
        params = None if cursor is None else mcp_types.PaginatedRequestParams(cursor=cursor)
        page = await session.list_tools(params=params)
        tools.extend(page.tools)
        cursor = page.next_cursor
        if cursor is None:
            return tools


def _definition(tool: mcp_types.Tool) -> dict:
    """A tool as the model is offered it: its name, its description and its input schema, as the
    server gave them."""
    function: dict = {"name": tool.name}
    if tool.description is not None:
        function["description"] = tool.description
    function["parameters"] = tool.input_schema
    return {"type": "function", "function": function}


def result_text(result: mcp_types.CallToolResult) -> str:
    """The text that goes back to the model as a call's result, one line or more for each block.

    The chat endpoint takes only text as a tool result. So a text block, a resource embedded as
    text, and a link to a resource, by its name and address, are passed on. An image, audio and
    a resource embedded as binary data cannot be sent as text: each is named, with its media
    type, and not passed on. Structured content is passed on as JSON when no block is text, since
    a server is asked to repeat it in a text block for a client that reads only text."""
    parts = []
    for block in result.content:
        if isinstance(block, mcp_types.TextContent):
            parts.append(block.text)
        elif isinstance(block, mcp_types.EmbeddedResource) and isinstance(block.resource, mcp_types.TextResourceContents):
            parts.append(block.resource.text)
        elif isinstance(block, mcp_types.ResourceLink):
            parts.append(f"[A link to the resource {block.name}, which this host does not open: {block.uri}]")
        else:
            parts.append(f"[The tool sent {_kind(block)}, which this host cannot pass on as text.]")
    texts = any(isinstance(block, mcp_types.TextContent) for block in result.content)
    if result.structured_content is not None and not texts:
        parts.append(json.dumps(result.structured_content, ensure_ascii=False))
    return "\n".join(parts)


def _kind(block: mcp_types.ImageContent | mcp_types.AudioContent | mcp_types.EmbeddedResource) -> str:
    if isinstance(block, mcp_types.ImageContent):
        return f"an image ({block.mime_type})"
    if isinstance(block, mcp_types.AudioContent):
        return f"audio ({block.mime_type})"
    return f"a resource of binary data ({block.resource.mime_type or 'of no stated type'})"


def _spent(settings: Settings) -> str:
    """Why a server is not used for the rest of the day."""
    return (
        f"this service makes at most {settings.tool_calls_per_day:,} calls a day to one tool server, "
        "and has made them to this one today. It is available again after midnight UTC."
    )


def _failed(call: ToolCall, connection: _Connection, why: str) -> ToolUse:
    return ToolUse(call, f"The call failed: {why}", failed=True, server=connection.server.name)


def _reason(error: BaseException, connected: bool) -> str:
    """Why a server is not connected, in plain words."""
    cause = _innermost(error)
    if isinstance(cause, (_NotConnected, netguard.Refused)):
        why = str(cause)
    elif isinstance(cause, (httpx2.TransportError, OSError)):
        why = f"it could not be reached ({type(cause).__name__})."
    else:
        why = f"{_describe(cause)}."
    return f"the connection dropped: {why}" if connected else why


def _innermost(error: BaseException) -> BaseException:
    """The first error inside the groups the SDK's task groups wrap errors in."""
    while isinstance(error, BaseExceptionGroup):
        error = error.exceptions[0]
    return error


def _describe(error: BaseException) -> str:
    cause = _innermost(error)
    text = str(cause)
    return f"{type(cause).__name__}: {text}" if text else type(cause).__name__
