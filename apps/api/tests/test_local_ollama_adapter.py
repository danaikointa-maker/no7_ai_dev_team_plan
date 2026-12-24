"""Local model adapter: no HTTP calls leave the loopback transport boundary."""

import importlib
from unittest.mock import patch

import pytest


@pytest.fixture
def adapter():
    try:
        return importlib.import_module("no7_api.local_ollama_adapter")
    except ModuleNotFoundError as error:
        if error.name != "no7_api.local_ollama_adapter":
            raise
        pytest.fail("local Ollama adapter not implemented")


def test_disabled_refuses_before_any_network(adapter):
    with patch.object(adapter, "HTTPConnection") as connection:
        with pytest.raises(adapter.LocalModelError, match="local_model_disabled"):
            adapter.generate_advice("test")
    connection.assert_not_called()


@pytest.mark.parametrize("prompt", ["", " ", "x" * 8193])
def test_invalid_input_refused_before_network(adapter, prompt):
    with patch.object(adapter, "HTTPConnection") as connection:
        with pytest.raises(adapter.LocalModelError, match="invalid_prompt"):
            adapter.generate_advice(prompt, enabled=True)
    connection.assert_not_called()


def test_success_is_advisory_and_uses_only_pinned_local_model(adapter):
    with patch.object(adapter, "request_json") as request:
        request.side_effect = [
            {"models": [{"name": "qwen3.5:4b"}]},
            {"model": "qwen3.5:4b", "done": True, "done_reason": "stop", "response": "Advice"},
        ]
        result = adapter.generate_advice("Synthetic request", enabled=True)
    assert result == {"text": "Advice", "model": "qwen3.5:4b", "state": "advisory_only"}
    assert request.call_args_list[0].args == ("/api/tags",)
    assert request.call_args_list[1].args[0] == "/api/generate"
    assert request.call_args_list[1].args[1]["stream"] is False


@pytest.mark.parametrize("entry", [{"name": "other"}, {"name": "qwen3.5:4b", "remote_host": "x"}])
def test_missing_or_cloud_model_stops_before_inference(adapter, entry):
    with patch.object(adapter, "request_json", return_value={"models": [entry]}) as request:
        with pytest.raises(adapter.LocalModelError, match="local_model_unavailable"):
            adapter.generate_advice("test", enabled=True)
    assert request.call_count == 1


def test_http_is_loopback_only_and_never_follows_redirect(adapter):
    with patch.object(adapter, "HTTPConnection") as connection:
        connection.return_value.getresponse.return_value.status = 302
        with pytest.raises(adapter.LocalModelError, match="local_model_unavailable"):
            adapter.request_json("/api/tags")
    assert connection.call_args.args == ("127.0.0.1", 11434)
    connection.return_value.close.assert_called_once()


@pytest.mark.parametrize("body", [b"not-json", b"[]", b"x" * (256 * 1024 + 1)])
def test_invalid_http_body_is_rejected_and_connection_closed(adapter, body):
    with patch.object(adapter, "HTTPConnection") as connection:
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = body
        with pytest.raises(adapter.LocalModelError, match="local_model_invalid_response"):
            adapter.request_json("/api/tags")
    response.read.assert_called_once_with(adapter.MAX_RESPONSE_BYTES + 1)
    connection.return_value.close.assert_called_once()


@pytest.mark.parametrize(
    "response",
    [
        {"model": "other", "done": True, "done_reason": "stop", "response": "answer"},
        {"model": "qwen3.5:4b", "done": False, "done_reason": "stop", "response": "answer"},
        {"model": "qwen3.5:4b", "done": True, "done_reason": "length", "response": "answer"},
        {"model": "qwen3.5:4b", "done": True, "done_reason": "stop", "response": " "},
        {"model": "qwen3.5:4b", "done": True, "done_reason": "stop", "response": "x" * 16385},
    ],
)
def test_incomplete_or_invalid_model_output_is_not_returned(adapter, response):
    with patch.object(adapter, "request_json") as request:
        request.side_effect = [{"models": [{"name": adapter.MODEL}]}, response]
        with pytest.raises(adapter.LocalModelError, match="local_model_invalid_response"):
            adapter.generate_advice("synthetic request", enabled=True)
    assert request.call_count == 2


def test_duplicate_model_matches_refused_before_generation(adapter):
    with patch.object(
        adapter, "request_json", return_value={"models": [{"name": adapter.MODEL}] * 2}
    ) as request:
        with pytest.raises(adapter.LocalModelError, match="local_model_unavailable"):
            adapter.generate_advice("synthetic request", enabled=True)
    request.assert_called_once_with("/api/tags")
