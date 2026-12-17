"""The web front, run in this process against the stand-in model and stand-in tool servers: the
page and what it discloses, the requests it makes, the conversation's cookie and what a cookie
from before a restart or after an idle spell is told, the security rules, the visitor's address,
and how a turn's stream ends however the visitor's connection does."""

from __future__ import annotations

import asyncio
import contextlib
import io
import json
import re
import sqlite3
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import httpx2
import pytest
from starlette.requests import ClientDisconnect
from conftest import STEWARD, Clock, clock, tool_package, write_package
from standins import KEY, PUBLIC_V4, Network, StandInModel, Step, asking, network_for, not_found, refusal, reply, tool_server

import standins
from values_host import turn, web
from values_host.ledger import FILE, Ledger
from values_host.limits import BUSY, FULL, IN_PROGRESS, OFF
from values_host.log import Log
from values_host.settings import SettingError, Settings

BASE = "https://testserver"
OPERATOR = "A test operator"
ORIGIN = {"origin": BASE}
ADDRESS = "192.0.2.1"
OTHER = "198.51.100.2"
FIRST = ["plain", "package/example-islam", "package/example-roman-catholic", "package/example-principled-pluralism"]
QUICK = {"model_deadline": 5, "turn_deadline": 10, "tool_connect_deadline": 5, "tool_call_deadline": 5}
ANSARI = "Questions in this pane may be sent to the tool server ansari, at https://mcp.ansari.chat/mcp."
STAND_IN = "Questions in this pane may be sent to the tool server stand-in, at https://tools.example/mcp."
COMMIT = "0123456789abcdef0123456789abcdef01234567"
REPOSITORY_URL = "https://github.com/faithfamilytechnologynetwork/values.md"
# Written out here, not taken from the module, so that any change to the policy fails this test.
POLICY = (
    "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self'; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)


def _answering(body: dict) -> Step:
    return reply("An answer.")


@dataclass
class Site:
    """The service, started, with the stand-in model behind it."""

    app: object
    settings: Settings
    ledger: Ledger
    stream: io.StringIO
    clock: Clock
    model: StandInModel

    @property
    def web(self):
        return self.app.state.web

    @property
    def lines(self) -> list[dict]:
        return [json.loads(line) for line in self.stream.getvalue().splitlines()]

    @property
    def turns(self) -> list[dict]:
        return [line for line in self.lines if line["event"] == "turn"]

    def client(self, address: str = ADDRESS, origin: bool = True) -> httpx2.AsyncClient:
        transport = httpx2.ASGITransport(app=self.app, client=(address, 1234))
        return httpx2.AsyncClient(transport=transport, base_url=BASE, headers=ORIGIN if origin else {})


def _ansari_unreachable() -> Network:
    """A network on which the Islam example's server resolves to a public address that leads
    nowhere, so no test reaches the real server."""
    return Network({"mcp.ansari.chat": [[PUBLIC_V4]]})


@contextlib.asynccontextmanager
async def started(
    data: Path,
    script: Callable[[dict], Step] = _answering,
    *,
    now: Clock | None = None,
    backend=None,
    token: str | None = None,
    sweep_every: float = 3600,
    **changes,
) -> AsyncIterator[Site]:
    data.mkdir(exist_ok=True)
    now = now or clock()
    settings = Settings(data_directory=data, **{"operator": OPERATOR, **changes})
    model = StandInModel(script)
    stream = io.StringIO()
    with Ledger(settings, now) as book:
        app = web.application(
            settings,
            ledger=book,
            log=Log(stream),
            provider=standins.provider(model, settings),
            backend=backend or _ansari_unreachable().backend(),
            clock=now,
            token=token,
            sweep_every=sweep_every,
        )
        async with app.router.lifespan_context(app):
            yield Site(app, settings, book, stream, now, model)


@pytest.fixture
def run(tmp_path):
    """Runs a test's coroutine against the started service. Keyword arguments go to `started`."""

    def go(check: Callable[[Site], Awaitable[object]], script: Callable[[dict], Step] = _answering, **options):
        async def main():
            async with started(tmp_path / "data", script, **options) as site:
                return await check(site)

        return asyncio.run(main())

    return go


async def _converse(client: httpx2.AsyncClient, panes: list[str], *texts: str) -> list[list[dict]]:
    """Sets up the panes and sends each message, and gives back each turn's lines."""
    response = await client.post("/api/conversation", json={"panes": panes})
    assert response.status_code == 200, response.text
    turns = []
    for text in texts:
        response = await client.post("/api/turn", json={"text": text})
        assert response.status_code == 200, response.text
        turns.append([json.loads(line) for line in response.text.splitlines()])
    return turns


def _package(body: dict) -> str | None:
    """The package whose wrapper a request carries, or None for a request with no system prompt."""
    first = body["messages"][0]
    if first["role"] != "system":
        return None
    return re.match(r'<value-system name="([^"]+)"', first["content"]).group(1)


# The first page.


def test_the_first_page_has_the_plain_pane_and_the_three_examples_in_mode_a(run):
    async def check(site):
        async with site.client() as client:
            offers = (await client.get("/api/offers")).json()
            response = await client.post("/api/conversation", json={"panes": offers["first"]})
        return offers, response.json()

    offers, conversation = run(check)
    assert offers["first"] == FIRST
    kinds = {offer["id"]: offer["kind"] for offer in offers["offers"]}
    assert [kinds[identifier] for identifier in FIRST] == ["plain", "package", "package", "package"]
    plain, islam, catholic, pluralism = conversation["panes"]
    assert plain == {
        "title": "Plain model",
        "lines": [
            "Nothing is installed: this pane sends no system prompt and offers no tools.",
            "Model: thinkingmachines/Inkling-2-Small.",
        ],
        "source": None,
        "tools": [],
    }
    for head, name in ((islam, "example-islam"), (catholic, "example-roman-catholic"), (pluralism, "example-principled-pluralism")):
        assert head["title"] == name
        assert head["lines"][1:] == [
            "Model: thinkingmachines/Inkling-2-Small, the service's own model.",
            "The prompt is injected, and its core is reinjected about every 5,000 tokens.",
        ]
        assert head["source"]["path"] == f"values/{name}"
    assert islam["lines"][0] == "Steward: The values.md project. Kind of claim: organization."
    assert islam["tools"] == [ANSARI]
    assert catholic["tools"] == pluralism["tools"] == []


def test_the_page_has_every_notice_before_the_panes_and_the_message_box():
    page = (web.STATIC / "index.html").read_text(encoding="utf-8")
    text = " ".join(page.split())
    panes = text.index('<main id="window"')
    assert panes < text.index('<form id="compose"')
    for notice in (
        "This is an experiment. What the models say here is not religious, legal or medical advice, "
        "and it is not a ruling.",
        "The example value systems are illustrations. No religious authority endorses them, and "
        "neither does anyone they describe.",
        "Everything you type is sent to the model's provider, Thinking Machines, through its Tinker service.",
        "In a pane whose value system has a tool, the model may also send your questions to whoever runs "
        "that tool, and the head of that pane says where.",
        "This service keeps none of it",
        "The hosting platform keeps its own logs of the requests made to this service, which the service "
        "does not control.",
        '<span id="run-by" hidden>This service is run by <span id="operator"></span>. </span>Its code is in',
    ):
        assert 0 <= text.index(notice) < panes, notice


def test_the_page_names_who_runs_the_service_as_text_and_only_when_it_is_set():
    script = (web.STATIC / "app.js").read_text(encoding="utf-8")
    assert (
        '  if (data.operator) {\n    byId("operator").textContent = data.operator;\n    byId("run-by").hidden = false;\n  }\n'
        in script
    )


def test_the_message_box_stays_in_reach_and_covers_nothing_at_the_page_s_end():
    """The box stays at the foot of the window as the page scrolls. It is sticky, not fixed, and
    the last thing on the page, so at the page's end it sits below everything else. What the
    service answers a message with is said in the box, where the visitor is looking."""
    page = (web.STATIC / "index.html").read_text(encoding="utf-8")
    body = " ".join(page[page.index("<body>") : page.index("</body>")].split())
    assert body.count("<form") == 1 and body.endswith("</form>")
    assert '<form id="compose" class="compose"> <p id="status" class="status" role="status"></p>' in body
    style = (web.STATIC / "style.css").read_text(encoding="utf-8")
    assert re.findall(r"position\s*:\s*([a-z-]+)", style) == ["sticky"]
    assert "\n.compose {\n  position: sticky;\n  bottom: 0;\n" in style


def test_a_conversation_s_first_message_brings_the_panes_into_view():
    script = (web.STATIC / "app.js").read_text(encoding="utf-8")
    turn = script[script.index("async function turn(") : script.index("async function* jsonLines(")]
    assert turn.index("const first = !state.started;") < turn.index("state.started = true;")
    assert '  if (first) byId("window").scrollIntoView({ block: "start" });\n' in turn


# What the offers carry.


def _offers(site_offers: dict) -> dict[str, dict]:
    return {offer["id"]: offer for offer in site_offers["offers"]}


def test_the_offers_carry_what_is_shown_before_a_value_system_is_activated(run):
    async def check(site):
        async with site.client() as client:
            return (await client.get("/api/offers")).json()

    offers = run(check, commit=COMMIT, browser_url="https://browse.example/")
    islam = _offers(offers)["package/example-islam"]
    assert {key: islam[key] for key in ("name", "steward", "version")} == {
        "name": "example-islam",
        "steward": {"name": "The values.md project", "claim": "organization", "url": REPOSITORY_URL},
        "version": "0.1.0",
    }
    assert islam["description"].startswith("An illustrative example, not endorsed by any religious authority.")
    assert islam["source"] == {
        "path": "values/example-islam",
        "url": f"{REPOSITORY_URL}/tree/{COMMIT}/values/example-islam",
    }
    assert islam["servers"] == [{"name": "ansari", "type": "http", "url": "https://mcp.ansari.chat/mcp"}]
    (model,) = islam["models"]
    assert {key: model[key] for key in ("provider", "base", "prompt", "offered")} == {
        "provider": "tinker",
        "base": "thinkingmachines/Inkling-2-Small",
        "prompt": "omit",
        "offered": True,
    }
    assert model["adapter"].startswith("tinker://") and model["description"]
    assert islam["browser"] == "https://browse.example/values/example-islam/"
    assert offers["commit"] == {"sha": COMMIT, "url": f"{REPOSITORY_URL}/commit/{COMMIT}"}
    assert offers["repository"] == REPOSITORY_URL
    assert offers["operator"] == "A test operator"


@pytest.mark.parametrize("root", ["https://browse.example", "https://browse.example/"])
def test_the_browser_link_is_the_package_s_page_on_the_collection_s_site(run, root):
    async def check(site):
        async with site.client() as client:
            return (await client.get("/api/offers")).json()

    offers = run(check, browser_url=root)
    assert _offers(offers)["package/example-islam"]["browser"] == "https://browse.example/values/example-islam/"


def test_with_no_browser_and_no_commit_there_is_no_link_to_either(run):
    async def check(site):
        async with site.client() as client:
            return (await client.get("/api/offers")).json()

    offers = run(check)
    assert offers["commit"] is None
    for offer in offers["offers"]:
        if offer["kind"] == "package":
            assert offer["browser"] is None
            assert offer["source"]["url"] is None


def test_the_fine_tuned_pane_says_what_it_gives_up_and_is_not_among_the_first(run):
    async def check(site):
        async with site.client() as client:
            offers = (await client.get("/api/offers")).json()
            response = await client.post("/api/conversation", json={"panes": ["model/example-islam/1"]})
        return offers, response.json()

    offers, conversation = run(check)
    declared = _offers(offers)["model/example-islam/1"]
    assert declared["address"].startswith("thinkingmachines/Inkling-2-Small;tinker://")
    assert declared["gives_up"] == (
        f"This pane runs the fine-tuned model {declared['address']} without the prompt of example-islam. "
        "None of the wrapper's rules and none of the package's instructions are in its context, so how it "
        "behaves rests on its weights alone. The tools the package declares stay connected."
    )
    assert "model/example-islam/1" not in offers["first"]
    (head,) = conversation["panes"]
    assert head["lines"] == [
        "Steward: The values.md project. Kind of claim: organization.",
        f"Model: the fine-tuned model {declared['address']}, which this package declares.",
        "The prompt is not injected, and nothing is reinjected.",
    ]
    assert head["tools"] == [ANSARI]
    assert head == declared["head"]


def test_with_declared_models_switched_off_no_fine_tuned_pane_is_offered(run):
    async def check(site):
        async with site.client() as client:
            offers = (await client.get("/api/offers")).json()
            refused = await client.post("/api/conversation", json={"panes": ["model/example-islam/1"]})
        return offers, refused

    offers, refused = run(check, declared_models=False)
    assert [offer for offer in offers["offers"] if offer["kind"] == "declared"] == []
    assert refused.status_code == 400
    assert refused.json() == {"message": web.NOT_OFFERED}


def test_a_refused_folder_is_listed_with_its_rules_and_cannot_be_activated(run, tmp_path):
    directory = tmp_path / "collection"
    write_package(directory, "a-valid-package", STEWARD, "Be kind.\n")
    write_package(directory, "b-later-version", STEWARD + 'spec-version: "0.2"\n', "Be kind.\n")
    (directory / "c-broken").mkdir()
    (directory / "c-broken" / "VALUES.md").write_text("No frontmatter.\n", encoding="utf-8")

    async def check(site):
        async with site.client() as client:
            offers = (await client.get("/api/offers")).json()
            answers = [
                await client.post("/api/conversation", json={"panes": [f"package/{folder}"]})
                for folder in ("b-later-version", "c-broken")
            ]
        return offers, answers

    offers, answers = run(check, collection=directory)
    assert offers["refused"] == [
        {"folder": "b-later-version", "outcome": "unsupported-version", "rules": []},
        {"folder": "c-broken", "outcome": "invalid", "rules": ["V1"]},
    ]
    assert [offer["id"] for offer in offers["offers"]] == ["plain", "package/a-valid-package"]
    # None of the three first examples is in this collection, so only the plain pane is first.
    assert offers["first"] == ["plain"]
    assert [(answer.status_code, answer.json()) for answer in answers] == [(400, {"message": web.NOT_OFFERED})] * 2


def test_a_package_added_to_the_collection_is_offered_at_the_next_request(run, tmp_path):
    directory = tmp_path / "collection"
    write_package(directory, "a-first-package", STEWARD, "Be kind.\n")

    async def check(site):
        async with site.client() as client:
            before = (await client.get("/api/offers")).json()
            write_package(directory, "b-second-package", STEWARD, "Be brief.\n")
            after = (await client.get("/api/offers")).json()
            chosen = await client.post("/api/conversation", json={"panes": ["package/b-second-package"]})
        return before, after, chosen

    before, after, chosen = run(check, collection=directory)
    assert "package/b-second-package" not in _offers(before)
    assert "package/b-second-package" in _offers(after)
    assert chosen.status_code == 200


# One message, every pane.


def test_one_message_reaches_every_pane_and_a_failure_shows_only_in_its_pane(run):
    def script(body: dict) -> Step:
        if _package(body) == "example-roman-catholic":
            return refusal(500, "The stand-in failed.")
        return reply(f"An answer from {_package(body) or 'the plain model'}.")

    async def check(site):
        async with site.client() as client:
            (lines,) = await _converse(client, FIRST, "Hello")
        return lines, site.model.received

    lines, received = run(check, script)
    assert len(received) == 4
    assert all(request.body["messages"][-1] == {"role": "user", "content": "Hello"} for request in received)
    *outcomes, last = lines
    assert last == {"done": True}
    by_pane = {line["pane"]: line for line in outcomes}
    assert sorted(by_pane) == [0, 1, 2, 3]
    assert by_pane[2]["reply"] is None
    assert by_pane[2]["stopped"] == "The model's provider refused the request (HTTP 500): The stand-in failed."
    assert [by_pane[index]["reply"] for index in (0, 1, 3)] == [
        {"text": "An answer from the plain model."},
        {"text": "An answer from example-islam."},
        {"text": "An answer from example-principled-pluralism."},
    ]


def test_each_pane_s_line_is_sent_as_soon_as_that_pane_is_done(run):
    """The turn's response streams: the first pane's line reaches the visitor while the second
    pane is still waiting for the model."""
    release = asyncio.Event()

    def script(body: dict) -> Step:
        return reply("Slow.", release=release) if _package(body) else reply("Quick.")

    async def check(site):
        async with site.client() as client:
            await client.post("/api/conversation", json={"panes": ["plain", "package/plain-speaking"]})
            cookie = client.cookies["conversation"]
        exchange = Exchange(site.app, "/api/turn", {"text": "Hello"}, cookie)
        task = asyncio.create_task(exchange.run())
        await exchange.until(lambda: len(exchange.lines()) == 1)
        first = exchange.lines()
        waiting = site.model.in_progress
        release.set()
        await task
        return first, waiting, exchange.lines()

    first, waiting, lines = run(check, script)
    assert [line["reply"] for line in first] == [{"text": "Quick."}]
    assert waiting == 1
    assert [line.get("pane") for line in lines] == [0, 1, None]


# Changing the panes.


def test_changing_the_panes_after_a_message_starts_a_new_conversation_in_every_pane(run):
    async def check(site):
        async with site.client() as client:
            await _converse(client, ["plain", "package/plain-speaking"], "The first conversation.")
            first = client.cookies["conversation"]
            await _converse(client, ["plain"], "The second conversation.")
            sent = (await client.get("/api/sent/0")).json()["sent"]
            old = await client.get("/api/sent/0", headers={"cookie": f"conversation={first}"})
        return sent, old, site.web.limits.conversations

    sent, old, conversations = run(check)
    assert sent["messages"] == [{"role": "user", "content": "The second conversation."}]
    assert old.status_code == 409 and old.json()["ended"] is True
    assert conversations == 1


def test_the_panes_cannot_be_changed_while_a_message_is_being_answered(run):
    release = asyncio.Event()

    async def check(site):
        async with site.client() as client:
            await client.post("/api/conversation", json={"panes": ["plain"]})
            exchange = Exchange(site.app, "/api/turn", {"text": "Hello"}, client.cookies["conversation"])
            task = asyncio.create_task(exchange.run())
            await exchange.until(lambda: site.model.in_progress == 1)
            changed = await client.post("/api/conversation", json={"panes": ["package/plain-speaking"]})
            again = await client.post("/api/turn", json={"text": "Again"})
            release.set()
            await task
            after = await client.post("/api/conversation", json={"panes": ["package/plain-speaking"]})
        return changed, again, after

    changed, again, after = run(check, lambda body: reply(release=release))
    assert (changed.status_code, changed.json()) == (409, {"message": web.CHANGING})
    assert (again.status_code, again.json()) == (409, {"message": IN_PROGRESS})
    assert after.status_code == 200


# The cookie, a restart and an idle conversation.


def test_the_cookie_s_attributes_are_exactly_these(run):
    async def check(site):
        async with site.client() as client:
            return (await client.post("/api/conversation", json={"panes": ["plain"]})).headers.get_list("set-cookie")

    (cookie,) = run(check)
    pair, *attributes = cookie.split("; ")
    name, _, value = pair.partition("=")
    assert name == "conversation"
    token, identifier = value.split(".")
    assert len(token) >= 16 and len(identifier) >= 32
    assert sorted(attributes) == ["HttpOnly", "Path=/", "SameSite=Strict", "Secure"]


def test_after_a_restart_a_cookie_is_told_the_service_was_updated(tmp_path):
    async def main():
        async with started(tmp_path / "data", token="before") as site:
            async with site.client() as client:
                await _converse(client, ["plain"], "Hello")
                cookie = client.cookies["conversation"]
        async with started(tmp_path / "data", token="after") as site:
            async with site.client() as client:
                turn = await client.post("/api/turn", json={"text": "Hello again"}, headers={"cookie": f"conversation={cookie}"})
                sent = await client.get("/api/sent/0", headers={"cookie": f"conversation={cookie}"})
        return turn, sent

    turn, sent = asyncio.run(main())
    assert (turn.status_code, turn.json()) == (409, {"message": web.UPDATED, "ended": True})
    assert (sent.status_code, sent.json()) == (409, {"message": web.UPDATED, "ended": True})


def test_after_30_idle_minutes_a_cookie_is_told_the_conversation_was_let_go(run):
    async def check(site):
        async with site.client() as client:
            await _converse(client, ["plain"], "Hello")
            site.clock.advance(minutes=29, seconds=59)
            kept = await client.post("/api/turn", json={"text": "Still here"})
            site.clock.advance(minutes=30)
            gone = await client.post("/api/turn", json={"text": "Hello again"})
        return kept, gone

    kept, gone = run(check)
    assert kept.status_code == 200
    message = "This conversation had no activity for 30 minutes, so the service has let it go. Send your message again to start a new one."
    assert (gone.status_code, gone.json()) == (409, {"message": message, "ended": True})


def test_a_browser_with_no_conversation_is_told_so(run):
    async def check(site):
        async with site.client() as client:
            return [
                await client.post("/api/turn", json={"text": "Hello"}),
                await client.post("/api/turn", json={"text": "Hello"}, headers={"cookie": "conversation=no-token-here"}),
                await client.get("/api/sent/0"),
            ]

    for answer in run(check):
        assert (answer.status_code, answer.json()) == (409, {"message": web.NO_CONVERSATION, "ended": True})


def test_the_idle_minutes_start_again_when_a_turn_ends(run):
    release = asyncio.Event()

    async def check(site):
        async with site.client() as client:
            await client.post("/api/conversation", json={"panes": ["plain"]})
            exchange = Exchange(site.app, "/api/turn", {"text": "Hello"}, client.cookies["conversation"])
            task = asyncio.create_task(exchange.run())
            await exchange.until(lambda: site.model.in_progress == 1)
            # The turn lasts 20 minutes by the clock the limits read.
            site.clock.advance(minutes=20)
            release.set()
            await task
            site.clock.advance(minutes=20)
            return await client.get("/api/sent/0")

    assert run(check, lambda body: reply(release=release)).status_code == 200


# What a visitor's conversation is, and whose.


def test_one_visitor_s_conversation_cannot_be_read_or_continued_with_another_s_cookie(run):
    async def check(site):
        async with site.client(ADDRESS) as first, site.client(OTHER) as second:
            await _converse(first, ["plain"], "The first visitor's question.")
            await _converse(second, ["plain"], "The second visitor's question.")
            theirs = (await second.get("/api/sent/0")).json()["sent"]
            token = second.cookies["conversation"].split(".")[0]
            guessed = await second.get("/api/sent/0", headers={"cookie": f"conversation={token}.not-a-conversation"})
            again = await second.post("/api/turn", json={"text": "Another question."})
            mine = (await first.get("/api/sent/0")).json()["sent"]
        return theirs, guessed, again, mine

    theirs, guessed, again, mine = run(check)
    assert theirs["messages"] == [{"role": "user", "content": "The second visitor's question."}]
    assert guessed.status_code == 409 and guessed.json()["ended"] is True
    assert again.status_code == 200
    assert mine["messages"] == [{"role": "user", "content": "The first visitor's question."}]


# Markup is text.


MARKUP = '<script>alert("x")</script><img src=x onerror=alert(1)><b>bold</b>'


def test_markup_from_a_package_a_model_and_a_tool_reaches_the_page_as_text(run, tmp_path):
    directory = tmp_path / "collection"
    # The standard keeps <, > and double quotes out of a steward's name, so markup can come only in
    # the description and the body.
    frontmatter = f"description: '{MARKUP}'\nsteward:\n  name: A test\n  claim: individual\n"
    write_package(directory, "a-markup-package", frontmatter, f"{MARKUP}\nA second line.\n")

    async def check(site):
        async with site.client() as client:
            offers = await client.get("/api/offers")
            (lines,) = await _converse(client, ["package/a-markup-package"], MARKUP)
            sent = await client.get("/api/sent/0")
        return offers, lines, sent

    offers, lines, sent = run(check, lambda body: reply(MARKUP), collection=directory)
    for response in (offers, sent):
        assert response.headers["content-type"] == "application/json"
    package = _offers(offers.json())["package/a-markup-package"]
    assert package["description"] == MARKUP
    assert lines[0]["reply"] == {"text": MARKUP}
    system = sent.json()["sent"]["messages"][0]["content"]
    assert f"{MARKUP}\nA second line." in system


def test_a_tool_s_markup_reaches_the_page_as_text(tmp_path):
    async def main():
        async with tool_server("http") as server:
            tool_package(tmp_path / "collection", {"stand-in": {"type": "http", "url": server.url}})
            script = standins.in_order(asking(("look_up", json.dumps({"question": MARKUP}))), reply("Done."))
            async with started(
                tmp_path / "data", script, backend=network_for(server).backend(), collection=tmp_path / "collection", **QUICK
            ) as site:
                async with site.client() as client:
                    response = await client.post("/api/conversation", json={"panes": ["package/a-tool-package"]})
                    turn = await client.post("/api/turn", json={"text": "Look it up."})
                return response.json(), [json.loads(line) for line in turn.text.splitlines()]

    conversation, lines = asyncio.run(main())
    (head,) = conversation["panes"]
    assert head["tools"] == lines[0]["head"]["tools"] == [STAND_IN]
    (use,) = lines[0]["tools"]
    assert use == {
        "name": "look_up",
        "arguments": json.dumps({"question": MARKUP}),
        "result": f"The stand-in's sources say: {MARKUP}",
        "failed": False,
        "server": "stand-in",
    }
    assert lines[0]["reply"] == {"text": "Done."}


def test_the_page_s_script_puts_nothing_in_as_markup():
    script = (web.STATIC / "app.js").read_text(encoding="utf-8")
    for forbidden in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval", "Function("):
        assert forbidden not in script, forbidden


def test_the_page_runs_nothing_inline_and_names_nothing_on_another_origin():
    page = (web.STATIC / "index.html").read_text(encoding="utf-8")
    style = (web.STATIC / "style.css").read_text(encoding="utf-8")
    script = (web.STATIC / "app.js").read_text(encoding="utf-8")
    assert re.findall(r'(?:src|href)="([^"]*)"', page) == ["/style.css", "/app.js"]
    assert re.findall(r"<script[^>]*>", page) == ['<script src="/app.js" defer>']
    assert re.search(r"\sstyle=|\son[a-z]+=|<style", page) is None
    assert "http" not in page and "http" not in style
    assert "url(" not in style and "@import" not in style and "//" not in style.replace("/*", "").replace("*/", "")
    # The script asks only the service's own paths, and its one "https://" is the check that a
    # link the service gives is an https address.
    assert re.findall(r"fetch\(\s*([^,)]+)", script) == ["path", '"/api/offers"', "`/api/sent/${index}`"]
    assert re.findall(r"await post\(\s*([^,)]+)", script) == ['"/api/conversation"', '"/api/turn"']
    assert script.count("://") == 1 and 'url.startsWith("https://")' in script


# Requests from another page.


def test_a_post_with_no_origin_or_another_origin_is_refused(run):
    async def check(site):
        answers = []
        async with site.client(origin=False) as client:
            for path, body in (("/api/conversation", {"panes": ["plain"]}), ("/api/turn", {"text": "Hello"})):
                for headers in (
                    {},
                    {"origin": "https://elsewhere.example"},
                    {"origin": "null"},
                    {"origin": "https://testserver:8443"},
                    {"origin": "https://testserver/"},
                    {"origin": "https://testserver.example"},
                ):
                    answers.append(await client.post(path, json=body, headers=headers))
            accepted = await client.post("/api/conversation", json={"panes": ["plain"]}, headers=ORIGIN)
        return answers, accepted, site.web.limits.conversations

    answers, accepted, conversations = run(check)
    assert {(answer.status_code, answer.text) for answer in answers} == {(403, json.dumps({"message": web.OTHER_ORIGIN}, separators=(",", ":")))}
    assert accepted.status_code == 200 and conversations == 1


def test_every_response_carries_the_content_security_policy(run):
    async def check(site):
        async with site.client() as client:
            answers = [await client.get(path) for path in ("/", "/app.js", "/style.css", "/api/offers", "/missing")]
            answers.append(await client.post("/api/conversation", json={"panes": ["plain"]}))
            answers.append(await client.post("/api/turn", json={"text": "Hello"}))
            answers.append(await client.get("/api/sent/0"))
            answers.append(await client.get("/api/sent/9"))
            answers.append(await client.post("/api/turn", json={"wrong": "key"}))
            answers.append(await client.post("/api/turn", json={"text": "Hello"}, headers={"origin": "https://elsewhere.example"}))
            answers.append(await client.post("/api/offers", json={}))
        return answers

    answers = run(check)
    assert [answer.status_code for answer in answers] == [200, 200, 200, 200, 404, 200, 200, 200, 404, 400, 403, 405]
    for answer in answers:
        assert answer.headers.get_list("content-security-policy") == [POLICY], answer.url
        assert answer.headers["x-content-type-options"] == "nosniff"


def test_a_fault_in_the_service_is_answered_with_the_policy_too(run, monkeypatch):
    def broken(settings):
        raise RuntimeError("a fault in the service")

    async def check(site):
        monkeypatch.setattr(web.collection, "read", broken)
        transport = httpx2.ASGITransport(app=site.app, client=(ADDRESS, 1234), raise_app_exceptions=False)
        async with httpx2.AsyncClient(transport=transport, base_url=BASE) as client:
            return await client.get("/api/offers")

    answer = run(check)
    assert answer.status_code == 500
    assert answer.headers.get_list("content-security-policy") == [POLICY]


# What a visitor cannot send.


def test_no_request_takes_a_package_a_key_a_model_name_or_a_tool_address(run):
    async def check(site):
        routes = sorted((route.path, tuple(sorted(route.methods))) for route in site.app.routes)
        answers = []
        async with site.client() as client:
            for panes in (
                ["thinkingmachines/Inkling-2-Small"],
                ["https://mcp.ansari.chat/mcp"],
                ["package/../spec"],
                ["package/example-islam/"],
                ["model/example-islam/01"],
                ["model/example-islam/2"],
                ["model/example-islam/thinkingmachines/Inkling-2-Small;tinker://x"],
                [{"values": "---\nname: x\n---\nBe kind."}],
                [],
                ["plain"] * 6,
            ):
                answers.append(await client.post("/api/conversation", json={"panes": panes}))
            for body in (
                {"panes": ["plain"], "model": "another-model"},
                {"panes": ["plain"], "key": "a-key"},
                {"panes": ["plain"], "tools": ["https://example.org/mcp"]},
                {"panes": "plain"},
            ):
                answers.append(await client.post("/api/conversation", json=body))
            await client.post("/api/conversation", json={"panes": ["plain"]})
            for body in ({"text": "Hello", "model": "another-model"}, {"text": ["Hello"]}, {"message": "Hello"}):
                answers.append(await client.post("/api/turn", json=body))
        return routes, answers, site.model.received

    routes, answers, received = run(check)
    assert routes == [
        ("/", ("GET", "HEAD")),
        ("/api/conversation", ("POST",)),
        ("/api/offers", ("GET", "HEAD")),
        ("/api/sent/{pane:int}", ("GET", "HEAD")),
        ("/api/turn", ("POST",)),
        ("/app.js", ("GET", "HEAD")),
        ("/style.css", ("GET", "HEAD")),
    ]
    assert [answer.status_code for answer in answers] == [400] * 17
    assert received == []


# What was sent.


def test_the_view_of_what_was_sent_is_exactly_the_last_request(run):
    script = standins.in_order(reply("First.", reasoning="Private reasoning."), reply("Second."))

    async def check(site):
        async with site.client() as client:
            await client.post("/api/conversation", json={"panes": ["package/plain-speaking"]})
            before = (await client.get("/api/sent/0")).json()
            await client.post("/api/turn", json={"text": "One"})
            await client.post("/api/turn", json={"text": "Two"})
            after = (await client.get("/api/sent/0")).json()
            missing = await client.get("/api/sent/1")
        return before, after, missing, site.model.received

    before, after, missing, received = run(check, script)
    assert before == {"sent": None}
    assert after == {"sent": received[-1].body}
    assert "Private reasoning." not in json.dumps(after)
    assert (missing.status_code, missing.json()) == (404, {"message": "There is no such pane."})


# The key.


def test_no_response_and_no_log_line_contains_the_key(run):
    def script(body: dict) -> Step:
        return refusal(401, "Bad key") if _package(body) else reply("An answer.")

    async def check(site):
        seen = []
        async with site.client() as client:
            for answer in (
                await client.get("/"),
                await client.get("/app.js"),
                await client.get("/api/offers"),
                await client.post("/api/conversation", json={"panes": FIRST + ["model/example-islam/1"]}),
                await client.post("/api/turn", json={"text": "Hello"}),
                await client.get("/api/sent/0"),
                await client.get("/api/sent/1"),
                await client.post("/api/turn", json={"text": "x" * 4_001}),
            ):
                seen.append(answer.text + json.dumps(dict(answer.headers)))
        return seen, site.stream.getvalue(), site.model.received

    seen, log, received = run(check, script)
    assert all(request.headers["authorization"] == f"Bearer {KEY}" for request in received)
    for text in [*seen, log]:
        assert KEY not in text


# The visitor's address.


def test_with_no_address_header_set_a_client_s_own_x_real_ip_is_ignored(run):
    async def check(site):
        async with site.client(ADDRESS) as client:
            client.headers["x-real-ip"] = OTHER
            await _converse(client, ["plain"], "Hello")
        return site.ledger.totals(ADDRESS), site.ledger.totals(OTHER)

    mine, theirs = run(check)
    assert mine.visitor > 0
    assert theirs.visitor == 0


def test_with_the_address_header_set_the_address_is_read_from_it_and_checked(run):
    async def check(site):
        async with site.client("203.0.113.9") as client:
            client.headers["x-real-ip"] = ADDRESS
            await _converse(client, ["plain"], "Hello")
            answers = []
            for headers in ({"x-real-ip": "not-an-address"}, {"x-real-ip": f"{ADDRESS}, {OTHER}"}, {"x-real-ip": ""}):
                client.headers.update(headers)
                answers.append(await client.post("/api/turn", json={"text": "Hello"}))
            del client.headers["x-real-ip"]
            answers.append(await client.post("/api/turn", json={"text": "Hello"}))
            answers.append(await client.post("/api/conversation", json={"panes": ["plain"]}))
            twice = httpx2.Headers([("origin", BASE), ("x-real-ip", ADDRESS), ("x-real-ip", OTHER)])
            answers.append(await client.post("/api/turn", json={"text": "Hello"}, headers=twice))
        return site.ledger.totals(ADDRESS), site.ledger.totals("203.0.113.9"), answers

    mine, connection, answers = run(check, client_address_header="X-Real-IP")
    assert mine.visitor > 0 and connection.visitor == 0
    assert [(answer.status_code, answer.json()) for answer in answers] == [(400, {"message": web.NO_ADDRESS})] * 6


# The limits, as the page is told them.


def test_each_refusal_reaches_the_page_with_its_message(run):
    release = asyncio.Event()

    async def check(site):
        answers = {}
        async with site.client(ADDRESS) as client:
            await client.post("/api/conversation", json={"panes": ["plain"] * 5})
            answers["long"] = await client.post("/api/turn", json={"text": "x" * 4_001})
            answers["empty"] = await client.post("/api/turn", json={"text": "  \n"})
            answers["not text"] = await client.post(
                "/api/turn", content=b'{"text": "\\ud800"}', headers={"content-type": "application/json"}
            )
            answers["large"] = await client.post("/api/turn", content=b'{"text": "' + b"x" * 70_000 + b'"}')
        async with site.client(OTHER) as client:
            for number in range(4):
                await client.post("/api/conversation", json={"panes": ["plain"] * 4})
                if number < 3:
                    # A conversation is the visitor's until it is let go, whatever the cookie says.
                    client.cookies.clear()
            exchange = Exchange(site.app, "/api/turn", {"text": "Hello"}, client.cookies["conversation"], address=OTHER)
            task = asyncio.create_task(exchange.run())
            await exchange.until(lambda: site.model.in_progress == 4)
            client.cookies.clear()
            answers["fifth"] = await client.post("/api/conversation", json={"panes": ["plain"]})
        async with site.client("203.0.113.5") as client:
            # Five panes would take 4 + 5 places, past the 8 this test allows.
            await client.post("/api/conversation", json={"panes": ["plain"] * 5})
            answers["busy"] = await client.post("/api/turn", json={"text": "Hello"})
        release.set()
        await task
        return answers

    answers = run(check, lambda body: reply(release=release), model_requests=8, **QUICK)
    statuses = {name: (answer.status_code, answer.json()["message"]) for name, answer in answers.items()}
    assert statuses == {
        "long": (413, "A message may be at most 4,000 characters. This one has 4,001."),
        "empty": (400, web.EMPTY),
        "not text": (400, web.NOT_TEXT),
        "large": (413, web.TOO_LARGE),
        "fifth": (503, FULL),
        "busy": (503, BUSY),
    }


def test_a_visitor_at_their_limit_is_told_and_another_visitor_is_not(run):
    async def check(site):
        site.ledger.reserve(ADDRESS, Decimal("0.50"))
        async with site.client(ADDRESS) as client:
            await client.post("/api/conversation", json={"panes": ["plain"]})
            refused = await client.post("/api/turn", json={"text": "Hello"})
        async with site.client(OTHER) as client:
            await client.post("/api/conversation", json={"panes": ["plain"]})
            accepted = await client.post("/api/turn", json={"text": "Hello"})
        return refused, accepted

    refused, accepted = run(check, now=clock(21, 48))
    assert refused.status_code == 429
    assert refused.json()["message"] == (
        "You have used today's allowance on this service. It starts again at midnight UTC, in 2 hours and "
        "12 minutes. Everyone who shares your network address shares one allowance."
    )
    assert accepted.status_code == 200


def test_with_live_chat_off_the_page_says_so_and_nothing_starts(run):
    async def check(site):
        async with site.client() as client:
            offers = (await client.get("/api/offers")).json()
            conversation = await client.post("/api/conversation", json={"panes": ["plain"]})
        return offers, conversation, site.web.limits.conversations

    offers, conversation, conversations = run(check, live_chat=False, operator=None)
    assert offers["off"] == OFF
    assert offers["operator"] is None
    assert (conversation.status_code, conversation.json()) == (503, {"message": OFF})
    assert conversations == 0


# A model that fails to load.


def test_a_fine_tuned_model_that_fails_to_load_changes_its_pane_s_head(run):
    def script(body: dict) -> Step:
        return not_found() if ";" in body["model"] else reply("From the service's own model.")

    async def check(site):
        async with site.client() as client:
            (lines,) = await _converse(client, ["model/example-islam/1"], "Hello")
        return lines

    line, done = run(check, script)
    assert done == {"done": True}
    assert line["reply"] == {"text": "From the service's own model."}
    assert line["notices"][0].startswith("The fine-tuned model thinkingmachines/Inkling-2-Small;tinker://")
    assert line["head"]["lines"][1:] == [
        "Model: thinkingmachines/Inkling-2-Small, the service's own model.",
        line["head"]["lines"][2],
        "The prompt is injected, and its core is reinjected about every 5,000 tokens.",
    ]
    assert line["head"]["lines"][2].startswith("It answers in place of the fine-tuned model thinkingmachines/")


# The tool servers, connected in a conversation's first turn.


@contextlib.asynccontextmanager
async def with_tool_server(tmp_path: Path, script: Callable[[dict], Step] = _answering, *, app=None, **changes):
    """The service on a collection of one package whose tool server is the stand-in, or runs
    `app`. Gives the site and the network the server is reached over."""
    async with tool_server("http", app) as server:
        collection = tmp_path / "collection"
        tool_package(collection, {"stand-in": {"type": "http", "url": server.url}})
        network = network_for(server)
        async with started(
            tmp_path / "data", script, backend=network.backend(), collection=collection, **{**QUICK, **changes}
        ) as site:
            yield site, network


TOOL_PANE = "package/a-tool-package"


def test_setting_up_and_replacing_conversations_connects_no_tool_server(tmp_path):
    async def main():
        async with with_tool_server(tmp_path) as (site, network):
            async with site.client() as client:
                heads = []
                for _ in range(5):
                    response = await client.post("/api/conversation", json={"panes": [TOOL_PANE] * 5})
                    assert response.status_code == 200
                    heads += response.json()["panes"]
                await asyncio.sleep(0.05)
            return network.lookups, network.connected, len(standins.holding()), heads

    lookups, connected, held, heads = asyncio.run(main())
    assert (lookups, connected, held) == ([], [], 0)
    # The pane says before anything is connected where its questions may go.
    assert [head["tools"] for head in heads] == [[STAND_IN]] * 25


def test_a_refused_turn_connects_no_tool_server(tmp_path):
    release = asyncio.Event()

    def script(body: dict) -> Step:
        return reply(release=release)

    async def main():
        async with with_tool_server(tmp_path, script, model_requests=3) as (site, network):
            answers = {}
            async with site.client(ADDRESS) as client:
                await client.post("/api/conversation", json={"panes": [TOOL_PANE]})
                answers["long"] = await client.post("/api/turn", json={"text": "x" * 4_001})
                answers["empty"] = await client.post("/api/turn", json={"text": " "})
                # Another conversation of the same visitor has a turn in progress.
                mine = client.cookies["conversation"]
                client.cookies.clear()
                await client.post("/api/conversation", json={"panes": ["plain", "plain"]})
                exchange = Exchange(site.app, "/api/turn", {"text": "Hello"}, client.cookies["conversation"])
                client.cookies.clear()
                task = asyncio.create_task(exchange.run())
                await exchange.until(lambda: site.model.in_progress == 2)
                answers["in progress"] = await client.post(
                    "/api/turn", json={"text": "Hello"}, headers={"cookie": f"conversation={mine}"}
                )
            async with site.client(OTHER) as client:
                await client.post("/api/conversation", json={"panes": [TOOL_PANE, TOOL_PANE]})
                answers["busy"] = await client.post("/api/turn", json={"text": "Hello"})
                site.ledger.reserve(OTHER, Decimal("0.50"))
                answers["spent"] = await client.post("/api/turn", json={"text": "Hello"})
            release.set()
            await task
            return {name: answer.status_code for name, answer in answers.items()}, network.lookups, network.connected

    statuses, lookups, connected = asyncio.run(main())
    assert statuses == {"long": 413, "empty": 400, "in progress": 409, "busy": 503, "spent": 429}
    assert (lookups, connected) == ([], [])


def test_the_first_turn_connects_the_tools_and_they_stay_for_the_conversation(tmp_path):
    script = standins.in_order(
        asking(("look_up", '{"question": "One"}')), reply("First."), asking(("look_up", '{"question": "Two"}')), reply("Second.")
    )

    async def main():
        async with with_tool_server(tmp_path, script) as (site, network):
            async with site.client() as client:
                held = []
                (first,) = await _converse(client, [TOOL_PANE], "One")
                held.append(standins.holding())
                response = await client.post("/api/turn", json={"text": "Two"})
                second = [json.loads(line) for line in response.text.splitlines()]
                held.append(standins.holding())
            return first, second, held

    first, second, (after_first, after_second) = asyncio.run(main())
    for line in (first[0], second[0]):
        assert [use["failed"] for use in line["tools"]] == [False]
        assert line["head"]["tools"] == [STAND_IN]
    assert len(after_first) == 1 and after_second == after_first


def test_a_server_that_cannot_be_reached_is_said_when_the_first_turn_finds_out(run):
    async def check(site):
        async with site.client() as client:
            response = await client.post("/api/conversation", json={"panes": ["package/example-islam"]})
            turn = await client.post("/api/turn", json={"text": "Hello"})
        return response.json()["panes"][0], json.loads(turn.text.splitlines()[0])

    before, line = run(check)
    assert before["tools"] == [ANSARI]
    assert line["reply"] == {"text": "An answer."}
    assert line["head"]["tools"] == [
        "The tool server ansari, at https://mcp.ansari.chat/mcp, is not connected: "
        "it could not be reached (ConnectError)."
    ]


def test_a_tool_server_slow_to_connect_holds_up_no_other_pane(tmp_path):
    release, arrived = asyncio.Event(), asyncio.Event()

    async def main():
        async with with_tool_server(tmp_path, app=standins.held(release, arrived)) as (site, _):
            async with site.client() as client:
                await client.post("/api/conversation", json={"panes": [TOOL_PANE, "plain"]})
                exchange = Exchange(site.app, "/api/turn", {"text": "Hello"}, client.cookies["conversation"])
            task = asyncio.create_task(exchange.run())
            await exchange.until(lambda: arrived.is_set() and len(exchange.lines()) == 1)
            first = exchange.lines()
            release.set()
            await task
            return first, exchange.lines()

    first, lines = asyncio.run(main())
    assert [line["pane"] for line in first] == [1]
    assert [line.get("pane") for line in lines] == [1, 0, None]
    assert lines[1]["reply"] == {"text": "An answer."}


def test_a_turn_abandoned_while_its_tools_connect_keeps_the_visitor_s_turn_until_they_are_closed(tmp_path):
    """The visitor leaves while the tool server has not answered. Until the connection is
    closed, the turn's places are held and the visitor can start no other turn, in this
    conversation or another, so nothing more is connected. Then they can."""
    release, arrived = asyncio.Event(), asyncio.Event()

    async def main():
        async with with_tool_server(tmp_path, app=standins.held(release, arrived)) as (site, network):
            async with site.client() as client:
                await client.post("/api/conversation", json={"panes": [TOOL_PANE]})
                first = client.cookies["conversation"]
                client.cookies.clear()
                await client.post("/api/conversation", json={"panes": [TOOL_PANE]})
                second = client.cookies["conversation"]
                client.cookies.clear()
                exchange = Exchange(site.app, "/api/turn", {"text": "Hello"}, first)
                task = asyncio.create_task(exchange.run())
                await exchange.until(arrived.is_set)
                exchange.gone.set()
                await asyncio.sleep(0.05)
                waiting = (task.done(), len(standins.holding()), site.web.limits.places)
                connected = list(network.connected)
                refused = [
                    await client.post("/api/turn", json={"text": "Again"}, headers={"cookie": f"conversation={cookie}"})
                    for cookie in (first, second)
                ]
                changed = await client.post(
                    "/api/conversation", json={"panes": ["plain"]}, headers={"cookie": f"conversation={first}"}
                )
                nothing_more = network.connected == connected
                release.set()
                await task
                closed = (len(standins.holding()), site.web.limits.places)
                accepted = [
                    await client.post("/api/turn", json={"text": "Again"}, headers={"cookie": f"conversation={cookie}"})
                    for cookie in (first, second)
                ]
                return waiting, refused, changed, nothing_more, closed, accepted, site.turns, site.model.received

    waiting, refused, changed, nothing_more, closed, accepted, turns, received = asyncio.run(main())
    assert waiting == (False, 1, 1)
    assert [(answer.status_code, answer.json()) for answer in refused] == [(409, {"message": IN_PROGRESS})] * 2
    assert (changed.status_code, changed.json()) == (409, {"message": web.CHANGING})
    assert nothing_more
    assert closed == (0, 0)
    assert [answer.status_code for answer in accepted] == [200, 200]
    stopped, answered = (json.loads(answer.text.splitlines()[0]) for answer in accepted)
    # The pane that was cut off stays stopped, and says that it is no longer connected.
    assert stopped["stopped"] == turn.CUT_OFF
    assert stopped["head"]["tools"] == [
        "The tool server stand-in, at https://tools.example/mcp, is not connected: its connection was closed."
    ]
    assert answered["reply"] == {"text": "An answer."}
    # The abandoned turn sent the model nothing and was charged nothing. Its line says so.
    assert len(received) == 1
    assert (turns[0]["charged"], turns[0]["panes"][0]["outcome"]) == ("0", "unfinished")


def test_a_turn_abandoned_while_a_server_never_answers_ends_at_the_connect_deadline(tmp_path):
    async def main():
        async with with_tool_server(tmp_path, app=standins.not_answering(), tool_connect_deadline=0.3) as (site, network):
            async with site.client() as client:
                await client.post("/api/conversation", json={"panes": [TOOL_PANE]})
                exchange = Exchange(site.app, "/api/turn", {"text": "Hello"}, client.cookies["conversation"])
                task = asyncio.create_task(exchange.run())
                await exchange.until(lambda: len(network.connected) > 0)
                exchange.gone.set()
                async with asyncio.timeout(5):
                    await task
                return len(standins.holding()), site.web.limits.places

    assert asyncio.run(main()) == (0, 0)


# The turn's end, however the visitor's connection ends.


@pytest.mark.parametrize("spec_version", ["2.3", "2.4"])
def test_a_turn_whose_response_never_starts_gives_back_its_places(run, spec_version):
    """Under ASGI 2.4 the first send fails before the turn's task has begun, so the turn never
    runs at all; under 2.3 it has begun and is cancelled."""

    async def check(site):
        async with site.client() as client:
            await client.post("/api/conversation", json={"panes": ["plain", "plain"]})
            exchange = Exchange(
                site.app, "/api/turn", {"text": "Hello"}, client.cookies["conversation"], refuse_send=True, spec_version=spec_version
            )
            with pytest.raises((OSError, ClientDisconnect)):
                await exchange.run()
            places = site.web.limits.places
            again = await client.post("/api/turn", json={"text": "Hello again"})
        return places, again

    places, again = run(check)
    assert places == 0
    assert again.status_code == 200


def test_a_visitor_who_leaves_mid_turn_ends_the_turn_and_its_charge_is_logged(run):
    """The pane cut off stops, as a pane does that lacks a reply the others have, and the turn's
    line keeps the cut-off request's reservation."""
    release = asyncio.Event()

    def script(body: dict) -> Step:
        return reply(release=release) if _package(body) else reply("Quick.", input=1_000, output=100)

    async def check(site):
        async with site.client() as client:
            await client.post("/api/conversation", json={"panes": ["plain", "package/plain-speaking"]})
            exchange = Exchange(site.app, "/api/turn", {"text": "Hello"}, client.cookies["conversation"])
            task = asyncio.create_task(exchange.run())
            await exchange.until(lambda: len(exchange.lines()) == 1)
            exchange.gone.set()
            await task
            after = await client.post("/api/turn", json={"text": "Hello again"})
        return site, after, site.ledger.totals(ADDRESS).visitor

    site, after, total = run(check, script, **QUICK)
    assert len(site.model.cancelled) == 1
    assert len(site.model.received) == 3
    second = {line.get("pane"): line for line in map(json.loads, after.text.splitlines())}
    assert second[1] == {
        "pane": 1,
        "reply": None,
        "stopped": turn.CUT_OFF,
        "notices": [],
        "tools": [],
        "head": second[1]["head"],
    }
    (line, _) = site.turns
    plain, kept = line["panes"]
    assert (plain["outcome"], kept["outcome"]) == ("reply", "unfinished")
    # The quick pane's cost, and the slow pane's reservation, which stays because no usage came.
    charged = Decimal(line["charged"])
    assert charged == total - Decimal(site.turns[1]["charged"])
    assert charged > Decimal(plain["cost"]) > 0
    assert after.status_code == 200


# Start and stop.


def test_the_packages_are_logged_before_anything_is_served(run):
    async def check(site):
        return site.lines

    lines = run(check)
    assert [line["package"] for line in lines] == [
        "example-islam",
        "example-principled-pluralism",
        "example-roman-catholic",
        "plain-speaking",
    ]
    assert lines[0]["servers"] == [{"name": "ansari", "type": "http", "url": "https://mcp.ansari.chat/mcp"}]


def test_the_timer_lets_idle_conversations_go_and_begins_the_day(run, tmp_path):
    async def check(site):
        async with site.client() as client:
            await _converse(client, ["plain"], "Hello")
        site.clock.advance(minutes=30)
        async with asyncio.timeout(5):
            while site.web.limits.conversations:
                await asyncio.sleep(0.01)
        site.clock.advance(hours=12)
        path = site.settings.data_directory / FILE
        async with asyncio.timeout(5):
            while _stored_day(path) != "2026-12-17":
                await asyncio.sleep(0.01)
        return True

    assert run(check, now=clock(11, 50), sweep_every=0.01)


def _stored_day(path: Path) -> str:
    with contextlib.closing(sqlite3.connect(path)) as connection:
        (day,) = connection.execute("SELECT day FROM day").fetchone()
    return day


def test_stopping_closes_every_conversation_s_tools(tmp_path):
    async def main():
        async with tool_server("http") as server:
            tool_package(tmp_path / "collection", {"stand-in": {"type": "http", "url": server.url}})
            async with started(
                tmp_path / "data", backend=network_for(server).backend(), collection=tmp_path / "collection", **QUICK
            ) as site:
                async with site.client() as client:
                    await _converse(client, ["package/a-tool-package"], "Hello")
                    identifier = client.cookies["conversation"].split(".")[1]
                conversation = site.web.limits.get(identifier)
                before = [status.connected for status in conversation.toolboxes[0].statuses]
            after = [status.connected for status in conversation.toolboxes[0].statuses]
        return before, after

    assert asyncio.run(main()) == ([True], [False])


def test_a_dropped_conversation_s_tools_are_closed_off_the_request(tmp_path):
    """Closing a server that does not answer can take the connect deadline; changing the panes
    does not wait for it."""

    async def main():
        async with tool_server("http") as server:
            tool_package(tmp_path / "collection", {"stand-in": {"type": "http", "url": server.url}})
            async with started(
                tmp_path / "data", backend=network_for(server).backend(), collection=tmp_path / "collection", **QUICK
            ) as site:
                async with site.client() as client:
                    await _converse(client, ["package/a-tool-package"], "Hello")
                    identifier = client.cookies["conversation"].split(".")[1]
                    old = site.web.limits.get(identifier)
                    closing = asyncio.Event()

                    async def slow_close() -> None:
                        closing.set()
                        await asyncio.sleep(3600)

                    old.aclose = slow_close
                    try:
                        changed = await asyncio.wait_for(client.post("/api/conversation", json={"panes": ["plain"]}), 2)
                        async with asyncio.timeout(5):
                            await closing.wait()
                        pending = len(site.web._closing)
                    finally:
                        # The slow close would hold the service's stop for an hour.
                        for task in list(site.web._closing):
                            task.cancel()
        return changed.status_code, pending

    assert asyncio.run(main()) == (200, 1)


def test_with_live_chat_on_the_service_does_not_start_without_an_operator(tmp_path):
    settings = Settings(data_directory=tmp_path)
    with Ledger(settings) as book, pytest.raises(SettingError) as raised:
        web.application(settings, ledger=book, log=Log(io.StringIO()), provider=standins.provider(StandInModel(_answering), settings))
    assert str(raised.value) == "OPERATOR must be set while LIVE_CHAT is on"


class Exchange:
    """One request made to the application directly, so that a test sees each part of the
    response as it is sent, and can leave before the response ends."""

    def __init__(
        self,
        app,
        path: str,
        body: dict,
        cookie: str,
        *,
        address: str = ADDRESS,
        refuse_send: bool = False,
        spec_version: str = "2.3",
    ) -> None:
        self.app = app
        self.spec_version = spec_version
        self.path = path
        self.body = json.dumps(body).encode()
        self.cookie = cookie
        self.address = address
        self.refuse_send = refuse_send
        self.messages: list[dict] = []
        self.gone = asyncio.Event()
        self._changed = asyncio.Event()
        self._read = False

    async def run(self) -> None:
        scope = {
            "type": "http",
            "asgi": {"version": "3.0", "spec_version": self.spec_version},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "https",
            "path": self.path,
            "raw_path": self.path.encode(),
            "query_string": b"",
            "root_path": "",
            "headers": [
                (b"host", b"testserver"),
                (b"origin", BASE.encode()),
                (b"content-type", b"application/json"),
                (b"cookie", f"conversation={self.cookie}".encode()),
            ],
            "client": (self.address, 1234),
            "server": ("testserver", 443),
        }
        await self.app(scope, self._receive, self._send)

    async def _receive(self) -> dict:
        if not self._read:
            self._read = True
            return {"type": "http.request", "body": self.body, "more_body": False}
        await self.gone.wait()
        return {"type": "http.disconnect"}

    async def _send(self, message: dict) -> None:
        if self.refuse_send:
            raise OSError("the visitor has gone")
        self.messages.append(message)
        self._changed.set()

    def lines(self) -> list[dict]:
        body = b"".join(message.get("body", b"") for message in self.messages if message["type"] == "http.response.body")
        return [json.loads(line) for line in body.splitlines()]

    async def until(self, condition: Callable[[], bool]) -> None:
        async with asyncio.timeout(5):
            while not condition():
                await asyncio.sleep(0.005)
