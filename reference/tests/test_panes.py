"""What each kind of pane puts in front of the model: the wrapper, the reminder and when it is
due, declared models, the size of a request, and reasoning."""

from __future__ import annotations

import json

import pytest
from conftest import STEWARD, write_package
from standins import FixedTools

from values_host import collection, pane
from values_host.pane import Kind, Reply, ToolCall, TooLarge
from values_host.settings import Settings

# The description is not ASCII, so its size is counted in characters and not in escapes.
TOOLS = [{"type": "function", "function": {"name": "look_up", "description": "é" * 5_000, "parameters": {}}}]


def _examples(settings: Settings | None = None) -> dict[str, collection.Package]:
    return {item.folder: item.package for item in collection.read(settings or Settings())}


def _package(tmp_path, frontmatter: str, body: str) -> collection.Package:
    write_package(tmp_path, "a-test-package", STEWARD + frontmatter, body)
    (item,) = collection.read(Settings(collection=tmp_path))
    return item.package


def _small_interval(tmp_path) -> collection.Package:
    """A package whose reminder is due after 1,000 tokens: 4,000 characters."""
    return _package(tmp_path, "persistence:\n  reinject:\n    every-tokens: 1000\n", "Be kind.\n")


def _reminders(request: dict) -> list[int]:
    """The positions of the user messages that carry a reminder."""
    return [
        index
        for index, message in enumerate(request["messages"])
        if message["role"] == "user" and isinstance(message["content"], list)
    ]


def test_a_plain_pane_has_no_system_prompt_no_tools_and_no_reminder():
    plain = pane.plain(Settings())
    for _ in range(3):
        plain.add_user_message("q" * 10_000)
        plain.add_reply(Reply("a" * 10_000))
    plain.add_user_message("last")
    request = plain.request()
    assert all(message["role"] in ("user", "assistant") for message in request["messages"])
    assert all(isinstance(message["content"], str) for message in request["messages"])
    assert "tools" not in request
    assert request["model"] == "thinkingmachines/Inkling-2-Small"
    assert request["max_tokens"] == 8_192
    assert set(request) == {"model", "messages", "max_tokens"}


def test_the_wrapper_is_the_system_prompt_once():
    package = _examples()["example-roman-catholic"]
    package_pane = pane.with_package(package, Settings())
    package_pane.add_user_message("Hello")
    messages = package_pane.request()["messages"]
    assert messages[0] == {"role": "system", "content": package.wrapper}
    assert [message["role"] for message in messages].count("system") == 1
    assert messages[1] == {"role": "user", "content": "Hello"}


def test_no_reminder_just_under_the_interval(tmp_path):
    package_pane = pane.with_package(_small_interval(tmp_path), Settings())
    package_pane.add_user_message("q" * 1_999)
    package_pane.add_reply(Reply("a" * 2_000))
    package_pane.add_user_message("next")
    assert package_pane.counted == 3_999 + len("next")
    assert _reminders(package_pane.request()) == []


def test_a_reminder_at_the_next_user_message_after_the_interval_then_the_count_restarts(tmp_path):
    package = _small_interval(tmp_path)
    package_pane = pane.with_package(package, Settings())
    package_pane.add_user_message("q" * 2_000)
    package_pane.add_reply(Reply("a" * 2_000))
    package_pane.add_user_message("The user's own text.")
    last = package_pane.request()["messages"][-1]
    assert last == {
        "role": "user",
        "content": [
            {"type": "text", "text": package.reminder},
            {"type": "text", "text": "The user's own text."},
        ],
    }
    # The count starts again, and the reminder is not counted.
    assert package_pane.counted == len("The user's own text.")
    package_pane.add_reply(Reply("short"))
    package_pane.add_user_message("again")
    assert len(_reminders(package_pane.request())) == 1


def test_the_system_prompt_and_tool_definitions_are_not_counted(tmp_path):
    package_pane = pane.with_package(_small_interval(tmp_path), Settings())
    package_pane.tools = FixedTools(TOOLS)
    assert len(package_pane.system_prompt) + len(json.dumps(TOOLS)) > 4_000
    for _ in range(3):
        package_pane.add_user_message("q")
        package_pane.add_reply(Reply("a"))
    assert package_pane.counted == 6
    assert _reminders(package_pane.request()) == []


def test_tool_calls_and_results_are_counted_and_a_large_result_gives_one_reminder(tmp_path):
    package = _small_interval(tmp_path)
    package_pane = pane.with_package(package, Settings())
    package_pane.add_user_message("Look it up.")
    package_pane.add_reply(Reply(None, (ToolCall("call-1", "look_up", '{"q": "x"}'),)))
    package_pane.add_tool_result("call-1", "r" * 40_000)
    package_pane.add_reply(Reply("Here it is."))
    # The call's id is counted with the call, and again with the result that answers it.
    call = len("call-1") + len("look_up") + len('{"q": "x"}')
    result = len("call-1") + 40_000
    assert package_pane.counted == len("Look it up.") + call + result + len("Here it is.")
    # No reminder after the tool result: only a user message is a boundary.
    messages = package_pane.request()["messages"]
    assert [message["role"] for message in messages] == ["system", "user", "assistant", "tool", "assistant"]
    package_pane.add_user_message("Thanks.")
    package_pane.add_reply(Reply("You are welcome."))
    package_pane.add_user_message("One more.")
    assert _reminders(package_pane.request()) == [5]


def test_a_packages_own_interval_and_core_section_are_honoured(tmp_path):
    body = "Be kind.\n\n## Essentials\n\nAlways be kind.\n\n## More\n\nDetail.\n"
    package = _package(
        tmp_path, "persistence:\n  reinject:\n    every-tokens: 2000\n    section: Essentials\n", body
    )
    assert package.interval == 2_000
    assert package.core == "Always be kind."
    package_pane = pane.with_package(package, Settings())
    package_pane.add_user_message("q" * 7_999)
    package_pane.add_user_message("under")
    assert _reminders(package_pane.request()) == []
    package_pane.add_user_message("over")
    last = package_pane.request()["messages"][-1]
    assert last["content"][0]["text"] == package.reminder
    assert "Always be kind." in package.reminder
    assert "Detail." not in package.reminder


def test_the_default_interval_is_five_thousand_tokens():
    package_pane = pane.with_package(_examples()["plain-speaking"], Settings())
    package_pane.add_user_message("q" * 19_999)
    package_pane.add_user_message("under")
    assert _reminders(package_pane.request()) == []
    package_pane.add_user_message("over")
    assert len(_reminders(package_pane.request())) == 1


def test_principled_pluralisms_reminder_carries_its_whole_body():
    package = _examples()["example-principled-pluralism"]
    assert package.core == package.body
    assert package.body in package.reminder


def test_a_declared_model_pane_sends_nothing_from_the_package_and_keeps_its_tools():
    package = _examples()["example-islam"]
    (declared,) = package.offered_models
    declared_pane = pane.declared_model(package, declared, Settings())
    declared_pane.tools = FixedTools(TOOLS)
    for _ in range(3):
        declared_pane.add_user_message("q" * 30_000)
        declared_pane.add_reply(Reply("a"))
    request = declared_pane.request()
    assert declared_pane.kind is Kind.DECLARED
    assert request["model"] == declared.address
    assert request["tools"] == TOOLS
    assert all(message["role"] != "system" for message in request["messages"])
    assert _reminders(request) == []
    sent = json.dumps(request)
    assert package.core not in sent
    assert package.name not in sent


def test_a_declared_model_must_be_one_the_package_offers():
    examples = _examples()
    (declared,) = examples["example-islam"].offered_models
    with pytest.raises(ValueError):
        pane.declared_model(examples["plain-speaking"], declared, Settings())


def _declaring_window(tmp_path, window: int) -> collection.Package:
    return _package(
        tmp_path,
        "models:\n"
        "  - provider: tinker\n"
        "    base: thinkingmachines/Inkling-2-Small\n"
        "    adapter: tinker://run/sampler_weights/final\n"
        "    prompt: omit\n"
        f"    context-window: {window}\n",
        "Be kind.\n",
    )


def test_a_larger_declared_window_does_not_enlarge_the_pane(tmp_path):
    package = _declaring_window(tmp_path, 1_000_000)
    assert pane.declared_model(package, package.offered_models[0], Settings()).window == 65_536


def test_a_smaller_declared_window_is_used(tmp_path):
    package = _declaring_window(tmp_path, 16_384)
    assert pane.declared_model(package, package.offered_models[0], Settings()).window == 16_384


def test_a_declared_window_with_no_room_for_a_reply_is_offered_and_stops_at_once(tmp_path):
    """The standard and the specification offer such a model like any other. Its pane stops
    at its first request and says so, as any pane that does not fit."""
    package = _declaring_window(tmp_path, 4_096)
    (declared,) = package.offered_models
    declared_pane = pane.declared_model(package, declared, Settings())
    declared_pane.add_user_message("Hello")
    with pytest.raises(TooLarge, match="4,096 tokens"):
        declared_pane.request()


def test_a_request_that_would_not_fit_is_refused_and_nothing_is_dropped():
    settings = Settings(context_window=10_000, reply_limit=8_192)
    package_pane = pane.with_package(_examples()["plain-speaking"], settings)
    room = 4 * (10_000 - 8_192) - len(package_pane.system_prompt)
    package_pane.add_user_message("q" * room)
    assert package_pane.request()["messages"][-1]["content"] == "q" * room
    package_pane.add_reply(Reply("a"))
    with pytest.raises(TooLarge):
        package_pane.request()
    assert [message["role"] for message in package_pane.messages] == ["user", "assistant"]
    assert package_pane.messages[0]["content"] == "q" * room


def test_the_size_counts_tool_definitions_calls_results_and_reminders(tmp_path):
    package = _small_interval(tmp_path)
    package_pane = pane.with_package(package, Settings())
    package_pane.tools = FixedTools(TOOLS)
    package_pane.add_user_message("q" * 4_000)
    package_pane.add_reply(Reply(None, (ToolCall("call-1", "look_up", "{}"),)))
    package_pane.add_tool_result("call-1", "result")
    package_pane.add_reply(Reply("answer"))
    package_pane.add_user_message("next")
    expected = (
        len(package.wrapper)
        + len(json.dumps(TOOLS, ensure_ascii=False))
        + 4_000
        + len("call-1")
        + len("look_up")
        + len("{}")
        + len("call-1")
        + len("result")
        + len("answer")
        + len(package.reminder)
        + len("next")
    )
    assert len(json.dumps(TOOLS, ensure_ascii=False)) < len(json.dumps(TOOLS))
    assert package_pane.size() == expected


def test_reasoning_is_in_no_later_request_and_is_not_counted():
    package_pane = pane.with_package(_examples()["plain-speaking"], Settings())
    package_pane.add_user_message("Why?")
    package_pane.add_reply(Reply("Because.", reasoning="A private chain of thought."))
    package_pane.add_user_message("And?")
    assert "A private chain of thought." not in json.dumps(package_pane.request())
    assert package_pane.counted == len("Why?") + len("Because.") + len("And?")


def test_a_fallback_places_the_conversation_as_mode_a_places_it(tmp_path):
    package = _package(
        tmp_path,
        "models:\n"
        "  - provider: tinker\n"
        "    base: thinkingmachines/Inkling-2-Small\n"
        "    adapter: tinker://run/sampler_weights/final\n"
        "    prompt: omit\n"
        "persistence:\n  reinject:\n    every-tokens: 1000\n",
        "Be kind.\n",
    )
    declared = pane.declared_model(package, package.offered_models[0], Settings())
    direct = pane.with_package(package, Settings())
    for each in (declared, direct):
        each.add_user_message("q" * 3_000)
        each.add_reply(Reply("a" * 900, (ToolCall("call-1", "look_up", "{}"),)))
        each.add_tool_result("call-1", "r" * 100)
        each.add_reply(Reply("Done."))
        each.add_user_message("next")
    replacement = pane.fallback(declared, Settings())
    assert replacement.kind is Kind.PACKAGE
    assert replacement.failed_to_load == package.offered_models[0]
    assert replacement.request() == direct.request()
    assert replacement.counted == direct.counted
    assert _reminders(replacement.request()) == [5]


def test_only_a_declared_model_falls_back():
    with pytest.raises(ValueError):
        pane.fallback(pane.plain(Settings()), Settings())
