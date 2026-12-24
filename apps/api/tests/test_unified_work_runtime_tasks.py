"""HTTP/RBAC tests for immutable, explicitly non-enqueued runtime-task controls."""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from copy import deepcopy
from dataclasses import dataclass
from uuid import UUID, uuid4

from httpx import ASGITransport, AsyncClient
from no7_api import main
from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import Base, Project, ProjectMembership, Tenant, TenantMembership, User
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

DIGEST = "a" * 64


@dataclass
class RuntimeTaskHarness:
    client: AsyncClient
    active_user: dict[str, UUID]
    users: dict[str, UUID]
    tenant_id: UUID
    project_id: UUID

    def as_user(self, name: str) -> None:
        self.active_user["id"] = self.users[name]


def intake(harness: RuntimeTaskHarness) -> dict:
    return {
        "schema_version": "1.0",
        "work_item_id": "uwi_runtime-42",
        "tenant_id": str(harness.tenant_id),
        "project_id": str(harness.project_id),
        "origin": "manual_request",
        "origin_ref": "request-runtime-42",
        "source_snapshot_sha256": DIGEST,
        "intake_mode": "new_work",
        "review_scope": "metadata_only",
        "risk_class": "standard",
        "state": "intake",
        "labels": ["runtime-control"],
        "correlation_id": str(uuid4()),
        "recorded_at": "2026-12-02T00:00:00Z",
    }


def plan(harness: RuntimeTaskHarness, *, plan_id: str, approved: bool) -> dict:
    approval = None
    status = "awaiting_owner_approval"
    if approved:
        approval = {
            "approval_ref": f"approval-{plan_id}",
            "approver_user_id": str(harness.users["owner"]),
            "approver_role": "owner",
            "decision": "approved",
            "decided_at": "2026-12-02T00:05:00Z",
        }
        status = "approved"
    return {
        "schema_version": "1.0",
        "plan_id": plan_id,
        "work_item_id": "uwi_runtime-42",
        "intake_snapshot_sha256": DIGEST,
        "version": 1,
        "proposal_source": "human_planner",
        "status": status,
        "risk_class": "standard",
        "created_at": "2026-12-02T00:01:00Z",
        "approval": approval,
        "required_plan_gates": ["owner_approval"],
        "work_packages": [
            {
                "package_id": "wp_runtime-1",
                "department": "engineering",
                "action": "implementation",
                "execution_mode": "proposal_only",
                "depends_on": [],
                "input_refs": ["brief-runtime-42"],
                "output_refs": ["artifact-runtime-42"],
                "required_gates": ["owner_approval"],
            }
        ],
    }


def runtime_task(harness: RuntimeTaskHarness, *, plan_id: str, plan_sha256: str) -> dict:
    return {
        "schema_version": "1.0",
        "runtime_task_id": "urt_runtime-1",
        "tenant_id": str(harness.tenant_id),
        "no7_project_id": str(harness.project_id),
        "work_item_id": "uwi_runtime-42",
        "plan_id": plan_id,
        "plan_sha256": plan_sha256,
        "work_package_id": "wp_runtime-1",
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


@asynccontextmanager
async def runtime_task_test_app():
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
        name: User(oidc_subject=f"runtime-task|{name}", email=f"{name}@example.test")
        for name in ("owner", "admin", "developer", "viewer", "outsider")
    }
    async with factory() as session:
        session.add_all(users.values())
        await session.flush()
        tenant = Tenant(name="Runtime task tenant", created_by=users["owner"].id)
        session.add(tenant)
        await session.flush()
        project = Project(
            tenant_id=tenant.id,
            name="Runtime task project",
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
            yield RuntimeTaskHarness(
                client=client,
                active_user=active_user,
                users={name: user.id for name, user in users.items()},
                tenant_id=tenant.id,
                project_id=project.id,
            )
        finally:
            main.app.dependency_overrides.clear()
            await engine.dispose()


async def store_plan(
    harness: RuntimeTaskHarness,
    *,
    plan_id: str,
    approved: bool,
    store_intake: bool = False,
) -> str:
    if store_intake:
        harness.as_user("developer")
        response = await harness.client.post(
            f"/api/v1/projects/{harness.project_id}/unified-work/records",
            json={"contract_type": "intake", "document": intake(harness)},
        )
        assert response.status_code == 201, response.text
    harness.as_user("owner")
    response = await harness.client.post(
        f"/api/v1/projects/{harness.project_id}/unified-work/records",
        json={
            "contract_type": "plan",
            "document": plan(harness, plan_id=plan_id, approved=approved),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["record"]["document_sha256"]


async def create_runtime_task(harness: RuntimeTaskHarness, document: dict):
    return await harness.client.post(
        f"/api/v1/projects/{harness.project_id}/unified-work/runtime-tasks",
        json={"document": document},
    )


def test_runtime_task_control_is_immutable_audited_and_not_enqueued() -> None:
    async def scenario() -> None:
        async with runtime_task_test_app() as harness:
            plan_sha256 = await store_plan(
                harness,
                plan_id="uwp_runtime-42-v1",
                approved=True,
                store_intake=True,
            )
            document = runtime_task(
                harness,
                plan_id="uwp_runtime-42-v1",
                plan_sha256=plan_sha256,
            )

            harness.as_user("owner")
            stored = await create_runtime_task(harness, document)
            assert stored.status_code == 201, stored.text
            body = stored.json()
            assert body["storage_state"] == "stored"
            task = body["task"]
            assert task["runtime_task_state"] == "registered_not_enqueued"
            assert task["queue_admission_state"] == "not_admitted"
            assert task["queue_state"] == "not_created"
            assert task["worker_assignment_state"] == "not_created"
            assert task["worker_runtime_state"] == "disabled"
            assert task["execution_state"] == "disabled"
            assert task["source_access_state"] == "not_granted"
            assert task["quota_reservation_state"] == "not_reserved"
            assert task["budget_allocation_state"] == "not_allocated"
            assert task["external_dispatch_state"] == "disabled"
            serialized = json.dumps(task).lower()
            assert "agent_id" not in serialized
            assert "command" not in serialized
            assert "source_path" not in serialized

            duplicate = await create_runtime_task(harness, document)
            assert duplicate.status_code == 200
            assert duplicate.json()["storage_state"] == "duplicate"
            assert duplicate.json()["task"]["id"] == task["id"]

            harness.as_user("viewer")
            listed = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/runtime-tasks",
                params={"work_item_id": "uwi_runtime-42"},
            )
            assert listed.status_code == 200
            assert len(listed.json()) == 1
            assert "document" not in listed.json()[0]
            detail = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/runtime-tasks/{task['id']}"
            )
            assert detail.status_code == 200
            assert detail.json()["document"] == document
            assert (
                await harness.client.patch(
                    f"/api/v1/projects/{harness.project_id}/unified-work/runtime-tasks/{task['id']}",
                    json={},
                )
            ).status_code == 405
            assert (
                await harness.client.delete(
                    f"/api/v1/projects/{harness.project_id}/unified-work/runtime-tasks/{task['id']}"
                )
            ).status_code == 405

            harness.as_user("owner")
            audit = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/audit",
                params={"resource_type": "unified_work_runtime_task"},
            )
            assert audit.status_code == 200
            assert [row["action"] for row in audit.json()] == [
                "unified_work.runtime_task_registered"
            ]

    asyncio.run(scenario())


def test_runtime_task_control_refuses_unsafe_or_unapproved_bindings() -> None:
    async def scenario() -> None:
        async with runtime_task_test_app() as harness:
            plan_sha256 = await store_plan(
                harness,
                plan_id="uwp_runtime-42-v1",
                approved=True,
                store_intake=True,
            )
            valid = runtime_task(
                harness,
                plan_id="uwp_runtime-42-v1",
                plan_sha256=plan_sha256,
            )

            harness.as_user("developer")
            forbidden = await create_runtime_task(harness, valid)
            assert forbidden.status_code == 403
            assert forbidden.json()["detail"] == "unified_work_runtime_task_role_insufficient"

            harness.as_user("owner")
            unsafe_queue = deepcopy(valid)
            unsafe_queue["queue_state"] = "created"
            rejected_queue = await create_runtime_task(harness, unsafe_queue)
            assert rejected_queue.status_code == 422
            assert rejected_queue.json()["detail"] == "invalid_unified_work_runtime_task_contract"

            unsafe_extra = deepcopy(valid)
            unsafe_extra["command"] = "run everything"
            rejected_extra = await create_runtime_task(harness, unsafe_extra)
            assert rejected_extra.status_code == 422
            assert rejected_extra.json()["detail"] == "invalid_unified_work_runtime_task_contract"

            bad_digest = deepcopy(valid)
            bad_digest["plan_sha256"] = "b" * 64
            rejected_digest = await create_runtime_task(harness, bad_digest)
            assert rejected_digest.status_code == 409
            assert (
                rejected_digest.json()["detail"] == "unified_work_runtime_task_plan_digest_mismatch"
            )

            bad_package = deepcopy(valid)
            bad_package["work_package_id"] = "wp_missing-1"
            rejected_package = await create_runtime_task(harness, bad_package)
            assert rejected_package.status_code == 409
            assert (
                rejected_package.json()["detail"] == "unified_work_runtime_task_package_not_in_plan"
            )

            wrong_scope = deepcopy(valid)
            wrong_scope["tenant_id"] = str(uuid4())
            rejected_scope = await create_runtime_task(harness, wrong_scope)
            assert rejected_scope.status_code == 409
            assert rejected_scope.json()["detail"] == "unified_work_runtime_task_scope_mismatch"

            draft_sha256 = await store_plan(
                harness,
                plan_id="uwp_runtime-42-v2",
                approved=False,
            )
            draft_task = runtime_task(
                harness,
                plan_id="uwp_runtime-42-v2",
                plan_sha256=draft_sha256,
            )
            draft_task["runtime_task_id"] = "urt_runtime-2"
            rejected_draft = await create_runtime_task(harness, draft_task)
            assert rejected_draft.status_code == 409
            assert rejected_draft.json()["detail"] == "unified_work_runtime_task_plan_not_approved"

            stored = await create_runtime_task(harness, valid)
            assert stored.status_code == 201
            changed = deepcopy(valid)
            changed["plan_sha256"] = "c" * 64
            conflict = await create_runtime_task(harness, changed)
            assert conflict.status_code == 409
            assert conflict.json()["detail"] == "unified_work_runtime_task_conflict"

            same_package = deepcopy(valid)
            same_package["runtime_task_id"] = "urt_runtime-3"
            package_conflict = await create_runtime_task(harness, same_package)
            assert package_conflict.status_code == 409
            assert package_conflict.json()["detail"] == "unified_work_runtime_task_conflict"

            admin_sha256 = await store_plan(
                harness,
                plan_id="uwp_runtime-42-v3",
                approved=True,
            )
            admin_task = runtime_task(
                harness,
                plan_id="uwp_runtime-42-v3",
                plan_sha256=admin_sha256,
            )
            admin_task["runtime_task_id"] = "urt_runtime-4"
            harness.as_user("admin")
            inherited_admin = await create_runtime_task(harness, admin_task)
            assert inherited_admin.status_code == 201
            assert inherited_admin.json()["task"]["registered_by"] == str(harness.users["admin"])

            harness.as_user("outsider")
            hidden = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/runtime-tasks"
            )
            assert hidden.status_code == 404
            assert hidden.json()["detail"] == "project_not_found"

    asyncio.run(scenario())
