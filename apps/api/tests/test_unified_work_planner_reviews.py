"""HTTP/RBAC tests for U16's read-only persisted-plan review boundary."""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from dataclasses import dataclass
from uuid import UUID, uuid4

from httpx import ASGITransport, AsyncClient
from no7_api import main
from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import (
    AuditLog,
    Base,
    Project,
    ProjectMembership,
    Tenant,
    TenantMembership,
    UnifiedWorkRecord,
    User,
)
from sqlalchemy import event, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

DIGEST = "a" * 64
PLAN_ID = "uwp_planner-review-42-v1"


@dataclass
class PlannerReviewHarness:
    client: AsyncClient
    active_user: dict[str, UUID]
    users: dict[str, UUID]
    tenant_id: UUID
    project_id: UUID
    factory: async_sessionmaker[AsyncSession]

    def as_user(self, name: str) -> None:
        self.active_user["id"] = self.users[name]


def intake(harness: PlannerReviewHarness) -> dict:
    return {
        "schema_version": "1.0",
        "work_item_id": "uwi_planner-review-42",
        "tenant_id": str(harness.tenant_id),
        "project_id": str(harness.project_id),
        "origin": "manual_request",
        "origin_ref": "planner-review-request-42",
        "source_snapshot_sha256": DIGEST,
        "intake_mode": "new_work",
        "review_scope": "metadata_only",
        "risk_class": "elevated",
        "state": "intake",
        "labels": ["planner-review"],
        "correlation_id": str(uuid4()),
        "recorded_at": "2026-12-02T00:00:00Z",
    }


def plan(harness: PlannerReviewHarness) -> dict:
    return {
        "schema_version": "1.0",
        "plan_id": PLAN_ID,
        "work_item_id": "uwi_planner-review-42",
        "intake_snapshot_sha256": DIGEST,
        "version": 1,
        "proposal_source": "ai_planner",
        "status": "approved",
        "risk_class": "elevated",
        "created_at": "2026-12-02T00:01:00Z",
        "approval": {
            "approval_ref": "owner-planner-review-42",
            "approver_user_id": str(harness.users["owner"]),
            "approver_role": "owner",
            "decision": "approved",
            "decided_at": "2026-12-02T00:05:00Z",
        },
        "required_plan_gates": ["owner_approval", "security_review"],
        "work_packages": [
            {
                "package_id": "wp_planner-review-qa",
                "department": "qa",
                "action": "test_design",
                "execution_mode": "proposal_only",
                "depends_on": ["wp_planner-review-design"],
                "input_refs": ["design-planner-review-42"],
                "output_refs": ["test-plan-planner-review-42"],
                "required_gates": ["test_evidence"],
            },
            {
                "package_id": "wp_planner-review-design",
                "department": "architecture",
                "action": "architecture",
                "execution_mode": "proposal_only",
                "depends_on": ["wp_planner-review-discovery"],
                "input_refs": ["analysis-planner-review-42"],
                "output_refs": ["design-planner-review-42"],
                "required_gates": ["owner_approval", "security_review"],
            },
            {
                "package_id": "wp_planner-review-discovery",
                "department": "product",
                "action": "analysis",
                "execution_mode": "proposal_only",
                "depends_on": [],
                "input_refs": ["brief-planner-review-42"],
                "output_refs": ["analysis-planner-review-42"],
                "required_gates": [],
            },
        ],
    }


@asynccontextmanager
async def planner_review_test_app():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    users = {
        name: User(oidc_subject=f"planner-review|{name}", email=f"{name}@example.test")
        for name in ("owner", "admin", "developer", "viewer", "outsider")
    }
    async with factory() as session:
        session.add_all(users.values())
        await session.flush()
        tenant = Tenant(name="Planner review tenant", created_by=users["owner"].id)
        session.add(tenant)
        await session.flush()
        project = Project(
            tenant_id=tenant.id,
            name="Planner review project",
            description="",
            created_by=users["owner"].id,
        )
        session.add(project)
        await session.flush()
        session.add_all(
            [
                TenantMembership(tenant_id=tenant.id, user_id=users["owner"].id, role="owner"),
                TenantMembership(tenant_id=tenant.id, user_id=users["admin"].id, role="admin"),
                TenantMembership(
                    tenant_id=tenant.id,
                    user_id=users["developer"].id,
                    role="member",
                ),
                TenantMembership(tenant_id=tenant.id, user_id=users["viewer"].id, role="member"),
            ]
        )
        await session.flush()
        session.add_all(
            [
                ProjectMembership(
                    tenant_id=tenant.id,
                    project_id=project.id,
                    user_id=users["owner"].id,
                    role="owner",
                ),
                ProjectMembership(
                    tenant_id=tenant.id,
                    project_id=project.id,
                    user_id=users["developer"].id,
                    role="developer",
                ),
                ProjectMembership(
                    tenant_id=tenant.id,
                    project_id=project.id,
                    user_id=users["viewer"].id,
                    role="viewer",
                ),
            ]
        )
        await session.commit()

    active_user = {"id": users["owner"].id}

    async def override_db():
        async with factory() as session:
            yield session

    async def override_user() -> User:
        async with factory() as session:
            user = await session.get(User, active_user["id"])
            assert user is not None
            return user

    main.app.dependency_overrides[get_db_session] = override_db
    main.app.dependency_overrides[get_current_user] = override_user
    transport = ASGITransport(app=main.app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        try:
            yield PlannerReviewHarness(
                client=client,
                active_user=active_user,
                users={name: user.id for name, user in users.items()},
                tenant_id=tenant.id,
                project_id=project.id,
                factory=factory,
            )
        finally:
            main.app.dependency_overrides.clear()
            await engine.dispose()


async def store_plan(harness: PlannerReviewHarness) -> dict:
    harness.as_user("developer")
    recorded_intake = await harness.client.post(
        f"/api/v1/projects/{harness.project_id}/unified-work/records",
        json={"contract_type": "intake", "document": intake(harness)},
    )
    assert recorded_intake.status_code == 201, recorded_intake.text

    harness.as_user("owner")
    recorded_plan = await harness.client.post(
        f"/api/v1/projects/{harness.project_id}/unified-work/records",
        json={"contract_type": "plan", "document": plan(harness)},
    )
    assert recorded_plan.status_code == 201, recorded_plan.text
    return recorded_plan.json()["record"]


async def audit_count(harness: PlannerReviewHarness) -> int:
    async with harness.factory() as session:
        count = await session.scalar(select(func.count()).select_from(AuditLog))
        assert count is not None
        return count


def assert_read_only_review(body: dict) -> None:
    assert body["review_state"] == "read_only_metadata_review"
    assert body["planner_reviewer_adapter_state"] == "deterministic_no_model_invocation"
    assert body["input_record_state"] == "persisted_plan_metadata_only"
    assert body["plan_validation_state"] == "validated"
    assert body["planner_proposal_state"] == "not_generated"
    assert body["review_decision_state"] == "not_generated"
    assert body["plan_persistence_state"] == "unchanged"
    assert body["lifecycle_transition_state"] == "not_applied"
    assert body["runtime_authorization_state"] == "not_authorized"
    assert body["queue_admission_state"] == "not_admitted"
    assert body["queue_state"] == "not_created"
    assert body["worker_assignment_state"] == "not_created"
    assert body["worker_runtime_state"] == "disabled"
    assert body["execution_state"] == "disabled"
    assert body["model_invocation_state"] == "disabled"
    assert body["shell_execution_state"] == "disabled"
    assert body["test_execution_state"] == "disabled"
    assert body["source_access_state"] == "not_granted"
    assert body["quota_reservation_state"] == "not_reserved"
    assert body["budget_allocation_state"] == "not_allocated"
    assert body["external_dispatch_state"] == "disabled"


def test_planner_review_reads_only_authorized_persisted_metadata() -> None:
    async def scenario() -> None:
        async with planner_review_test_app() as harness:
            stored = await store_plan(harness)
            audit_before = await audit_count(harness)

            harness.as_user("viewer")
            response = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/planner-reviews/{PLAN_ID}"
            )
            assert response.status_code == 200, response.text
            body = response.json()
            assert body["plan_id"] == PLAN_ID
            assert body["work_item_id"] == "uwi_planner-review-42"
            assert body["plan_document_sha256"] == stored["document_sha256"]
            assert body["plan_status"] == "approved"
            assert body["risk_class"] == "elevated"
            assert body["package_count"] == 3
            assert body["declared_plan_gates"] == ["owner_approval", "security_review"]
            assert body["dependency_layers"] == [
                {"layer": 0, "package_ids": ["wp_planner-review-discovery"]},
                {"layer": 1, "package_ids": ["wp_planner-review-design"]},
                {"layer": 2, "package_ids": ["wp_planner-review-qa"]},
            ]
            assert_read_only_review(body)
            serialized = json.dumps(body).lower()
            for forbidden in (
                "input_refs",
                "output_refs",
                "brief-planner-review-42",
                "owner-planner-review-42",
                "approver_user_id",
            ):
                assert forbidden not in serialized
            assert await audit_count(harness) == audit_before

            async with harness.factory() as session:
                record = await session.get(UnifiedWorkRecord, UUID(stored["id"]))
                assert record is not None
                assert record.document_sha256 == stored["document_sha256"]
                assert record.document == plan(harness)

            harness.as_user("admin")
            inherited = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/planner-reviews/{PLAN_ID}"
            )
            assert inherited.status_code == 200
            assert inherited.json() == body
            assert await audit_count(harness) == audit_before

            review_path = (
                f"/api/v1/projects/{harness.project_id}/unified-work/planner-reviews/{PLAN_ID}"
            )
            assert (await harness.client.post(review_path, json={})).status_code == 405
            assert (await harness.client.patch(review_path, json={})).status_code == 405
            assert (await harness.client.delete(review_path)).status_code == 405

    asyncio.run(scenario())


def test_planner_review_refuses_hidden_missing_invalid_and_tampered_records() -> None:
    async def scenario() -> None:
        async with planner_review_test_app() as harness:
            stored = await store_plan(harness)
            audit_before = await audit_count(harness)

            harness.as_user("outsider")
            hidden = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/planner-reviews/{PLAN_ID}"
            )
            assert hidden.status_code == 404
            assert hidden.json()["detail"] == "project_not_found"

            harness.as_user("viewer")
            missing = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/planner-reviews/uwp_missing-42"
            )
            assert missing.status_code == 404
            assert missing.json()["detail"] == "unified_work_planner_review_plan_not_found"
            malformed = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/planner-reviews/not-a-plan-id"
            )
            assert malformed.status_code == 422
            assert await audit_count(harness) == audit_before

            async with harness.factory() as session:
                record = await session.get(UnifiedWorkRecord, UUID(stored["id"]))
                assert record is not None
                record.document_sha256 = "b" * 64
                await session.commit()

            tampered = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/planner-reviews/{PLAN_ID}"
            )
            assert tampered.status_code == 409
            assert (
                tampered.json()["detail"] == "unified_work_planner_review_document_digest_mismatch"
            )
            assert await audit_count(harness) == audit_before

    asyncio.run(scenario())
