import importlib.util
from pathlib import Path
from uuid import UUID

import httpx
import pytest

path = Path(__file__).resolve().parents[3] / "scripts/office_review_worker.py"
spec = importlib.util.spec_from_file_location("office_poll", path)
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)
PROJECT = UUID(int=1)


def test_poll_only_reviews_scoped_queued_metadata_and_obeys_budget():
    calls = []

    def handler(request):
        calls.append((request.method, request.url.path))
        if request.method == "GET":
            assert request.url.params["limit"] == "10"
            assert request.url.params["review_candidates"] == "true"
            return httpx.Response(
                200,
                json=[
                    dict(
                        id=str(UUID(int=2)),
                        project_id=str(PROJECT),
                        state="queued",
                        review_state="idle",
                        fingerprint="a" * 64,
                    ),
                    dict(project_id=str(UUID(int=3)), state="queued", review_state="idle"),
                ],
            )
        assert request.url.path.endswith("/review")
        return httpx.Response(
            200,
            json=dict(
                kind="manifest_consistency_only",
                execution_enabled=False,
                artifact_content_verified=False,
                complete=True,
            ),
        )

    sleeps = []
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = worker.poll_reviews(
            client,
            origin="https://office.example.test",
            project_id=PROJECT,
            cycles=2,
            interval=1,
            sleeper=sleeps.append,
        )
    assert result == dict(cycles=2, reviews=2, conflicts=0)
    assert [method for method, _ in calls] == ["GET", "POST", "GET", "POST"]
    assert sleeps == [1]


def test_ambiguous_post_stops_without_retry():
    posts = []

    def handler(request):
        if request.method == "GET":
            assert request.url.params["limit"] == "10"
            assert request.url.params["review_candidates"] == "true"
            return httpx.Response(
                200,
                json=[
                    dict(
                        id=str(UUID(int=2)),
                        project_id=str(PROJECT),
                        state="queued",
                        review_state="idle",
                        fingerprint="a" * 64,
                    )
                ],
            )
        posts.append(request)
        raise httpx.ReadTimeout("private transport context", request=request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(worker.WorkerStopped, match="transport_or_response_failure") as error:
            worker.poll_reviews(
                client, origin="https://office.example.test", project_id=PROJECT, cycles=3
            )
    assert len(posts) == 1 and "private" not in str(error.value)


@pytest.mark.parametrize(
    "origin",
    [
        "http://192.168.1.10",
        "https://user:pass@host",
        "https://host/?token=private",
        "file:///tmp/office",
    ],
)
def test_client_refuses_unsafe_origins(origin):
    with pytest.raises(worker.WorkerStopped):
        worker.validated_origin(origin, allow_loopback_http=True)


def test_loopback_http_requires_explicit_development_flag():
    with pytest.raises(worker.WorkerStopped):
        worker.validated_origin("http://127.0.0.1:8080")
    assert worker.validated_origin("http://127.0.0.1:8080", allow_loopback_http=True).startswith(
        "http:"
    )
