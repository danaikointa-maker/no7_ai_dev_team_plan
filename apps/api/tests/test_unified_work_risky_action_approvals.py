"""HTTP/RBAC tests for U17 metadata-only, time-bounded risky-action approvals."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID, uuid4

from httpx import ASGITransport, AsyncClient
from no7_api import main
from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import (
    Base,
    Project,
    ProjectMembership,
    Tenant,
    TenantMembership,
    UnifiedWorkRiskyActionApproval,
    User,
    utc_now,
)
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

DIGEST = "a" * 64


@dataclass
class RiskyActionApprovalHarness:
    client: AsyncClient
    active_user: dict[str, UUID]
    users: dict[str, UUID]
    tenant_id: UUID
    project_id: UUID
    factory: async_sessionmaker[AsyncSession]

    def as_user(self, name: str) -> None:
        self.active_user["id"] = self.users[name]


def intake(harness: RiskyActionApprovalHarness) -> dict:
    return {
        "schema_version": "1.0",
        "work_item_id": "uwi_approval-42",
        "tenant_id": str(harness.tenant_id),
        "project_id": str(harness.project_id),
        "origin": "manual_request",
        "origin_ref": "request-approval-42",
        "source_snapshot_sha256": DIGEST,
        "intake_mode": "new_work",
        "review_scope": "metadata_only",
        "risk_class": "standard",
        "state": "intake",
        "labels": ["approval-control"],
        "correlation_id": str(uuid4()),
        "recorded_at": "2026-12-02T00:00:00Z",
    }


def plan(harness: RiskyActionApprovalHarness, *, plan_id: str) -> dict:
    return {
        "schema_version": "1.0",
        "plan_id": plan_id,
        "work_item_id": "uwi_approval-42",
        "intake_snapshot_sha256": DIGEST,
        "version": 1,
        "proposal_source": "human_planner",
        "status": "approved",
        "risk_class": "standard",
        "created_at": "2026-12-02T00:01:00Z",
        "approval": {
            "approval_ref": f"approval-{plan_id}",
            "approver_user_id": str(harness.users["owner"]),
            "approver_role": "owner",
            "decision": "approved",
            "decided_at": "2026-12-02T00:05:00Z",
        },
        "required_plan_gates": ["owner_approval"],
        "work_packages": [
            {
                "package_id": "wp_approval-1",
                "department": "engineering",
                "action": "implementation",
                "execution_mode": "proposal_only",
                "depends_on": [],
                "input_refs": ["brief-approval-42"],
                "output_refs": ["artifact-approval-42"],
                "required_gates": ["owner_approval"],
            }
        ],
    }


def runtime_task(harness: RiskyActionApprovalHarness, *, plan_sha256: str) -> dict:
    return {
        "schema_version": "1.0",
        "runtime_task_id": "urt_approval-1",
        "tenant_id": str(harness.tenant_id),
        "no7_project_id": str(harness.project_id),
        "work_item_id": "uwi_approval-42",
        "plan_id": "uwp_approval-42-v1",
        "plan_sha256": plan_sha256,
        "work_package_id": "wp_approval-1",
        "runtime_task_state": "registered_not_enqueued",
        "queue_admission_state": "not_admitted",
        "queue_state": "not_created",
        "worker_assignment_state": "not_created",
        "worker_runtime_state": "disabled",
        "execution_state": "disabled",
        "source_access_state": "not_granted",
        "quota_reservation_state": "not_reserved",
        "budget_allocation_state": "not_allocated",
        "external_dispatch_state": "disabled",
    }


def approval_request(*, key: str = "uap_approval-1") -> dict:
    return {
        "approval_request_key": key,
        "runtime_task_id": "urt_approval-1",
        "requested_action": "queue_admission",
        "request_reason_ref": "reason-approval-42",
        "expires_in_minutes": 5,
    }


@asynccontextmanager
async def risky_action_approval_test_app():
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
        name: User(oidc_subject=f"risky-action-approval|{name}", email=f"{name}@example.test")
        for name in ("owner", "admin", "developer", "reviewer", "viewer", "outsider")
    }
    async with factory() as session:
        session.add_all(users.values())
        await session.flush()
        tenant = Tenant(name="Risky action approval tenant", created_by=users["owner"].id)
        session.add(tenant)
        await session.flush()
        project = Project(
            tenant_id=tenant.id,
            name="Risky action approval project",
            description="",
            created_by=users["owner"].id,
        )
        session.add(project)
        await session.flush()
        session.add_all(
            [
                TenantMembership(tenant_id=tenant.id, user_id=users["owner"].id, role="owner"),
                TenantMembership(tenant_id=tenant.id, user_id=users["admin"].id, role="admin"),
                TenantMembership(tenant_id=tenant.id, user_id=users["developer"].id, role="member"),
                TenantMembership(tenant_id=tenant.id, user_id=users["reviewer"].id, role="member"),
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
                    user_id=users["reviewer"].id,
                    role="reviewer",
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
            yield RiskyActionApprovalHarness(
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


async def store_runtime_task(harness: RiskyActionApprovalHarness) -> None:
    harness.as_user("developer")
    stored_intake = await harness.client.post(
        f"/api/v1/projects/{harness.project_id}/unified-work/records",
        json={"contract_type": "intake", "document": intake(harness)},
    )
    assert stored_intake.status_code == 201, stored_intake.text

    harness.as_user("owner")
    stored_plan = await harness.client.post(
        f"/api/v1/projects/{harness.project_id}/unified-work/records",
        json={"contract_type": "plan", "document": plan(harness, plan_id="uwp_approval-42-v1")},
    )
    assert stored_plan.status_code == 201, stored_plan.text
    task = await harness.client.post(
        f"/api/v1/projects/{harness.project_id}/unified-work/runtime-tasks",
        json={
            "document": runtime_task(
                harness, plan_sha256=stored_plan.json()["record"]["document_sha256"]
            )
        },
    )
    assert task.status_code == 201, task.text


async def create_approval(harness: RiskyActionApprovalHarness, payload: dict):
    return await harness.client.post(
        f"/api/v1/projects/{harness.project_id}/unified-work/risky-action-approvals",
        json=payload,
    )


def assert_still_not_authorized(approval: dict) -> None:
    assert approval["runtime_authorization_state"] == "not_authorized"
    assert approval["runtime_task_persistence_state"] == "unchanged"
    assert approval["persisted_runtime_task_state"] == "registered_not_enqueued"
    assert approval["queue_admission_state"] == "not_admitted"
    assert approval["queue_state"] == "not_created"
    assert approval["worker_assignment_state"] == "not_created"
    assert approval["worker_runtime_state"] == "disabled"
    assert approval["execution_state"] == "disabled"
    assert approval["source_access_state"] == "not_granted"
    assert approval["quota_reservation_state"] == "not_reserved"
    assert approval["budget_allocation_state"] == "not_allocated"
    assert approval["external_dispatch_state"] == "disabled"


def test_risky_action_approval_is_scoped_audited_and_never_authorizes_runtime() -> None:
    async def scenario() -> None:
        async with risky_action_approval_test_app() as harness:
            await store_runtime_task(harness)
            harness.as_user("developer")
            created = await create_approval(harness, approval_request())
            assert created.status_code == 201, created.text
            body = created.json()
            assert body["storage_state"] == "stored"
            approval = body["approval"]
            approval_id = approval["id"]
            assert approval["approval_state"] == "pending"
            assert approval["requested_by"] == str(harness.users["developer"])
            assert approval["runtime_task_id"] == "urt_approval-1"
            assert approval["work_item_id"] == "uwi_approval-42"
            assert approval["plan_id"] == "uwp_approval-42-v1"
            assert approval["work_package_id"] == "wp_approval-1"
            assert approval["requested_action"] == "queue_admission"
            assert approval["request_reason_ref"] == "reason-approval-42"
            assert_still_not_authorized(approval)

            duplicate = await create_approval(harness, approval_request())
            assert duplicate.status_code == 200
            assert duplicate.json()["storage_state"] == "duplicate"
            assert duplicate.json()["approval"]["id"] == approval_id

            harness.as_user("viewer")
            listed = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/risky-action-approvals",
                params={"runtime_task_id": "urt_approval-1"},
            )
            assert listed.status_code == 200
            assert len(listed.json()) == 1
            assert "request_reason_ref" not in listed.json()[0]
            assert_still_not_authorized(listed.json()[0])

            harness.as_user("developer")
            forbidden_decision = await harness.client.post(
                f"/api/v1/projects/{harness.project_id}/unified-work/risky-action-approvals/{approval_id}/decision",
                json={"decision": "approved", "decision_reason_ref": "decision-approval-42"},
            )
            assert forbidden_decision.status_code == 403
            assert (
                forbidden_decision.json()["detail"]
                == "unified_work_risky_action_approval_role_insufficient"
            )

            harness.as_user("owner")
            decided = await harness.client.post(
                f"/api/v1/projects/{harness.project_id}/unified-work/risky-action-approvals/{approval_id}/decision",
                json={"decision": "approved", "decision_reason_ref": "decision-approval-42"},
            )
            assert decided.status_code == 200, decided.text
            approved = decided.json()
            assert approved["approval_state"] == "approved"
            assert approved["decision"] == "approved"
            assert approved["decided_by"] == str(harness.users["owner"])
            assert approved["decision_reason_ref"] == "decision-approval-42"
            assert_still_not_authorized(approved)

            repeated = await harness.client.post(
                f"/api/v1/projects/{harness.project_id}/unified-work/risky-action-approvals/{approval_id}/decision",
                json={"decision": "rejected", "decision_reason_ref": "decision-repeat-42"},
            )
            assert repeated.status_code == 409
            assert repeated.json()["detail"] == "unified_work_risky_action_approval_already_decided"

            task = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/runtime-tasks",
                params={"work_item_id": "uwi_approval-42"},
            )
            assert task.status_code == 200
            assert task.json()[0]["runtime_task_state"] == "registered_not_enqueued"
            assert task.json()[0]["queue_admission_state"] == "not_admitted"
            assert task.json()[0]["execution_state"] == "disabled"

            audit = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/audit",
                params={"resource_type": "unified_work_risky_action_approval"},
            )
            assert audit.status_code == 200
            assert {row["action"] for row in audit.json()} == {
                "unified_work.risky_action_approval_requested",
                "unified_work.risky_action_approval_decided",
            }
            assert {row["resource_id"] for row in audit.json()} == {approval_id}

            assert (
                await harness.client.patch(
                    f"/api/v1/projects/{harness.project_id}/unified-work/risky-action-approvals/{approval_id}",
                    json={},
                )
            ).status_code == 405
            assert (
                await harness.client.delete(
                    f"/api/v1/projects/{harness.project_id}/unified-work/risky-action-approvals/{approval_id}"
                )
            ).status_code == 405

    asyncio.run(scenario())


def test_risky_action_approval_refuses_unsafe_scope_self_decision_and_expiry() -> None:
    async def scenario() -> None:
        async with risky_action_approval_test_app() as harness:
            await store_runtime_task(harness)

            harness.as_user("viewer")
            denied_request = await create_approval(harness, approval_request())
            assert denied_request.status_code == 403
            assert (
                denied_request.json()["detail"]
                == "unified_work_risky_action_approval_role_insufficient"
            )

            harness.as_user("developer")
            missing_task = approval_request(key="uap_missing-task")
            missing_task["runtime_task_id"] = "urt_missing-1"
            missing = await create_approval(harness, missing_task)
            assert missing.status_code == 409
            assert missing.json()["detail"] == "unified_work_risky_action_runtime_task_not_found"

            malformed_action = approval_request(key="uap_malformed-action")
            malformed_action["requested_action"] = "execute_now"
            assert (await create_approval(harness, malformed_action)).status_code == 422
            short_expiry = approval_request(key="uap_short-expiry")
            short_expiry["expires_in_minutes"] = 4
            assert (await create_approval(harness, short_expiry)).status_code == 422
            oversized_key = approval_request(key="uap_" + "a" * 61)
            assert (await create_approval(harness, oversized_key)).status_code == 422
            oversized_task_id = approval_request(key="uap_oversized-task")
            oversized_task_id["runtime_task_id"] = "urt_" + "a" * 61
            assert (await create_approval(harness, oversized_task_id)).status_code == 422

            stored = await create_approval(harness, approval_request())
            assert stored.status_code == 201
            changed = approval_request()
            changed["request_reason_ref"] = "reason-changed-42"
            conflict = await create_approval(harness, changed)
            assert conflict.status_code == 409
            assert conflict.json()["detail"] == "unified_work_risky_action_approval_conflict"

            harness.as_user("owner")
            own_request = await create_approval(harness, approval_request(key="uap_self-decision"))
            assert own_request.status_code == 201
            own_id = own_request.json()["approval"]["id"]
            self_decision = await harness.client.post(
                f"/api/v1/projects/{harness.project_id}/unified-work/risky-action-approvals/{own_id}/decision",
                json={"decision": "approved", "decision_reason_ref": "decision-self-42"},
            )
            assert self_decision.status_code == 403
            assert (
                self_decision.json()["detail"]
                == "unified_work_risky_action_self_decision_forbidden"
            )

            harness.as_user("admin")
            inherited_decision = await harness.client.post(
                f"/api/v1/projects/{harness.project_id}/unified-work/risky-action-approvals/{own_id}/decision",
                json={"decision": "rejected", "decision_reason_ref": "decision-admin-42"},
            )
            assert inherited_decision.status_code == 200
            assert inherited_decision.json()["decision"] == "rejected"
            assert inherited_decision.json()["decided_by"] == str(harness.users["admin"])

            harness.as_user("developer")
            expiring = await create_approval(harness, approval_request(key="uap_expired-approval"))
            assert expiring.status_code == 201
            expiring_id = UUID(expiring.json()["approval"]["id"])
            async with harness.factory() as session:
                row = await session.get(UnifiedWorkRiskyActionApproval, expiring_id)
                assert row is not None
                expired_at = utc_now() - timedelta(seconds=1)
                row.requested_at = expired_at - timedelta(minutes=5)
                row.expires_at = expired_at
                await session.commit()

            expired = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/risky-action-approvals/{expiring_id}"
            )
            assert expired.status_code == 200
            assert expired.json()["approval_state"] == "expired"
            assert_still_not_authorized(expired.json())

            harness.as_user("owner")
            expired_decision = await harness.client.post(
                f"/api/v1/projects/{harness.project_id}/unified-work/risky-action-approvals/{expiring_id}/decision",
                json={"decision": "approved", "decision_reason_ref": "decision-expired-42"},
            )
            assert expired_decision.status_code == 409
            assert expired_decision.json()["detail"] == "unified_work_risky_action_approval_expired"

            harness.as_user("outsider")
            hidden = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/risky-action-approvals"
            )
            assert hidden.status_code == 404
            assert hidden.json()["detail"] == "project_not_found"

    asyncio.run(scenario())
