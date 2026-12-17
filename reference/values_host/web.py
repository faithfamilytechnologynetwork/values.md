"""The web front: the page a visitor uses, and the requests it makes.

- `GET /` serves the page, with its one script and one stylesheet.
- `GET /api/offers` lists what can be put in a pane, each with what the standard requires a host
  to show before a value system is activated, and the folders that cannot be activated. It also
  gives the commit being served and the panes a visitor sees first.
- `POST /api/conversation` sets up the panes a visitor chose, named by the identifiers the
  offers give, as a new conversation. A pane is never named by a package, a model or a tool
  address, so a visitor can only choose among the offers.
- `POST /api/turn` sends one message to every pane. It answers as a stream of JSON lines: one for
  each pane as soon as it is done, then a last line.
- `GET /api/sent/{pane}` gives exactly what that pane's model was last sent.

A conversation is tied to its browser by a cookie that holds the process's own random start
token and the conversation's random identifier, and says nothing about the visitor. A cookie
whose token is not the current process's means the service has restarted since, and a cookie
with the current token and no conversation means the conversation was let go as idle. A request
reaches only the conversation its cookie names.

Every POST must carry an `Origin` that names the service's own host and port, exactly as the
browser addressed it in `Host`. The scheme is not compared, because on the hosting platform TLS
ends at the platform's proxy and the service cannot see which scheme the browser used; a page
on any other host is refused. Every response carries a content security policy that lets the
page load scripts, styles and fonts from the service alone and run nothing inline.

The visitor's address is read from the header named by `CLIENT_ADDRESS_HEADER` when that is
set, and otherwise from the connection. A request whose address cannot be read is refused.

The ledger and the limits are used on the event loop's thread only: every endpoint is a
coroutine. A dropped conversation's tools are closed on a task of their own, because closing a
connection can take up to the connect deadline, and no visitor's request waits for it."""

from __future__ import annotations

import asyncio
import contextlib
import ipaddress
import json
import secrets
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

import anyio
from starlette.applications import Starlette
from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Route
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from values_host import collection, netguard, pane, tools
from values_host.collection import DeclaredModel, DeclaredServer, Listing, Package
from values_host.ledger import Clock, Ledger, utc_now
from values_host.limits import (
    IN_PROGRESS,
    OFF,
    Admission,
    Busy,
    Full,
    Limits,
    LiveChatOff,
    Refusal,
    ServiceAllowance,
    TooLong,
    TurnInProgress,
    VisitorAllowance,
)
from values_host.log import Log
from values_host.pane import Kind, Pane
from values_host.provider import Provider
from values_host.settings import REPOSITORY, SettingError, Settings
from values_host.turn import Outcome

STATIC = Path(__file__).parent / "static"
PAGE = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
}

POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self'; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)

COOKIE = "conversation"
MOST_PANES = 5
# The panes a visitor sees first, after the plain pane: the examples the owner named, in mode A.
FIRST_PACKAGES = ("example-islam", "example-roman-catholic", "example-principled-pluralism")
PLAIN = "plain"
# The most a request's body may be. A message of the largest size allowed, written entirely in
# JSON's longest escapes, fits within it.
BODY_LIMIT = 65_536
# How often idle conversations are let go and the ledger's day is begun.
SWEEP_SECONDS = 60.0

NO_CONVERSATION = (
    "This browser has no conversation with the service. It may be refusing the service's cookie, "
    "which a conversation needs."
)
UPDATED = (
    "The service was updated, so the conversation you were having has ended. "
    "Send your message again to start a new one."
)
IDLE = (
    "This conversation had no activity for {minutes} minutes, so the service has let it go. "
    "Send your message again to start a new one."
)
CHANGING = "A message is still being answered in these panes. Change them when it is done."
OTHER_ORIGIN = "This request did not come from the service's own page, so it was refused."
NO_ADDRESS = "The service could not read your network address, which its limits need, so the request was refused."
TOO_LARGE = "The request is too large."
NOT_JSON = "The request is not in the form the service's page sends."
NOT_OFFERED = "A pane was chosen that this service does not offer."
EMPTY = "A message cannot be empty."
NOT_TEXT = "The message is not valid text."
NOTHING_INSTALLED = "Nothing is installed: this pane sends no system prompt and offers no tools."


class _Answer(Exception):
    """A request the service answers with an error: its status and what the page is told."""

    def __init__(self, status: int, message: str, **more: object) -> None:
        super().__init__(message)
        self.status = status
        self.body = {"message": message, **more}


# The status of each refusal by the limits.
_REFUSAL_STATUS = {
    LiveChatOff: 503,
    TooLong: 413,
    TurnInProgress: 409,
    VisitorAllowance: 429,
    ServiceAllowance: 429,
    Busy: 503,
    Full: 503,
}


def _refused(refusal: Refusal) -> _Answer:
    return _Answer(_REFUSAL_STATUS[type(refusal)], str(refusal))


@dataclass
class Conversation:
    """The panes of one window, and each pane's toolbox, by the pane's place. A pane that falls
    back keeps its place and its toolbox."""

    panes: list[Pane]
    toolboxes: list[tools.Toolbox | None] = field(default_factory=list)
    turning: bool = False

    async def aclose(self) -> None:
        await asyncio.gather(*(toolbox.aclose() for toolbox in self.toolboxes if toolbox is not None))


@dataclass(frozen=True)
class _Choice:
    kind: Kind
    package: Package | None = None
    declared: DeclaredModel | None = None


class _Web:
    def __init__(
        self,
        settings: Settings,
        *,
        ledger: Ledger,
        log: Log,
        provider: Provider,
        backend: netguard.Backend | None,
        clock: Clock,
        token: str,
        sweep_every: float,
    ) -> None:
        self.settings = settings
        self.ledger = ledger
        self.log = log
        self.provider = provider
        self.backend = backend
        self.token = token
        self.limits = Limits(settings, ledger, log, on_drop=self._drop, clock=clock)
        self._sweep_every = sweep_every
        self._closing: set[asyncio.Task] = set()
        self._page = {path: ((STATIC / name).read_bytes(), kind) for path, (name, kind) in PAGE.items()}

    # Start and stop.

    @contextlib.asynccontextmanager
    async def lifespan(self, app: Starlette) -> AsyncIterator[None]:
        """Before anything is served, the log gets each package's declared servers and models: the
        operator's record of what deploying the collection consents to."""
        self.log.startup(collection.read(self.settings))
        sweeper = asyncio.create_task(self._sweep())
        try:
            yield
        finally:
            sweeper.cancel()
            await asyncio.gather(sweeper, return_exceptions=True)
            self.limits.close_all()
            await asyncio.gather(*list(self._closing))
            await self.provider.aclose()

    async def _sweep(self) -> None:
        while True:
            await asyncio.sleep(self._sweep_every)
            self.limits.sweep()
            self.ledger.begin_today()

    def _drop(self, conversation: object) -> None:
        """Closes a dropped conversation's tools on a task of their own."""
        task = asyncio.get_running_loop().create_task(conversation.aclose())
        self._closing.add(task)
        task.add_done_callback(self._closing.discard)

    # The page.

    async def page(self, request: Request) -> Response:
        content, kind = self._page[request.url.path]
        return Response(content, media_type=kind)

    # What can be put in a pane.

    async def offers(self, request: Request) -> Response:
        listings = collection.read(self.settings)
        packages = {listing.folder: listing.package for listing in listings if listing.package is not None}
        offers: list[dict] = [self._plain_offer()]
        for folder, package in packages.items():
            offers.append(self._package_offer(folder, package))
            offers.extend(self._model_offer(folder, package, number) for number in range(1, len(package.offered_models) + 1))
        settings = self.settings
        return JSONResponse(
            {
                "offers": offers,
                "refused": [_refusal(listing) for listing in listings if listing.package is None],
                "first": [PLAIN] + [f"package/{folder}" for folder in FIRST_PACKAGES if folder in packages],
                "most_panes": MOST_PANES,
                "off": None if settings.live_chat else OFF,
                "idle_minutes": settings.idle_minutes,
                "operator": settings.operator,
                "repository": settings.repository_url,
                "commit": None
                if settings.commit is None
                else {"sha": settings.commit, "url": f"{settings.repository_url}/commit/{settings.commit}"},
            }
        )

    def _plain_offer(self) -> dict:
        return {"id": PLAIN, "kind": Kind.PLAIN.value, "name": "Plain model", "head": self._head(_Choice(Kind.PLAIN))}

    def _package_offer(self, folder: str, package: Package) -> dict:
        return {
            "id": f"package/{folder}",
            "kind": Kind.PACKAGE.value,
            "folder": folder,
            "name": package.name,
            "description": package.description,
            "steward": {"name": package.steward_name, "claim": package.steward_claim, "url": package.steward_url},
            "version": package.version,
            "source": self._source(package),
            "servers": [_server(server) for server in package.servers],
            "models": [
                {
                    "provider": model.provider,
                    "base": model.base,
                    "adapter": model.adapter,
                    "prompt": model.prompt,
                    "description": model.description,
                    "offered": model in package.offered_models,
                }
                for model in package.models
            ],
            "browser": None if self.settings.browser_url is None else f"{self.settings.browser_url.rstrip('/')}/values/{quote(folder)}/",
            "head": self._head(_Choice(Kind.PACKAGE, package)),
        }

    def _model_offer(self, folder: str, package: Package, number: int) -> dict:
        declared = package.offered_models[number - 1]
        return {
            "id": f"model/{folder}/{number}",
            "kind": Kind.DECLARED.value,
            "folder": folder,
            "name": f"{package.name}, fine-tuned model without the prompt",
            "address": declared.address,
            "gives_up": _gives_up(package, declared),
            "head": self._head(_Choice(Kind.DECLARED, package, declared)),
        }

    def _source(self, package: Package) -> dict:
        """The package's folder, and a link to it at the commit being served when one is set."""
        try:
            path = package.folder.resolve().relative_to(REPOSITORY).as_posix()
        except ValueError:
            return {"path": package.folder.name, "url": None}
        commit = self.settings.commit
        return {"path": path, "url": None if commit is None else f"{self.settings.repository_url}/tree/{commit}/{quote(path)}"}

    def _head(self, choice: _Choice, model: str | None = None, failed: DeclaredModel | None = None, tool_lines: list[str] | None = None) -> dict:
        """What the head of a pane says: what is installed and who vouches for it, the model
        answering, whether the prompt is injected and the core reinjected, and where questions are
        sent. Before the pane is set up, its servers are given as declared."""
        package = choice.package
        if choice.kind is Kind.PLAIN:
            return {
                "title": "Plain model",
                "lines": [NOTHING_INSTALLED, f"Model: {model or self.settings.model}."],
                "source": None,
                "tools": [],
            }
        lines = [f"Steward: {package.steward_name}. Kind of claim: {package.steward_claim}."]
        if choice.kind is Kind.DECLARED:
            lines.append(f"Model: the fine-tuned model {choice.declared.address}, which this package declares.")
            lines.append("The prompt is not injected, and nothing is reinjected.")
        else:
            lines.append(f"Model: {model or self.settings.model}, the service's own model.")
            if failed is not None:
                lines.append(f"It answers in place of the fine-tuned model {failed.address}, which could not be loaded.")
            lines.append(f"The prompt is injected, and its core is reinjected about every {package.interval:,} tokens.")
        if tool_lines is None:
            tool_lines = [tools.Status(server, server.remote).line for server in package.servers]
        return {"title": package.name, "lines": lines, "source": self._source(package), "tools": tool_lines}

    def _pane_head(self, conversation: Conversation, index: int) -> dict:
        shown = conversation.panes[index]
        toolbox = conversation.toolboxes[index]
        choice = _Choice(shown.kind, shown.package, shown.declared)
        lines = [] if toolbox is None else toolbox.lines
        return self._head(choice, shown.model, shown.failed_to_load, lines)

    # A conversation.

    async def conversation(self, request: Request) -> Response:
        address = self._address(request)
        body = await _json(request, {"panes"})
        chosen = body["panes"]
        if not isinstance(chosen, list) or not 1 <= len(chosen) <= MOST_PANES or not all(isinstance(each, str) for each in chosen):
            raise _Answer(400, NOT_JSON)
        if not self.settings.live_chat:
            raise _Answer(503, OFF)
        packages = {listing.folder: listing.package for listing in collection.read(self.settings) if listing.package}
        choices = [_resolve(each, packages) for each in chosen]
        current = self._current(request)
        replacing = None
        if current is not None:
            replacing, old = current
            if old.turning:
                raise _Answer(409, CHANGING)
        made = Conversation([_pane(choice, self.settings) for choice in choices])
        made.toolboxes = [None] * len(made.panes)
        try:
            identifier = self.limits.open(address, made, replacing=replacing)
        except Full as full:
            raise _refused(full) from None
        try:
            await asyncio.gather(*(self._connect(made, index) for index in range(len(made.panes))))
        except BaseException:
            self.limits.close(identifier)
            raise
        for each, toolbox in zip(made.panes, made.toolboxes, strict=True):
            each.tools = toolbox
        response = JSONResponse({"panes": [self._pane_head(made, index) for index in range(len(made.panes))]})
        response.headers.append("set-cookie", f"{COOKIE}={self.token}.{identifier}; Path=/; Secure; HttpOnly; SameSite=Strict")
        return response

    async def _connect(self, made: Conversation, index: int) -> None:
        """Connects one pane's tools and keeps its toolbox in the conversation at once, so that a
        set-up given up part way still closes what it connected."""
        made.toolboxes[index] = await self._toolbox(made.panes[index])

    async def _toolbox(self, shown: Pane) -> tools.Toolbox | None:
        if shown.package is None or not shown.package.servers:
            return None
        return await tools.connect(shown.package, self.settings, self.backend, quota=self.ledger)

    def _current(self, request: Request) -> tuple[str, Conversation] | None:
        """The conversation the cookie names, or None when there is none, for whatever reason."""
        try:
            return self._named(request)
        except _Answer:
            return None

    def _named(self, request: Request) -> tuple[str, Conversation]:
        """The conversation the cookie names, or the answer that says why there is none."""
        value = request.cookies.get(COOKIE)
        token, _, identifier = (value or "").partition(".")
        if not token or not identifier:
            raise _Answer(409, NO_CONVERSATION, ended=True)
        if token != self.token:
            raise _Answer(409, UPDATED, ended=True)
        found = self.limits.get(identifier)
        if found is None:
            raise _Answer(409, IDLE.format(minutes=self.settings.idle_minutes), ended=True)
        return identifier, found

    def _address(self, request: Request) -> str:
        header = self.settings.client_address_header
        if header is None:
            values = [] if request.client is None else [request.client.host]
        else:
            values = request.headers.getlist(header)
        if len(values) != 1:
            raise _Answer(400, NO_ADDRESS)
        try:
            ipaddress.ip_address(values[0])
        except ValueError:
            raise _Answer(400, NO_ADDRESS) from None
        return values[0]

    # A turn.

    async def turn(self, request: Request) -> Response:
        address = self._address(request)
        text = (await _json(request, {"text"}))["text"]
        if not isinstance(text, str):
            raise _Answer(400, NOT_JSON)
        if not text.strip():
            raise _Answer(400, EMPTY)
        try:
            text.encode("utf-8")
        except UnicodeEncodeError:
            raise _Answer(400, NOT_TEXT) from None
        identifier, conversation = self._named(request)
        if conversation.turning:
            raise _Answer(409, IN_PROGRESS)
        try:
            admission = self.limits.admit(address, text, len(conversation.panes))
        except Refusal as refusal:
            raise _refused(refusal) from None
        conversation.turning = True

        async def run(queue: asyncio.Queue) -> None:
            await self._run(admission, conversation, text, queue)

        def finish() -> None:
            conversation.turning = False
            admission.release()
            # The turn's end is activity, so the conversation's idle time starts from here.
            self.limits.get(identifier)

        return _TurnResponse(run, finish)

    async def _run(self, admission: Admission, conversation: Conversation, text: str, queue: asyncio.Queue) -> None:
        """Runs the turn, putting a line on `queue` for each pane as it is done and a last line
        when every pane is, then the end. The turn is read through `aclosing`, so however this
        ends, the turn is closed and its panes stopped before the end is put."""
        try:
            running = admission.run(conversation.panes, text, provider=self.provider)
            async with contextlib.aclosing(running):
                async for outcome in running:
                    queue.put_nowait(self._outcome(conversation, outcome))
            queue.put_nowait({"done": True})
        finally:
            queue.put_nowait(_END)

    def _outcome(self, conversation: Conversation, outcome: Outcome) -> dict:
        reply = outcome.reply
        return {
            "pane": outcome.index,
            "reply": None if reply is None else {"text": reply.content},
            "stopped": outcome.stopped,
            "notices": list(outcome.notices),
            "tools": [
                {
                    "name": use.call.name,
                    "arguments": use.call.arguments,
                    "result": use.result,
                    "failed": use.failed,
                    "server": use.server,
                }
                for use in outcome.tool_uses
            ],
            # A pane that fell back has a new head.
            "head": self._pane_head(conversation, outcome.index),
        }

    # What was sent.

    async def sent(self, request: Request) -> Response:
        _, conversation = self._named(request)
        index = request.path_params["pane"]
        if not 0 <= index < len(conversation.panes):
            raise _Answer(404, "There is no such pane.")
        return JSONResponse({"sent": conversation.panes[index].last_request})


_END = object()


class _TurnResponse(StreamingResponse):
    """The turn's stream. The turn runs on a task of its own, so that whatever happens to the
    response, the turn is cancelled and its end awaited before the turn's places are given
    back, including when the response never starts."""

    def __init__(self, run: Callable[[asyncio.Queue], Awaitable[None]], finish: Callable[[], None]) -> None:
        self._queue: asyncio.Queue = asyncio.Queue()
        self._run = run
        self._finish = finish
        self._task: asyncio.Task | None = None
        super().__init__(self._lines(), media_type="application/x-ndjson")

    async def _lines(self) -> AsyncIterator[bytes]:
        while (item := await self._queue.get()) is not _END:
            yield json.dumps(item, ensure_ascii=False).encode("utf-8") + b"\n"
        # A turn that failed in a way the host does not expect ends the response with its error.
        self._task.result()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        self._task = asyncio.get_running_loop().create_task(self._run(self._queue))
        try:
            await super().__call__(scope, receive, send)
        finally:
            self._task.cancel()
            with anyio.CancelScope(shield=True):
                await asyncio.wait([self._task])
            self._finish()


async def _json(request: Request, keys: set[str]) -> dict:
    """The request's body: a JSON object with exactly these keys, of at most the set size."""
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > BODY_LIMIT:
            raise _Answer(413, TOO_LARGE)
        chunks.append(chunk)
    try:
        body = json.loads(b"".join(chunks))
    except ValueError:
        raise _Answer(400, NOT_JSON) from None
    if not isinstance(body, dict) or set(body) != keys:
        raise _Answer(400, NOT_JSON)
    return body


def _resolve(identifier: str, packages: dict[str, Package]) -> _Choice:
    """The offer an identifier names, among what the collection offers now."""
    if identifier == PLAIN:
        return _Choice(Kind.PLAIN)
    kind, _, rest = identifier.partition("/")
    if kind == "package" and rest in packages:
        return _Choice(Kind.PACKAGE, packages[rest])
    folder, _, number = rest.partition("/")
    if kind == "model" and folder in packages and number.isascii() and number.isdigit():
        offered = packages[folder].offered_models
        if 1 <= int(number) <= len(offered) and number == str(int(number)):
            return _Choice(Kind.DECLARED, packages[folder], offered[int(number) - 1])
    raise _Answer(400, NOT_OFFERED)


def _pane(choice: _Choice, settings: Settings) -> Pane:
    if choice.kind is Kind.PLAIN:
        return pane.plain(settings)
    if choice.kind is Kind.PACKAGE:
        return pane.with_package(choice.package, settings)
    return pane.declared_model(choice.package, choice.declared, settings)


def _gives_up(package: Package, declared: DeclaredModel) -> str:
    """What a pane running a declared model without the prompt gives up (mode C)."""
    text = (
        f"This pane runs the fine-tuned model {declared.address} without the prompt of {package.name}. "
        "None of the wrapper's rules and none of the package's instructions are in its context, so how "
        "it behaves rests on its weights alone."
    )
    if any(server.remote for server in package.servers):
        text += " The tools the package declares stay connected."
    return text


def _server(server: DeclaredServer) -> dict:
    if server.remote:
        return {"name": server.name, "type": server.type, "url": server.url}
    return {"name": server.name, "local": True}


def _refusal(listing: Listing) -> dict:
    return {"folder": listing.folder, "outcome": listing.outcome, "rules": list(listing.rules)}


def _same_origin(headers: Headers) -> bool:
    origins = headers.getlist("origin")
    hosts = headers.getlist("host")
    if len(origins) != 1 or len(hosts) != 1 or not hosts[0]:
        return False
    return origins[0] in (f"https://{hosts[0]}", f"http://{hosts[0]}")


class _Guard:
    """Outside everything else, so that every response carries the policy, and a POST from any
    page but the service's own is refused before it reaches anything."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def guarded(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["content-security-policy"] = POLICY
                headers["x-content-type-options"] = "nosniff"
                headers["cache-control"] = "no-store"
            await send(message)

        if scope["method"] == "POST" and not _same_origin(Headers(scope=scope)):
            await JSONResponse({"message": OTHER_ORIGIN}, status_code=403)(scope, receive, guarded)
            return
        await self.app(scope, receive, guarded)


class _Application(Starlette):
    def build_middleware_stack(self) -> ASGIApp:
        return _Guard(super().build_middleware_stack())


async def _answer(request: Request, error: Exception) -> Response:
    return JSONResponse(error.body, status_code=error.status)


def application(
    settings: Settings,
    *,
    ledger: Ledger,
    log: Log,
    provider: Provider,
    backend: netguard.Backend | None = None,
    clock: Clock = utc_now,
    token: str | None = None,
    sweep_every: float = SWEEP_SECONDS,
) -> Starlette:
    """The service. It closes `provider` when it stops. `token` is the process's start token, a
    new random one unless a test gives its own."""
    # The page says who runs the service, and no default could say it truly of whoever deploys
    # it. With live chat off nobody can type, and the page leaves the sentence out.
    if settings.live_chat and settings.operator is None:
        raise SettingError("OPERATOR must be set while LIVE_CHAT is on")
    web = _Web(
        settings,
        ledger=ledger,
        log=log,
        provider=provider,
        backend=backend,
        clock=clock,
        token=token or secrets.token_urlsafe(16),
        sweep_every=sweep_every,
    )
    routes = [Route(path, web.page, methods=["GET"]) for path in PAGE] + [
        Route("/api/offers", web.offers, methods=["GET"]),
        Route("/api/conversation", web.conversation, methods=["POST"]),
        Route("/api/turn", web.turn, methods=["POST"]),
        Route("/api/sent/{pane:int}", web.sent, methods=["GET"]),
    ]
    app = _Application(routes=routes, lifespan=web.lifespan, exception_handlers={_Answer: _answer})
    app.state.web = web
    return app
