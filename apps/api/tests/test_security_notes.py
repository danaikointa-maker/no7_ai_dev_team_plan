"""Keep docs/SECURITY_NOTES.md tied to the constants it quotes, so the summary cannot go stale."""

from pathlib import Path

from no7_api.auth import MAX_BEARER_TOKEN_LENGTH
from no7_api.main import SECURITY_HEADERS
from no7_api.onboarding import MAX_MANIFEST_BYTES
from no7_api.rate_limit import DEFAULT_MAX_FAILURES, DEFAULT_WINDOW_SECONDS
from no7_api.request_limits import MAX_REQUEST_BODY_BYTES

NOTES_PATH = Path(__file__).resolve().parents[3] / "docs" / "SECURITY_NOTES.md"


def test_documented_limits_match_the_code() -> None:
    notes = NOTES_PATH.read_text(encoding="utf-8")

    assert f"longer than {MAX_BEARER_TOKEN_LENGTH} characters" in notes
    assert f"capped at {MAX_REQUEST_BODY_BYTES // 1024} KiB" in notes
    assert f"capped at {MAX_MANIFEST_BYTES // 1024} KiB" in notes
    assert (
        f"{DEFAULT_MAX_FAILURES} authentication failures in {int(DEFAULT_WINDOW_SECONDS)} seconds"
        in notes
    )


def test_documented_headers_are_the_ones_the_api_sets() -> None:
    notes = NOTES_PATH.read_text(encoding="utf-8").lower()

    for name, value in SECURITY_HEADERS.items():
        assert f"{name.lower()}: {value.lower()}" in notes


def test_notes_name_the_controls_it_claims_and_the_gaps_that_remain() -> None:
    notes = NOTES_PATH.read_text(encoding="utf-8")

    for control in ("OIDC verification", "Redaction", "Failure throttle", "Docs exposure"):
        assert control in notes
    for gap in ("TLS and a reverse proxy", "A distributed rate limiter", "Audit retention"):
        assert gap in notes
