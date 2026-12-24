import importlib.util
import json
from pathlib import Path
from unittest.mock import call, patch

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "ollama_check.py"
MODEL = "qwen3.5:4b"


@pytest.fixture
def cli():
    assert SCRIPT.is_file(), "No7's local Ollama check is missing"
    spec = importlib.util.spec_from_file_location("ollama_check", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_preflight_checks_version_and_model_without_inference(cli, capsys):
    with patch.object(
        cli,
        "request_json",
        side_effect=[
            {"version": "test"},
            {
                "models": [{"name": MODEL}],
            },
        ],
    ) as request:
        assert cli.main([]) == 0
    assert request.call_args_list == [call("/api/version"), call("/api/tags")]
    assert json.loads(capsys.readouterr().out)["inference"] == "not_run"


@pytest.mark.parametrize("entry", [{"name": "other"}, {"name": MODEL, "remote_host": "remote"}])
def test_unavailable_or_remote_model_does_not_generate(cli, capsys, entry):
    with patch.object(
        cli,
        "request_json",
        side_effect=[
            {"version": "test"},
            {
                "models": [entry],
            },
        ],
    ) as request:
        assert cli.main(["generate"]) == 1
    assert request.call_count == 2
    assert json.loads(capsys.readouterr().out)["stage"] == "models"


@pytest.mark.parametrize("answer, expected", [("4", 0), ("private upstream text", 1)])
def test_generation_checks_answer_and_does_not_print_raw_output(cli, capsys, answer, expected):
    with patch.object(
        cli,
        "request_json",
        side_effect=[
            {"version": "test"},
            {
                "models": [{"name": MODEL}],
            },
            {"response": answer, "done": True, "done_reason": "stop", "model": MODEL},
        ],
    ) as request:
        assert cli.main(["generate"]) == expected
    path, payload = request.call_args.args
    assert path == "/api/generate"
    assert payload["model"] == MODEL
    assert payload["stream"] is False
    assert "private upstream text" not in capsys.readouterr().out


def test_transport_is_pinned_and_rejects_redirects(cli):
    with patch.object(cli, "HTTPConnection") as connection:
        response = connection.return_value.getresponse.return_value
        response.status = 302
        with pytest.raises(cli.CheckError, match="unexpected_http_status"):
            cli.request_json("/api/version")
    assert connection.call_args.args == ("127.0.0.1", 11434)
    connection.return_value.request.assert_called_once()
    connection.return_value.close.assert_called_once()


def test_http_failure_has_coarse_error(cli, capsys):
    with patch.object(cli, "HTTPConnection") as connection:
        connection.return_value.request.side_effect = TimeoutError("private upstream detail")
        assert cli.main([]) == 1
    output = capsys.readouterr().out
    assert json.loads(output)["error"] == "timeout"
    assert "private upstream detail" not in output
