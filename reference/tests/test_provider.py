"""The provider client: what it sends, what it reads from an answer, and how a request fails."""

from __future__ import annotations

import asyncio
import copy

import httpx2
import pytest
import standins
from standins import KEY, StandInModel, Step, in_order, not_found, refusal, reply

from values_host import pane, provider
from values_host.pane import Reply, ToolCall
from values_host.provider import MissingKey, NotFound, ProviderError, Usage
from values_host.settings import Settings

ENDPOINT = "https://tinker.thinkingmachines.dev/services/tinker-prod/oai/api/v1/chat/completions"


def _complete(step: Step, body: dict | None = None, deadline: float = 5.0) -> tuple[provider.Answer, StandInModel]:
    model = StandInModel(in_order(step))
    body = body or {"model": "a-model", "messages": [{"role": "user", "content": "Hello"}], "max_tokens": 10}

    async def main() -> provider.Answer:
        async with provider.Provider(KEY, deadline, transport=model) as client:
            return await client.complete(body)

    return asyncio.run(main()), model


def _failure(step: Step, deadline: float = 5.0) -> ProviderError:
    with pytest.raises(ProviderError) as raised:
        _complete(step, deadline=deadline)
    return raised.value


def test_the_request_is_sent_as_the_pane_built_it_with_the_key_and_a_client_name_of_its_own():
    plain = pane.plain(Settings())
    plain.add_user_message("Hello")
    body = plain.request()
    _, model = _complete(reply(), body)
    (received,) = model.received
    assert (received.method, received.url) == ("POST", ENDPOINT)
    assert received.body == body
    assert received.headers["authorization"] == f"Bearer {KEY}"
    assert received.headers["user-agent"] == "values-host/0.1.0"


def test_the_reply_its_tool_calls_its_reasoning_and_its_usage_are_read():
    call = {"id": "call-1", "type": "function", "function": {"name": "look_up", "arguments": '{"q": "x"}'}}
    answer, _ = _complete(
        reply("Text", reasoning="Thinking", tool_calls=[call], finish="tool_calls", input=120, cached=64, output=30)
    )
    assert answer.reply == Reply("Text", (ToolCall("call-1", "look_up", '{"q": "x"}'),), "Thinking")
    assert answer.usage == Usage(input=120, cached_input=64, output=30)
    assert answer.finish == "tool_calls"


def test_what_may_be_missing_or_null_reads_as_none():
    step = reply(None)
    step.body["choices"][0]["message"]["tool_calls"] = None
    answer, _ = _complete(step)
    assert answer.reply == Reply(None, (), None)


def _broken(change) -> Step:
    step = reply()
    body = copy.deepcopy(step.body)
    change(body)
    return Step(body=body)


def _message(body: dict) -> dict:
    return body["choices"][0]["message"]


BROKEN = {
    "no choices": lambda body: body.pop("choices"),
    "two choices": lambda body: body["choices"].append(body["choices"][0]),
    "a content that is not text": lambda body: _message(body).update(content=["An answer."]),
    "a reasoning that is not text": lambda body: _message(body).update(reasoning_content=7),
    "an unknown finish": lambda body: body["choices"][0].update(finish_reason="eos"),
    "no finish": lambda body: body["choices"][0].pop("finish_reason"),
    "a tool call of another type": lambda body: _message(body).update(
        tool_calls=[{"id": "c", "type": "web", "function": {"name": "n", "arguments": "{}"}}]
    ),
    "a tool call's arguments as an object": lambda body: _message(body).update(
        tool_calls=[{"id": "c", "type": "function", "function": {"name": "n", "arguments": {}}}]
    ),
    "no usage": lambda body: body.pop("usage"),
    "no cached count": lambda body: body["usage"].pop("prompt_tokens_details"),
    "a count that is true": lambda body: body["usage"].update(prompt_tokens=True),
    "a count that is a fraction": lambda body: body["usage"].update(completion_tokens=2.5),
    "more cached input than input": lambda body: body["usage"]["prompt_tokens_details"].update(cached_tokens=101),
    "not an object": lambda body: body.clear() or body.update(choices="none"),
}


@pytest.mark.parametrize("change", BROKEN.values(), ids=BROKEN.keys())
def test_an_answer_not_in_the_form_the_host_reads_is_a_failure(change):
    error = _failure(_broken(change))
    assert str(error).startswith("The model's provider sent an answer this host cannot read: ")


def test_an_answer_that_is_not_json_is_a_failure():
    assert str(_failure(Step(body="<html>Hello</html>"))) == "The model's provider sent an answer that is not JSON."


def test_a_404_is_not_found_with_the_providers_words():
    error = _failure(not_found())
    assert isinstance(error, NotFound)
    assert str(error) == "The model's provider refused the request (HTTP 404): Weights not found"


def test_a_refusal_gives_the_providers_words():
    error = _failure(refusal(400, "The request is longer than the model's context window."))
    assert not isinstance(error, NotFound)
    assert str(error) == (
        "The model's provider refused the request (HTTP 400): The request is longer than the model's context window."
    )


def test_a_refusal_that_is_not_json_gives_its_text_cut_to_a_length():
    error = _failure(Step(status=403, body="error code: 1010" + "x" * 5_000))
    assert str(error) == "The model's provider refused the request (HTTP 403): error code: 1010" + "x" * 984


def test_a_request_not_answered_within_the_deadline_has_failed_and_is_cut_off():
    model = StandInModel(in_order(standins.silent()))

    async def main() -> None:
        async with provider.Provider(KEY, 0.05, transport=model) as client:
            await client.complete({"model": "a-model", "messages": []})

    with pytest.raises(ProviderError) as raised:
        asyncio.run(main())
    assert str(raised.value) == "The model did not answer within 0.05 seconds."
    assert len(model.cancelled) == 1


def test_a_provider_that_cannot_be_reached_is_a_failure():
    error = _failure(Step(error=httpx2.ConnectError("no route")))
    assert str(error) == "The model's provider could not be reached (ConnectError)."


def test_the_key_is_read_from_the_environment():
    assert provider.key_from_environment({"TINKER_API_KEY": "a-key"}) == "a-key"


@pytest.mark.parametrize("environ", [{}, {"TINKER_API_KEY": ""}, {"TINKER_API_KEY": "  "}, {"TINKER_API_KEY": "a-key\n"}])
def test_without_a_usable_key_the_host_does_not_start_and_says_what_is_missing(environ):
    with pytest.raises(MissingKey) as raised:
        provider.key_from_environment(environ)
    assert str(raised.value).startswith("TINKER_API_KEY ")
    assert "a-key" not in str(raised.value)
