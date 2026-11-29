import importlib.util
from pathlib import Path

import httpx
import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts/vm100_connectivity_check.py"
SPEC = importlib.util.spec_from_file_location("vm100_connectivity_check", SCRIPT)
assert SPEC and SPEC.loader
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)


def test_origin_policy_allows_only_canonical_or_explicit_local_origins():
    assert checker.validated_origin("https://agent.youridea168.com/") == (
        "https://agent.youridea168.com"
    )
    with pytest.raises(checker.ConnectivityCheckError, match="api_origin_not_allowed"):
        checker.validated_origin("https://example.com")
    with pytest.raises(checker.ConnectivityCheckError, match="https_required"):
        checker.validated_origin("http://agent.youridea168.com")


def test_internal_http_requires_explicit_private_or_loopback_flag():
    with pytest.raises(checker.ConnectivityCheckError, match="api_origin_not_allowed"):
        checker.validated_origin("http://192.168.1.10:8000")
    assert (
        checker.validated_origin("http://192.168.1.10:8000", allow_private_http=True)
        == "http://192.168.1.10:8000"
    )
    with pytest.raises(checker.ConnectivityCheckError, match="api_origin_not_allowed"):
        checker.validated_origin("http://127.0.0.1:8000", allow_private_http=True)
    assert (
        checker.validated_origin("http://127.0.0.1:8000", allow_loopback_http=True)
        == "http://127.0.0.1:8000"
    )


@pytest.mark.parametrize(
    "origin",
    [
        "https://user:secret@agent.youridea168.com",
        "https://agent.youridea168.com/path",
        "https://agent.youridea168.com/?token=secret",
        "https://agent.youridea168.com/#fragment",
        "https://agent.youridea168.com:8443",
        "http://169.254.1.2:8000",
    ],
)
def test_origin_policy_rejects_embedded_secrets_paths_and_unapproved_hosts(origin):
    with pytest.raises(checker.ConnectivityCheckError):
        checker.validated_origin(origin, allow_private_http=True, allow_loopback_http=True)


def test_readiness_checks_only_bounded_health_gets_without_auth():
    requests = []

    def handler(request):
        requests.append(request)
        if request.url.path.endswith("/live"):
            return httpx.Response(200, json={"status": "alive", "service": "no7-api"})
        return httpx.Response(
            200,
            json={
                "status": "ready",
                "service": "no7-api",
                "dependencies": {"database": "available", "redis": "available"},
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert checker.check_api(client, "https://agent.youridea168.com") == {
            "liveness": "PASS",
            "readiness": "PASS",
        }
    assert [request.method for request in requests] == ["GET", "GET"]
    assert [request.url.path for request in requests] == ["/health/live", "/health/ready"]
    assert all("authorization" not in request.headers for request in requests)


def test_redirects_unready_dependencies_and_large_responses_fail_closed():
    redirect = httpx.Client(
        transport=httpx.MockTransport(
            lambda _request: httpx.Response(302, headers={"Location": "/login"})
        )
    )
    with redirect, pytest.raises(checker.ConnectivityCheckError, match="redirect_refused"):
        checker.check_api(redirect, "https://agent.youridea168.com")

    unready = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200 if request.url.path.endswith("/live") else 503,
                json=(
                    {"status": "alive", "service": "no7-api"}
                    if request.url.path.endswith("/live")
                    else {
                        "status": "not_ready",
                        "service": "no7-api",
                        "dependencies": {"database": "unavailable"},
                    }
                ),
            )
        )
    )
    with unready, pytest.raises(checker.ConnectivityCheckError, match="dependencies_not_ready"):
        checker.check_api(unready, "https://agent.youridea168.com")

    oversized = httpx.Client(
        transport=httpx.MockTransport(lambda _request: httpx.Response(200, content=b"x" * 8193))
    )
    with oversized, pytest.raises(checker.ConnectivityCheckError, match="response_too_large"):
        checker.check_api(oversized, "https://agent.youridea168.com")
