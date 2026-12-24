"""Opt-in local advisory adapter, not an API route or execution authorization.

Caller must ensure data is permitted for the trusted Ollama service. Model output
is untrusted and must not be executed, treated as approval, or automatically stored.
"""

import json
from http.client import HTTPConnection, HTTPException

MODEL = "qwen3.5:4b"
MAX_RESPONSE_BYTES = 256 * 1024


class LocalModelError(Exception):
    """A fixed error code without upstream content or prompt data."""


def request_json(path: str, payload: dict | None = None) -> dict:
    if path not in ("/api/tags", "/api/generate"):
        raise LocalModelError("local_model_unavailable")
    connection = HTTPConnection("127.0.0.1", 11434, timeout=120 if payload else 5)
    try:
        if payload is None:
            connection.request("GET", path)
        else:
            connection.request(
                "POST", path, json.dumps(payload), {"Content-Type": "application/json"}
            )
        response = connection.getresponse()
        if response.status != 200:
            raise LocalModelError("local_model_unavailable")
        body = response.read(MAX_RESPONSE_BYTES + 1)
        if len(body) > MAX_RESPONSE_BYTES:
            raise LocalModelError("local_model_invalid_response")
        result = json.loads(body)
        if not isinstance(result, dict):
            raise LocalModelError("local_model_invalid_response")
        return result
    except (OSError, HTTPException):
        raise LocalModelError("local_model_unavailable") from None
    except (ValueError, RecursionError):
        raise LocalModelError("local_model_invalid_response") from None
    finally:
        connection.close()


def generate_advice(prompt: str, *, enabled: bool = False) -> dict[str, str]:
    """Return an advisory response; the caller is responsible for authorization.

    Only explicitly enabled callers may invoke this function. No RBAC, audit,
    persistence or input classification is provided by this adapter.
    """
    if enabled is not True:
        raise LocalModelError("local_model_disabled")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 8192:
        raise LocalModelError("invalid_prompt")
    listing = request_json("/api/tags").get("models")
    if not isinstance(listing, list):
        raise LocalModelError("local_model_unavailable")
    matches = [item for item in listing if isinstance(item, dict) and item.get("name") == MODEL]
    if len(matches) != 1 or any(matches[0].get(key) for key in ("remote_host", "remote_model")):
        raise LocalModelError("local_model_unavailable")
    response = request_json(
        "/api/generate",
        {
            "model": MODEL,
            "prompt": prompt,
            "system": "Provide advisory information only. Do not claim to execute actions.",
            "stream": False,
            "think": False,
            "options": {"num_predict": 512},
        },
    )
    text = response.get("response")
    if (
        response.get("model") != MODEL
        or response.get("done") is not True
        or response.get("done_reason") != "stop"
        or not isinstance(text, str)
        or not text.strip()
        or len(text) > 16384
    ):
        raise LocalModelError("local_model_invalid_response")
    return {"text": text, "model": MODEL, "state": "advisory_only"}
