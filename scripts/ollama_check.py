"""Operator-only probe for a trusted local Ollama service; no app configuration needed."""

import argparse
import json
from http.client import HTTPConnection, HTTPException

HOST = "127.0.0.1"
PORT = 11434
MODELS = ("qwen3.5:4b", "qwen3.5:9b")
MAX_RESPONSE_BYTES = 256 * 1024


class CheckError(Exception):
    """A fixed, operator-safe failure code."""


def request_json(path: str, payload: dict | None = None) -> dict:
    # Direct HTTPConnection ignores proxy settings and never follows redirects.
    connection = HTTPConnection(HOST, PORT, timeout=120 if payload is not None else 5)
    try:
        if payload is None:
            connection.request("GET", path)
        else:
            connection.request(
                "POST", path, json.dumps(payload), {"Content-Type": "application/json"}
            )
        response = connection.getresponse()
        if response.status != 200:
            raise CheckError("unexpected_http_status")
        body = response.read(MAX_RESPONSE_BYTES + 1)
        if len(body) > MAX_RESPONSE_BYTES:
            raise CheckError("response_too_large")
        value = json.loads(body)
        if not isinstance(value, dict):
            raise CheckError("invalid_response")
        return value
    except TimeoutError:
        raise CheckError("timeout") from None
    except (OSError, HTTPException):
        raise CheckError("connection_failed") from None
    except (ValueError, RecursionError):
        raise CheckError("invalid_response") from None
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", choices=("preflight", "generate"), default="preflight")
    parser.add_argument("model", nargs="?", choices=MODELS, default=MODELS[0])
    args = parser.parse_args(argv)
    stage = "version"
    try:
        version = request_json("/api/version").get("version")
        if not isinstance(version, str) or not version.strip():
            raise CheckError("invalid_response")
        stage = "models"
        models = request_json("/api/tags").get("models")
        if not isinstance(models, list) or any(not isinstance(item, dict) for item in models):
            raise CheckError("invalid_response")
        matches = [item for item in models if item.get("name") == args.model]
        if not matches:
            raise CheckError("model_not_found")
        if len(matches) != 1 or any(matches[0].get(key) for key in ("remote_host", "remote_model")):
            raise CheckError("model_not_local")
        if args.mode == "generate":
            stage = "generate"
            result = request_json(
                "/api/generate",
                {
                    "model": args.model,
                    "prompt": "What is 2 + 2? Reply with only the digit.",
                    "stream": False,
                    "think": False,
                    "options": {"temperature": 0, "num_predict": 32},
                },
            )
            answer = result.get("response")
            if (
                result.get("model") != args.model
                or result.get("done") is not True
                or result.get("done_reason") != "stop"
                or not isinstance(answer, str)
                or answer.strip() != "4"
            ):
                raise CheckError("generation_not_verified")
    except CheckError as error:
        print(json.dumps({"ok": False, "model": args.model, "stage": stage, "error": str(error)}))
        return 1
    inference = "passed" if args.mode == "generate" else "not_run"
    print(json.dumps({"ok": True, "model": args.model, "inference": inference}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
