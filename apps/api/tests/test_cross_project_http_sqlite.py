"""Disposable HTTP/database verification for the Phase A receiver.

This uses the authoritative FastAPI app with its real router registration,
middleware, signed route handlers, dependencies, RBAC queries, SQLAlchemy
models, idempotency storage, and materialized projections against a fresh
file-backed SQLite database. Production continues to target PostgreSQL; this
is not a production compatibility claim or a deployment test.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from no7_api import cross_project, main
from no7_api.models import (
    Base,
    Project,
    ProjectMembership,
    Tenant,
    TenantMembership,
    User,
)
from no7_api.settings import Settings
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

SECRET = "test-only-secret-with-at-least-thirty-two-characters"
WORKSPACE_ID = "wsp_phasea"
PLATFORM_PROJECT_ID = "prj_phasea"


@dataclass
class Harness:
    client: TestClient
    owner_id: UUID
    viewer_id: UUID
    outsider_id: UUID
    project_id: UUID
    active_user: dict[str, UUID]
    settings: Settings

    def as_user(self, user_id: UUID) -> None:
        self.active_user["id"] = user_id


def _now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _event(
    *,
    event_id: UUID | None = None,
    sequence: int | None = None,
    run_id: str | None = None,
    column: str = "progress",
    platform_project_id: str = PLATFORM_PROJECT_ID,
) -> dict[str, object]:
    timestamp = _now()
    return {
        "event_id": str(event_id or uuid4()),
        "event_type": "kanbo.task.status_changed",
        "schema_version": "1.0",
        "producer": "kanbo",
        "platform_workspace_id": WORKSPACE_ID,
        "platform_project_id": platform_project_id,
        "platform_task_id": "tsk_phasea",
        "run_id": run_id,
        "agent_id": None,
        "correlation_id": str(uuid4()),
        "sequence": sequence,
        "occurred_at": timestamp,
        "recorded_at": timestamp,
        "payload": {
            "task": {
                "key": "KAN-7",
                "column": column,
                "priority": "high",
                "points": 3,
                "assignee_ids": ["usr_member"],
            }
        },
    }


def _signed_headers(body: bytes) -> dict[str, str]:
    timestamp = _now()
    return {
        "content-type": "application/json",
        "x-no7-key-id": "kanbo-v1",
        "x-no7-timestamp": timestamp,
        "x-no7-signature": cross_project.expected_signature(SECRET, timestamp, body),
    }


def _post_event(client: TestClient, event: dict[str, object]):
    body = json.dumps(event, separators=(",", ":")).encode("utf-8")
    return client.post("/api/v1/integrations/events", content=body, headers=_signed_headers(body))


@pytest.fixture
def harness(tmp_path, monkeypatch) -> AsyncIterator[Harness]:
    database_path = tmp_path / "phase-a-receiver.sqlite"
    engine = create_async_engine(f"sqlite+aiosqlite:///{database_path}")
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    owner_id = uuid4()
    viewer_id = uuid4()
    outsider_id = uuid4()
    tenant_id = uuid4()
    project_id = uuid4()

    async def seed() -> None:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with sessions() as session:
            owner = User(
                id=owner_id,
                oidc_subject="phase-a-owner",
                email="owner@example.test",
                global_role="user",
                is_active=True,
            )
            viewer = User(
                id=viewer_id,
                oidc_subject="phase-a-viewer",
                email="viewer@example.test",
                global_role="user",
                is_active=True,
            )
            outsider = User(
                id=outsider_id,
                oidc_subject="phase-a-outsider",
                email="outsider@example.test",
                global_role="user",
                is_active=True,
            )
            tenant = Tenant(
                id=tenant_id,
                name="Phase A test tenant",
                description="",
                created_by=owner_id,
            )
            project = Project(
                id=project_id,
                tenant_id=tenant_id,
                name="Phase A test project",
                description="",
                created_by=owner_id,
            )
            session.add_all(
                [
                    owner,
                    viewer,
                    outsider,
                    tenant,
                    project,
                    TenantMembership(tenant_id=tenant_id, user_id=owner_id, role="owner"),
                    TenantMembership(tenant_id=tenant_id, user_id=viewer_id, role="member"),
                    ProjectMembership(
                        tenant_id=tenant_id,
                        project_id=project_id,
                        user_id=owner_id,
                        role="owner",
                    ),
                    ProjectMembership(
                        tenant_id=tenant_id,
                        project_id=project_id,
                        user_id=viewer_id,
                        role="viewer",
                    ),
                ]
            )
            await session.commit()

    asyncio.run(seed())
    app = main.app
    active_user = {"id": owner_id}

    async def get_test_session() -> AsyncIterator[AsyncSession]:
        async with sessions() as session:
            yield session

    async def get_test_user() -> User:
        user_id = active_user["id"]
        # Handlers and policy helpers need only these trusted dependency fields;
        # persistence/RBAC queries run against their own request session.
        return User(
            id=user_id,
            oidc_subject=f"test-{user_id}",
            email=f"{user_id}@example.test",
            global_role="user",
            is_active=True,
        )

    app.dependency_overrides[cross_project.get_db_session] = get_test_session
    app.dependency_overrides[cross_project.get_current_user] = get_test_user
    settings = Settings(
        cross_project_events_enabled=True,
        cross_project_kanbo_key_id="kanbo-v1",
        cross_project_kanbo_hmac_secret=SECRET,
    )
    monkeypatch.setattr(cross_project, "get_settings", lambda: settings)

    client = TestClient(app)
    state = Harness(client, owner_id, viewer_id, outsider_id, project_id, active_user, settings)
    try:
        yield state
    finally:
        client.close()
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_signed_ingestion_duplicate_replay_sequence_guard_and_projection(harness: Harness) -> None:
    """The owner creates the allow-list before any Kanbo event is accepted."""
    link = harness.client.post(
        "/api/v1/integrations/kanbo/links",
        json={
            "no7_project_id": str(harness.project_id),
            "platform_workspace_id": WORKSPACE_ID,
            "platform_project_id": PLATFORM_PROJECT_ID,
        },
    )
    assert link.status_code == 201, link.text

    initial = _event(run_id="run_phasea", sequence=1)
    accepted = _post_event(harness.client, initial)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "accepted"

    duplicate = _post_event(harness.client, initial)
    assert duplicate.status_code == 200, duplicate.text
    assert duplicate.json()["status"] == "duplicate"

    stale = _post_event(
        harness.client,
        _event(run_id="run_phasea", sequence=1, event_id=uuid4(), column="review"),
    )
    assert stale.status_code == 409
    assert stale.json()["detail"] == "stale_cross_project_sequence"

    later = _post_event(
        harness.client,
        _event(run_id="run_phasea", sequence=2, event_id=uuid4(), column="done"),
    )
    assert later.status_code == 200, later.text
    assert later.json()["status"] == "accepted"

    projection = harness.client.get(
        f"/api/v1/integrations/kanbo/projects/{harness.project_id}/projection"
    )
    assert projection.status_code == 200, projection.text
    body = projection.json()
    assert body["transport"] == "projection_only"
    assert body["agent_execution"] == "disabled"
    assert body["task_counts"] == {"backlog": 0, "progress": 0, "review": 0, "done": 1}
    assert body["tasks"] == [
        {
            "platform_task_id": "tsk_phasea",
            "key": "KAN-7",
            "column": "done",
            "priority": "high",
            "points": 3,
            "assignee_ids": ["usr_member"],
            "updated_at": body["tasks"][0]["updated_at"],
        }
    ]

    events = harness.client.get(f"/api/v1/integrations/kanbo/projects/{harness.project_id}/events")
    assert events.status_code == 200, events.text
    assert len(events.json()) == 2  # duplicate + stale submissions made no extra event rows


def test_receiver_fails_closed_and_rejects_bad_hmac(harness: Harness) -> None:
    harness.settings.cross_project_events_enabled = False
    disabled = _post_event(harness.client, _event())
    assert disabled.status_code == 503
    assert disabled.json()["detail"] == "cross_project_events_disabled"

    harness.settings.cross_project_events_enabled = True
    event = _event()
    body = json.dumps(event, separators=(",", ":")).encode("utf-8")
    headers = _signed_headers(body)
    headers["x-no7-signature"] = "not-a-valid-signature"
    bad_hmac = harness.client.post("/api/v1/integrations/events", content=body, headers=headers)
    assert bad_hmac.status_code == 401
    assert bad_hmac.json()["detail"] == "invalid_integration_signature"


def test_rejected_payload_unlinked_project_and_read_rbac(harness: Harness) -> None:
    harness.client.post(
        "/api/v1/integrations/kanbo/links",
        json={
            "no7_project_id": str(harness.project_id),
            "platform_workspace_id": WORKSPACE_ID,
            "platform_project_id": PLATFORM_PROJECT_ID,
        },
    ).raise_for_status()

    unsafe = _event()
    task_payload = unsafe["payload"]
    assert isinstance(task_payload, dict)
    task = task_payload["task"]
    assert isinstance(task, dict)
    task["title"] = "C:/private/source SUPER_SECRET"
    rejected = _post_event(harness.client, unsafe)
    assert rejected.status_code == 422
    assert rejected.json()["detail"] == "invalid_cross_project_payload"

    unlinked = _post_event(harness.client, _event(platform_project_id="prj_not_linked"))
    assert unlinked.status_code == 403
    assert unlinked.json()["detail"] == "kanbo_project_not_linked"

    harness.as_user(harness.viewer_id)
    viewer_read = harness.client.get(
        f"/api/v1/integrations/kanbo/projects/{harness.project_id}/projection"
    )
    assert viewer_read.status_code == 200

    harness.as_user(harness.outsider_id)
    outsider_read = harness.client.get(
        f"/api/v1/integrations/kanbo/projects/{harness.project_id}/projection"
    )
    assert outsider_read.status_code == 404
    assert outsider_read.json()["detail"] == "project_not_found"
