import asyncio
from unittest.mock import patch

import pytest
from no7_api.local_ollama_adapter import LocalModelError
from no7_api.models import AuditLog
from no7_api.settings import get_settings
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from test_unified_work_planner_reviews import PLAN_ID, planner_review_test_app, store_plan


def test_advice_project_boundary_and_plan_projection():
    async def run():
        async with planner_review_test_app() as harness:
            await store_plan(harness)
            url = f"/api/v1/projects/{harness.project_id}/unified-work/local-advice"
            body = {"message": "Review the gates", "plan_id": PLAN_ID, "data_confirmed": True}
            settings = get_settings()
            with patch.object(settings, "local_ollama_enabled", True, create=True):
                with patch("no7_api.local_advisory.generate_advice") as generate:
                    generate.return_value = {
                        "text": "Review the risks",
                        "model": "qwen3.5:4b",
                        "state": "advisory_only",
                    }
                    harness.as_user("outsider")
                    denied = await harness.client.post(url, json=body)
                    assert denied.status_code == 404
                    generate.assert_not_called()
                    harness.as_user("owner")
                    result = await harness.client.post(url, json=body)
                    assert result.status_code == 200, result.text
                    prompt = generate.call_args.args[0]
                    assert "Review the gates" in prompt
                    assert "architecture" in prompt
                    assert "input_refs" not in prompt
                    assert "approval_ref" not in prompt
                    assert result.json()["state"] == "advisory_only"

    asyncio.run(run())


def test_advice_audits_attempt_without_prompt_or_response():
    async def run():
        async with planner_review_test_app() as harness:
            url = f"/api/v1/projects/{harness.project_id}/unified-work/local-advice"
            with patch.object(get_settings(), "local_ollama_enabled", True):
                with patch("no7_api.local_advisory.generate_advice") as generate:
                    generate.return_value = {
                        "text": "output-marker",
                        "model": "qwen3.5:4b",
                        "state": "advisory_only",
                    }
                    response = await harness.client.post(
                        url, json={"message": "prompt-marker", "data_confirmed": True}
                    )
            assert response.status_code == 200
            async with harness.factory() as session:
                rows = (
                    await session.scalars(
                        select(AuditLog).where(AuditLog.action == "local_advice.requested")
                    )
                ).all()
                assert len(rows) == 1
                assert rows[0].project_id == harness.project_id
                assert "prompt-marker" not in str(rows[0].details)
                assert "output-marker" not in str(rows[0].details)

    asyncio.run(run())


def test_known_credentials_are_refused_without_model_call():
    async def run():
        async with planner_review_test_app() as harness:
            url = f"/api/v1/projects/{harness.project_id}/unified-work/local-advice"
            with patch.object(get_settings(), "local_ollama_enabled", True):
                with patch("no7_api.local_advisory.generate_advice") as generate:
                    response = await harness.client.post(
                        url, json={"message": "Bearer ABCDEFGHIJKLMNOP", "data_confirmed": True}
                    )
                    assert response.status_code == 400
                    generate.assert_not_called()

    asyncio.run(run())


def test_audit_failure_refuses_before_model_call():
    async def run():
        async with planner_review_test_app() as harness:
            url = f"/api/v1/projects/{harness.project_id}/unified-work/local-advice"
            with patch.object(get_settings(), "local_ollama_enabled", True):
                with patch.object(AsyncSession, "commit", side_effect=SQLAlchemyError("private")):
                    with patch("no7_api.local_advisory.generate_advice") as generate:
                        response = await harness.client.post(
                            url, json={"message": "hello", "data_confirmed": True}
                        )
            assert response.status_code == 503
            assert "private" not in response.text
            generate.assert_not_called()

    asyncio.run(run())


def test_busy_lock_returns_unavailable_without_model_call():
    from no7_api.local_advisory import _inference_lock

    async def run():
        async with planner_review_test_app() as harness:
            url = f"/api/v1/projects/{harness.project_id}/unified-work/local-advice"
            assert _inference_lock.acquire(blocking=False)
            try:
                with patch.object(get_settings(), "local_ollama_enabled", True):
                    with patch("no7_api.local_advisory.generate_advice") as generate:
                        response = await harness.client.post(
                            url, json={"message": "hello", "data_confirmed": True}
                        )
                assert response.status_code == 503
                generate.assert_not_called()
            finally:
                _inference_lock.release()

    asyncio.run(run())


def test_disabled_and_unconfirmed_never_call_model():
    async def run():
        async with planner_review_test_app() as harness:
            url = f"/api/v1/projects/{harness.project_id}/unified-work/local-advice"
            with patch("no7_api.local_advisory.generate_advice") as generate:
                disabled = await harness.client.post(
                    url, json={"message": "hello", "data_confirmed": True}
                )
                assert disabled.status_code == 503
                generate.assert_not_called()
                with patch.object(get_settings(), "local_ollama_enabled", True, create=True):
                    unconfirmed = await harness.client.post(
                        url, json={"message": "hello", "data_confirmed": False}
                    )
                    assert unconfirmed.status_code == 422
                    generate.assert_not_called()

    asyncio.run(run())


@pytest.mark.parametrize("confirmation", [1, 1.0, "true", False, None])
def test_confirmation_requires_actual_json_true(confirmation):
    async def run():
        async with planner_review_test_app() as harness:
            url = f"/api/v1/projects/{harness.project_id}/unified-work/local-advice"
            with patch.object(get_settings(), "local_ollama_enabled", True):
                with patch("no7_api.local_advisory.generate_advice") as generate:
                    generate.return_value = {
                        "text": "Advice",
                        "model": "qwen3.5:4b",
                        "state": "advisory_only",
                    }
                    response = await harness.client.post(
                        url, json={"message": "synthetic", "data_confirmed": confirmation}
                    )
            assert response.status_code == 422
            assert response.json()["detail"] == "local_advice_invalid_request"
            generate.assert_not_called()
            async with harness.factory() as session:
                rows = (
                    await session.scalars(
                        select(AuditLog).where(AuditLog.action == "local_advice.requested")
                    )
                ).all()
            assert not rows

    asyncio.run(run())


def test_unknown_plan_and_oversized_message_do_not_call_model():
    async def run():
        async with planner_review_test_app() as harness:
            url = f"/api/v1/projects/{harness.project_id}/unified-work/local-advice"
            with patch.object(get_settings(), "local_ollama_enabled", True):
                with patch("no7_api.local_advisory.generate_advice") as generate:
                    missing = await harness.client.post(
                        url,
                        json={"message": "test", "plan_id": PLAN_ID, "data_confirmed": True},
                    )
                    assert missing.status_code == 404
                    too_long = await harness.client.post(
                        url, json={"message": "x" * 3001, "data_confirmed": True}
                    )
                    assert too_long.status_code == 422
                    generate.assert_not_called()

    asyncio.run(run())


def test_validation_errors_never_echo_submitted_content():
    async def run():
        async with planner_review_test_app() as harness:
            url = f"/api/v1/projects/{harness.project_id}/unified-work/local-advice"
            marker = "synthetic-private-marker"
            response = await harness.client.post(
                url, json={"message": marker + "x" * 3001, "data_confirmed": True}
            )
            assert response.status_code == 422
            assert marker not in response.text
            response = await harness.client.post(
                url, json={"message": "hello", "data_confirmed": True, "extra": marker}
            )
            assert response.status_code == 422
            assert marker not in response.text

    asyncio.run(run())


def test_model_failure_keeps_requested_audit_and_releases_lock():
    async def run():
        async with planner_review_test_app() as harness:
            url = f"/api/v1/projects/{harness.project_id}/unified-work/local-advice"
            with patch.object(get_settings(), "local_ollama_enabled", True):
                with patch("no7_api.local_advisory.generate_advice") as generate:
                    generate.side_effect = [
                        LocalModelError("synthetic-private-upstream-detail"),
                        {"text": "Advice", "model": "qwen3.5:4b", "state": "advisory_only"},
                    ]
                    body = {"message": "synthetic-message", "data_confirmed": True}
                    failed = await harness.client.post(url, json=body)
                    recovered = await harness.client.post(url, json=body)

            assert failed.status_code == 503
            assert "synthetic-private-upstream-detail" not in failed.text
            assert recovered.status_code == 200
            assert generate.call_count == 2
            async with harness.factory() as session:
                rows = (
                    await session.scalars(
                        select(AuditLog).where(AuditLog.action == "local_advice.requested")
                    )
                ).all()
            assert len(rows) == 2
            assert all("synthetic-message" not in str(row.details) for row in rows)

    asyncio.run(run())
