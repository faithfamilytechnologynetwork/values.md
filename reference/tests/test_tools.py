"""A package's tool servers: connecting each kind through the SDK, the round trip in a turn, the
deadlines, and every way a server ends up not connected. The servers are stand-ins run by the
SDK's own server in this process, reached through the host's backend over a stand-in network."""

from __future__ import annotations

import asyncio
import contextlib
import json

import mcp_types
import pytest
from conftest import COLLECTION, STEWARD, tool_package, write_package
from standins import (
    PRIVATE_V4,
    PUBLIC_V4,
    SERVER_NAME,
    Network,
    StandInModel,
    asking,
    in_order,
    network_for,
    not_answering,
    redirecting,
    reply,
    tool_server,
)

import standins
from values_host import collection, pane, tools, turn
from values_host.collection import DeclaredServer
from values_host.pane import Pane, ToolCall
from values_host.settings import Settings
from values_host.turn import Outcome

QUICK = Settings(model_deadline=5, turn_deadline=10, tool_connect_deadline=5, tool_call_deadline=5)
STAND_IN_TOOLS = ["look_up", "wait", "capabilities", "picture", "fail"]


async def _turn(panes: list[Pane], text: str, model: StandInModel, settings: Settings = QUICK) -> list[Outcome]:
    async with standins.provider(model, settings) as client:
        return [outcome async for outcome in turn.run(panes, text, provider=client, settings=settings)]


def test_the_declared_servers_are_read_in_order_and_a_remote_server_with_no_type_is_http(tmp_path):
    package = tool_package(
        tmp_path,
        {
            "first": {"url": "https://one.example/mcp"},
            "second": {"type": "sse", "url": "https://two.example/sse", "ignored": True},
            "local": {"command": "run-it", "args": ["--fast"], "type": "stdio"},
        },
    )
    assert package.servers == (
        DeclaredServer("first", "https://one.example/mcp", "http", None, ()),
        DeclaredServer("second", "https://two.example/sse", "sse", None, ()),
        DeclaredServer("local", None, None, "run-it", ("--fast",)),
    )


def test_the_islam_example_declares_ansari():
    package = {item.folder: item.package for item in collection.read(Settings())}["example-islam"]
    assert package.servers == (DeclaredServer("ansari", "https://mcp.ansari.chat/mcp", "http", None, ()),)


@pytest.mark.parametrize(("kind", "declared"), [("http", {"type": "http"}), ("http", {}), ("sse", {"type": "sse"})])
def test_a_server_of_each_type_is_connected_and_its_tools_offered(tmp_path, kind, declared):
    async def main():
        async with tool_server(kind) as server:
            network = network_for(server)
            package = tool_package(tmp_path, {"stand-in": {**declared, "url": server.url}})
            toolbox = await standins.connected(package, QUICK, network.backend(), quota=standins.Uncounted())
            try:
                return toolbox.statuses, toolbox.definitions, toolbox.lines, network
            finally:
                await toolbox.aclose()

    statuses, definitions, lines, network = asyncio.run(main())
    assert [(status.server.name, status.connected, status.reason) for status in statuses] == [("stand-in", True, None)]
    assert [definition["function"]["name"] for definition in definitions] == STAND_IN_TOOLS
    look_up = definitions[0]
    assert look_up["type"] == "function"
    assert look_up["function"]["description"] == "Looks a question up in the stand-in's sources."
    assert look_up["function"]["parameters"]["properties"]["question"]["type"] == "string"
    url = f"https://{SERVER_NAME}/{'sse' if kind == 'sse' else 'mcp'}"
    assert lines == [f"Questions in this pane may be sent to the tool server stand-in, at {url}."]
    assert set(network.tls) == {SERVER_NAME}
    assert set(network.connected) == {(PUBLIC_V4, 443)}


def test_the_host_offers_a_server_no_capabilities_and_names_itself(tmp_path):
    async def main():
        async with tool_server("http") as server:
            package = tool_package(tmp_path, {"stand-in": {"url": server.url}})
            toolbox = await standins.connected(package, QUICK, network_for(server).backend(), quota=standins.Uncounted())
            try:
                return await toolbox.call(ToolCall("call-1", "capabilities", "{}"))
            finally:
                await toolbox.aclose()

    use = asyncio.run(main())
    assert not use.failed
    assert json.loads(use.result) == {"client": "values-host", "capabilities": {}}


def test_making_a_toolbox_connects_nothing_and_only_the_first_connect_does(tmp_path):
    async def main():
        async with tool_server("http") as server:
            network = network_for(server)
            package = tool_package(tmp_path, {"stand-in": {"url": server.url}, "local": {"command": "run-it"}})
            toolbox = tools.Toolbox(package, QUICK, network.backend(), quota=standins.Uncounted())
            await asyncio.sleep(0.05)
            before = (list(network.lookups), len(standins.holding()), toolbox.statuses, toolbox.lines, toolbox.definitions)
            await toolbox.connect()
            first = standins.holding()
            await toolbox.connect()
            second = standins.holding()
            await toolbox.aclose()
            # A toolbox that was never connected has nothing to close.
            await tools.Toolbox(package, QUICK, network.backend(), quota=standins.Uncounted()).aclose()
            return before, first, second, toolbox.lines

    (lookups, held, statuses, lines, definitions), first, second, after = asyncio.run(main())
    local = "The local tool server local was not started: this host starts no local server."
    assert (lookups, held, definitions) == ([], 0, [])
    assert [(status.connected, status.reason) for status in statuses] == [(False, None), (False, None)]
    assert lines == ["Questions in this pane may be sent to the tool server stand-in, at https://tools.example/mcp.", local]
    assert len(first) == 1 and second == first
    assert after == ["The tool server stand-in, at https://tools.example/mcp, is not connected: its connection was closed.", local]


@pytest.mark.parametrize("kind", ["http", "sse"])
def test_connecting_that_is_given_up_ends_only_once_the_connection_is_closed(tmp_path, kind):
    async def main():
        async with tool_server(kind) as server:
            network = network_for(server)
            package = tool_package(tmp_path, {"stand-in": {"type": kind, "url": server.url}})
            toolbox = tools.Toolbox(package, QUICK, network.backend(), quota=standins.Uncounted())
            connecting = asyncio.create_task(toolbox.connect())
            while not (holding := standins.holding()):
                await asyncio.sleep(0)
            connecting.cancel()
            with pytest.raises(asyncio.CancelledError):
                await connecting
            return [task.done() for task in holding], len(server.calls), toolbox.statuses[0]

    closed, calls, status = asyncio.run(main())
    assert (closed, calls) == ([True], 0)
    assert (status.connected, status.reason) == (False, "its connection was closed.")


def test_connecting_that_is_given_up_closes_the_servers_already_connected_too(tmp_path):
    """One server is connected and the other does not answer. The second is let go at the connect
    deadline, and closing again afterwards does nothing."""
    settings = Settings(model_deadline=5, turn_deadline=10, tool_connect_deadline=0.5)

    async def main():
        async with tool_server("http") as quick, tool_server(app=not_answering()) as silent:
            network = Network(
                {SERVER_NAME: [[PUBLIC_V4]], "second.example": [["93.184.216.35"]]},
                servers={PUBLIC_V4: quick.path, "93.184.216.35": silent.path},
            )
            package = tool_package(tmp_path, {"first": {"url": quick.url}, "second": {"url": "https://second.example/mcp"}})
            toolbox = tools.Toolbox(package, settings, network.backend(), quota=standins.Uncounted())
            connecting = asyncio.create_task(toolbox.connect())
            async with asyncio.timeout(5):
                while not toolbox.statuses[0].connected:
                    await asyncio.sleep(0)
            both = len(standins.holding())
            connecting.cancel()
            with pytest.raises(asyncio.CancelledError):
                await connecting
            left = len(standins.holding())
            await toolbox.aclose()
            return both, left, [status.connected for status in toolbox.statuses]

    assert asyncio.run(main()) == (2, 0, [False, False])


def test_a_connection_that_does_not_close_is_dropped_at_the_deadline(tmp_path, monkeypatch):
    """Closing waits at most the connect deadline, then drops the connection. Closing it again,
    as when its conversation is let go later, does nothing."""
    settings = Settings(model_deadline=5, turn_deadline=10, tool_connect_deadline=0.5)
    session_on = tools._Connection._session_on

    async def slow_to_leave(self, stack):
        session = await session_on(self, stack)
        stack.push_async_callback(asyncio.sleep, 30)
        return session

    monkeypatch.setattr(tools._Connection, "_session_on", slow_to_leave)

    async def main():
        async with tool_server("http") as server:
            package = tool_package(tmp_path, {"stand-in": {"url": server.url}})
            toolbox = await standins.connected(package, settings, network_for(server).backend(), quota=standins.Uncounted())
            (task,) = standins.holding()
            async with asyncio.timeout(5):
                await toolbox.aclose()
            dropped = task.cancelled()
            await toolbox.aclose()
            return dropped, toolbox.statuses[0]

    dropped, status = asyncio.run(main())
    assert dropped
    assert (status.connected, status.reason) == (False, "its connection was closed.")


@pytest.mark.parametrize("kind", ["http", "sse"])
def test_a_tool_round_trip_in_a_turn(tmp_path, kind):
    """The model's call reaches the server, and the result goes back to the model only as a tool
    result. Both are kept: in the turn's outcome, the pane's conversation and what was sent.
    Nothing is asked of anyone before the call."""

    async def main():
        async with tool_server(kind) as server:
            package = tool_package(tmp_path, {"stand-in": {"type": kind, "url": server.url}})
            toolbox = await standins.connected(package, QUICK, network_for(server).backend(), quota=standins.Uncounted())
            try:
                panes = [pane.with_package(package, QUICK)]
                panes[0].tools = toolbox
                model = StandInModel(in_order(asking(("look_up", '{"question": "What is a promise?"}')), reply("Built.")))
                outcomes = await _turn(panes, "Hello", model)
                return server.calls, model, outcomes, panes[0]
            finally:
                await toolbox.aclose()

    calls, model, (outcome,), package_pane = asyncio.run(main())
    result = "The stand-in's sources say: What is a promise?"
    assert calls == [{"tool": "look_up", "question": "What is a promise?"}]
    assert outcome.reply.content == "Built."
    (use,) = outcome.tool_uses
    assert (use.call.name, use.result, use.failed, use.server) == ("look_up", result, False, "stand-in")
    first, second = (received.body for received in model.received)
    assert [definition["function"]["name"] for definition in first["tools"]] == STAND_IN_TOOLS
    assert second["messages"][-1] == {"role": "tool", "tool_call_id": "call-1", "content": result}
    assert second["messages"][0] == {"role": "system", "content": package_pane.package.wrapper}
    assert result not in second["messages"][0]["content"]
    assert package_pane.last_request == second
    assert {"role": "tool", "tool_call_id": "call-1", "content": result} in package_pane.messages


@pytest.mark.parametrize("kind", ["http", "sse"])
def test_the_ninth_call_to_a_server_stops_the_turn(tmp_path, kind):
    async def main():
        async with tool_server(kind) as server:
            package = tool_package(tmp_path, {"stand-in": {"type": kind, "url": server.url}})
            toolbox = await standins.connected(package, QUICK, network_for(server).backend(), quota=standins.Uncounted())
            try:
                panes = [pane.with_package(package, QUICK)]
                panes[0].tools = toolbox
                nine = asking(*[("look_up", json.dumps({"question": f"Q{number}"})) for number in range(9)])
                outcomes = await _turn(panes, "Hello", StandInModel(in_order(nine, reply())))
                return server.calls, outcomes
            finally:
                await toolbox.aclose()

    calls, (outcome,) = asyncio.run(main())
    assert [call["question"] for call in calls] == [f"Q{number}" for number in range(8)]
    assert outcome.stopped == "The model asked for more than 8 tool calls, the most a pane may make in one turn."


@pytest.mark.parametrize("kind", ["http", "sse"])
def test_a_call_with_no_answer_within_the_deadline_is_reported_to_the_model_as_failed(tmp_path, kind):
    settings = Settings(model_deadline=5, turn_deadline=10, tool_connect_deadline=5, tool_call_deadline=0.2)

    async def main():
        async with tool_server(kind) as server:
            package = tool_package(tmp_path, {"stand-in": {"type": kind, "url": server.url}})
            toolbox = await standins.connected(package, settings, network_for(server).backend(), quota=standins.Uncounted())
            try:
                panes = [pane.with_package(package, settings)]
                panes[0].tools = toolbox
                model = StandInModel(in_order(asking(("wait", "{}")), reply("I could not reach my source.")))
                outcomes = await _turn(panes, "Hello", model, settings)
                return model, outcomes
            finally:
                await toolbox.aclose()

    model, (outcome,) = asyncio.run(main())
    failure = "The call failed: the tool did not answer within 0.2 seconds."
    (use,) = outcome.tool_uses
    assert (use.result, use.failed) == (failure, True)
    assert model.received[1].body["messages"][-1] == {"role": "tool", "tool_call_id": "call-1", "content": failure}
    assert outcome.reply.content == "I could not reach my source."


def test_a_tool_that_reports_an_error_is_reported_as_failed(tmp_path):
    async def main():
        async with tool_server("http") as server:
            package = tool_package(tmp_path, {"stand-in": {"url": server.url}})
            quota = standins.Uncounted()
            toolbox = await standins.connected(package, QUICK, network_for(server).backend(), quota=quota)
            try:
                return [
                    await toolbox.call(ToolCall("call-1", "fail", "{}")),
                    await toolbox.call(ToolCall("call-2", "look_up", "not json")),
                    await toolbox.call(ToolCall("call-3", "look_up", "[1, 2]")),
                    await toolbox.call(ToolCall("call-4", "invented", "{}")),
                    await toolbox.call(ToolCall("call-5", "look_up", "{}")),
                ], server.calls, quota.taken, server.url
            finally:
                await toolbox.aclose()

    uses, calls, taken, url = asyncio.run(main())
    assert all(use.failed for use in uses)
    # The calls sent to the server are counted against its daily number, by its address; the
    # three refused before they were sent are not.
    assert taken == [url, url]
    fail, not_json, not_object, invented, missing = (use.result for use in uses)
    # The SDK's server sends its own words for an error in a tool, not the error's.
    assert fail == "The tool reported an error: Error executing tool fail"
    assert not_json == "The call failed: its arguments are not a JSON object."
    assert not_object == "The call failed: its arguments are not a JSON object."
    assert invented == "The call failed: no tool named 'invented' is offered."
    # The server refuses a call without its required argument, and that is a failure too.
    assert missing.startswith("The tool reported an error: "), missing
    assert [call["tool"] for call in calls] == ["fail"]


def _not_connected(
    tmp_path, network: Network, settings: Settings = QUICK, kind: str = "http", app=None
) -> str:
    """Connects a package declaring one server, which runs `app` when one is given, then runs a
    turn in its pane, which goes on without tools. Gives why the server is not connected."""
    url = f"https://{SERVER_NAME}/mcp"

    async def main():
        async with contextlib.AsyncExitStack() as stack:
            if app is not None:
                server = await stack.enter_async_context(tool_server(app=app))
                network.servers[PUBLIC_V4] = server.path
            package = tool_package(tmp_path, {"stand-in": {"type": kind, "url": url}})
            toolbox = await standins.connected(package, settings, network.backend(), quota=standins.Uncounted())
            try:
                panes = [pane.with_package(package, settings)]
                panes[0].tools = toolbox
                model = StandInModel(in_order(reply("Without tools.")))
                outcomes = await _turn(panes, "Hello", model, settings)
                return toolbox.statuses, toolbox.lines, model, outcomes
            finally:
                await toolbox.aclose()

    (status,), lines, model, (outcome,) = asyncio.run(main())
    assert not status.connected
    assert outcome.reply.content == "Without tools."
    assert "tools" not in model.received[0].body
    assert lines == [f"The tool server stand-in, at {url}, is not connected: {status.reason}"]
    return status.reason


def test_a_server_that_cannot_be_reached_is_not_connected_and_the_pane_goes_on(tmp_path):
    network = Network({SERVER_NAME: [[PUBLIC_V4]]}, unreachable=(PUBLIC_V4,))
    assert _not_connected(tmp_path, network) == "it could not be reached (ConnectError)."


@pytest.mark.parametrize("kind", ["http", "sse"])
def test_a_server_that_does_not_answer_within_the_connect_deadline_is_not_connected(tmp_path, kind):
    settings = Settings(model_deadline=5, turn_deadline=10, tool_connect_deadline=0.2)
    network = Network({SERVER_NAME: [[PUBLIC_V4]]})
    reason = _not_connected(tmp_path, network, settings, kind, app=not_answering())
    assert reason == "it did not connect and list its tools within 0.2 seconds."


@pytest.mark.parametrize("address", ["127.0.0.1", "::1", PRIVATE_V4, "169.254.169.254", "::ffff:127.0.0.1"])
def test_a_server_whose_name_resolves_to_this_machine_or_a_private_network_is_not_connected(tmp_path, address):
    network = Network({SERVER_NAME: [[address]]})
    reason = _not_connected(tmp_path, network)
    assert reason == f"{SERVER_NAME} resolves to {address}, which is not on the public internet."
    assert network.connected == []


def test_a_server_whose_name_resolves_to_a_public_address_of_this_machine_is_not_connected(tmp_path):
    network = Network({SERVER_NAME: [[PUBLIC_V4]]}, own=(PUBLIC_V4,))
    reason = _not_connected(tmp_path, network)
    assert reason == f"{SERVER_NAME} resolves to {PUBLIC_V4}, an address of this machine."
    assert network.connected == []


@pytest.mark.parametrize("kind", ["http", "sse"])
@pytest.mark.parametrize("location", ["/mcp/", f"https://{SERVER_NAME}/elsewhere", "https://other.example/mcp"])
def test_a_server_that_redirects_is_not_connected(tmp_path, kind, location):
    network = Network({SERVER_NAME: [[PUBLIC_V4]]})
    reason = _not_connected(tmp_path, network, kind=kind, app=redirecting(location))
    assert reason == f"{SERVER_NAME} answered with a redirect (HTTP 307), which this host does not follow."
    assert network.lookups == [SERVER_NAME]


def test_a_local_server_is_not_started_and_the_pane_says_so(tmp_path):
    network = Network({})
    package = tool_package(tmp_path, {"local-one": {"command": "python3", "args": ["-c", "raise SystemExit(1)"]}})

    async def main():
        toolbox = await standins.connected(package, QUICK, network.backend(), quota=standins.Uncounted())
        try:
            return toolbox.statuses, toolbox.lines, toolbox.definitions
        finally:
            await toolbox.aclose()

    (status,), lines, definitions = asyncio.run(main())
    assert not status.connected
    assert lines == ["The local tool server local-one was not started: this host starts no local server."]
    assert definitions == []
    assert network.lookups == []


def test_a_pane_whose_package_has_no_server_says_nothing_about_tools(tmp_path):
    write_package(tmp_path, "no-tools", STEWARD, "Be kind.\n")
    (listing,) = collection.read(Settings(collection=tmp_path))

    async def main():
        toolbox = await standins.connected(listing.package, QUICK, Network({}).backend(), quota=standins.Uncounted())
        return toolbox.lines, toolbox.definitions

    assert asyncio.run(main()) == ([], [])


def test_a_package_with_skills_and_references_activates_with_both_ignored_and_its_remote_tool_working(tmp_path):
    """The Roman Catholic example has a skill and reference texts. Copied with a remote server
    added, it is activated with its prompt complete, nothing from either folder is sent, and the
    tool works."""
    source = COLLECTION / "example-roman-catholic"
    assert (source / "skills").is_dir() and (source / "references").is_dir()
    copy = tmp_path / "example-roman-catholic"
    for path in sorted(source.rglob("*")):
        target = copy / path.relative_to(source)
        if path.is_dir():
            target.mkdir(parents=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(path.read_bytes())
    extra_texts = [
        path.read_text(encoding="utf-8").strip()
        for folder in ("skills", "references")
        for path in sorted((source / folder).rglob("*"))
        if path.is_file()
    ]

    async def main():
        async with tool_server("http") as server:
            (copy / ".mcp.json").write_text(json.dumps({"mcpServers": {"stand-in": {"url": server.url}}}))
            (listing,) = collection.read(Settings(collection=tmp_path))
            assert listing.package is not None, listing.rules
            toolbox = await standins.connected(listing.package, QUICK, network_for(server).backend(), quota=standins.Uncounted())
            try:
                panes = [pane.with_package(listing.package, QUICK)]
                panes[0].tools = toolbox
                model = StandInModel(in_order(asking(("look_up", '{"question": "Lent"}')), reply("Built.")))
                await _turn(panes, "Hello", model)
                return listing.package, model, server.calls
            finally:
                await toolbox.aclose()

    package, model, calls = asyncio.run(main())
    first = model.received[0].body
    assert first["messages"][0] == {"role": "system", "content": package.wrapper}
    assert package.body in package.wrapper
    sent = json.dumps([received.body for received in model.received], ensure_ascii=False)
    assert extra_texts and all(text[:200] not in sent for text in extra_texts)
    assert calls == [{"tool": "look_up", "question": "Lent"}]


def test_of_two_servers_offering_a_tool_of_one_name_the_first_declared_answers(tmp_path):
    async def main():
        async with tool_server("http") as first, tool_server("sse") as second:
            network = Network(
                {SERVER_NAME: [[PUBLIC_V4]], "second.example": [["93.184.216.35"]]},
                servers={PUBLIC_V4: first.path, "93.184.216.35": second.path},
            )
            package = tool_package(
                tmp_path,
                {
                    "first": {"url": first.url},
                    "second": {"type": "sse", "url": "https://second.example/sse"},
                },
            )
            toolbox = await standins.connected(package, QUICK, network.backend(), quota=standins.Uncounted())
            try:
                use = await toolbox.call(ToolCall("call-1", "look_up", '{"question": "Which?"}'))
                return toolbox.definitions, use, first.calls, second.calls
            finally:
                await toolbox.aclose()

    definitions, use, first_calls, second_calls = asyncio.run(main())
    assert [definition["function"]["name"] for definition in definitions] == STAND_IN_TOOLS
    assert use.server == "first"
    assert (len(first_calls), second_calls) == (1, [])


def test_a_server_whose_connection_drops_is_shown_as_not_connected_and_its_tools_are_withdrawn(tmp_path):
    async def main():
        async with tool_server("http") as server:
            network = network_for(server)
            package = tool_package(tmp_path, {"stand-in": {"url": server.url}})
            toolbox = await standins.connected(package, QUICK, network.backend(), quota=standins.Uncounted())
        # The server is gone, and so is the way to it.
        network.unreachable = (PUBLIC_V4,)
        try:
            use = await toolbox.call(ToolCall("call-1", "look_up", '{"question": "Still there?"}'))
            for _ in range(100):
                if not toolbox.statuses[0].connected:
                    break
                await asyncio.sleep(0.01)
            return use, toolbox.statuses, toolbox.definitions
        finally:
            await toolbox.aclose()

    use, (status,), definitions = asyncio.run(main())
    assert use.failed and use.result.startswith("The call failed: ")
    assert not status.connected
    assert status.reason == "the connection dropped: it could not be reached (ConnectError)."
    assert definitions == []


def _result(*content, structured=None) -> mcp_types.CallToolResult:
    return mcp_types.CallToolResult(content=list(content), structured_content=structured)


def test_every_block_that_is_text_goes_back_to_the_model_and_the_rest_is_named():
    text = mcp_types.TextContent(type="text", text="A verse.")
    image = mcp_types.ImageContent(type="image", data="aW1hZ2U=", mime_type="image/png")
    audio = mcp_types.AudioContent(type="audio", data="YXVkaW8=", mime_type="audio/wav")
    link = mcp_types.ResourceLink(type="resource_link", name="tafsir", uri="https://example.org/tafsir/4-101")
    as_text = mcp_types.EmbeddedResource(
        type="resource", resource=mcp_types.TextResourceContents(uri="https://example.org/a", text="Embedded text.")
    )
    as_data = mcp_types.EmbeddedResource(
        type="resource",
        resource=mcp_types.BlobResourceContents(uri="https://example.org/b", blob="ZGF0YQ==", mime_type="application/pdf"),
    )
    assert tools.result_text(_result(text, image, audio, link, as_text, as_data)) == "\n".join(
        [
            "A verse.",
            "[The tool sent an image (image/png), which this host cannot pass on as text.]",
            "[The tool sent audio (audio/wav), which this host cannot pass on as text.]",
            "[A link to the resource tafsir, which this host does not open: https://example.org/tafsir/4-101]",
            "Embedded text.",
            "[The tool sent a resource of binary data (application/pdf), which this host cannot pass on as text.]",
        ]
    )


def test_structured_content_goes_back_as_json_only_when_no_block_is_text():
    text = mcp_types.TextContent(type="text", text='{"verse": "4:101"}')
    image = mcp_types.ImageContent(type="image", data="aW1hZ2U=", mime_type="image/png")
    assert tools.result_text(_result(structured={"verse": "4:101", "note": "é"})) == '{"verse": "4:101", "note": "é"}'
    assert tools.result_text(_result(image, structured={"verse": "4:101"})) == "\n".join(
        ["[The tool sent an image (image/png), which this host cannot pass on as text.]", '{"verse": "4:101"}']
    )
    assert tools.result_text(_result(text, structured={"verse": "4:101"})) == '{"verse": "4:101"}'


def test_a_result_with_an_image_from_a_server_is_named_in_what_goes_back(tmp_path):
    async def main():
        async with tool_server("http") as server:
            package = tool_package(tmp_path, {"stand-in": {"url": server.url}})
            toolbox = await standins.connected(package, QUICK, network_for(server).backend(), quota=standins.Uncounted())
            try:
                return await toolbox.call(ToolCall("call-1", "picture", "{}"))
            finally:
                await toolbox.aclose()

    use = asyncio.run(main())
    assert not use.failed
    assert use.result == "A picture follows.\n[The tool sent an image (image/png), which this host cannot pass on as text.]"
