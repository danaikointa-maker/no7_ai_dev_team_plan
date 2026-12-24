"""HTTP/RBAC checks for the local, immutable unified-work metadata registry."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from copy import deepcopy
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
    User,
)
from no7_api.unified_quality import compute_evidence_bundle_sha256, compute_qc_decision_sha256
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

DIGEST = "a" * 64


@dataclass
class RegistryHarness:
    client: AsyncClient
    active_user: dict[str, UUID]
    users: dict[str, UUID]
    tenant_id: UUID
    project_id: UUID
    factory: async_sessionmaker[AsyncSession]

    def as_user(self, name: str) -> None:
        self.active_user["id"] = self.users[name]


def intake(harness: RegistryHarness) -> dict:
    return {
        "schema_version": "1.0",
        "work_item_id": "uwi_registry-1",
        "tenant_id": str(harness.tenant_id),
        "project_id": str(harness.project_id),
        "origin": "manual_request",
        "origin_ref": "request-registry-1",
        "source_snapshot_sha256": DIGEST,
        "intake_mode": "new_work",
        "review_scope": "metadata_only",
        "risk_class": "standard",
        "state": "intake",
        "labels": ["registry"],
        "correlation_id": str(uuid4()),
        "recorded_at": "2026-12-02T00:00:00Z",
    }


def plan(harness: RegistryHarness, *, approved: bool = True) -> dict:
    approval = None
    status = "awaiting_owner_approval"
    if approved:
        approval = {
            "approval_ref": "approval-registry-1",
            "approver_user_id": str(harness.users["owner"]),
            "approver_role": "owner",
            "decision": "approved",
            "decided_at": "2026-12-02T00:05:00Z",
        }
        status = "approved"
    return {
        "schema_version": "1.0",
        "plan_id": "uwp_registry-1",
        "work_item_id": "uwi_registry-1",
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
                "package_id": "wp_impl-1",
                "department": "engineering",
                "action": "implementation",
                "execution_mode": "proposal_only",
                "depends_on": [],
                "input_refs": ["brief-registry-1"],
                "output_refs": ["artifact-registry-1"],
                "required_gates": ["owner_approval"],
            }
        ],
    }


def evidence(harness: RegistryHarness, *, evidence_type: str) -> dict:
    producer = {
        "implementation": ("developer", "engineering", "uev_impl-1", "artifact-impl-1"),
        "test": ("qa", "qa", "uev_test-1", "artifact-test-1"),
    }[evidence_type]
    return {
        "schema_version": "1.0",
        "evidence_id": producer[2],
        "mode": "metadata_only",
        "tenant_id": str(harness.tenant_id),
        "no7_project_id": str(harness.project_id),
        "work_item_id": "uwi_registry-1",
        "plan_id": "uwp_registry-1",
        "work_package_id": "wp_impl-1",
        "evidence_type": evidence_type,
        "result": "passed",
        "artifact_ref": producer[3],
        "artifact_sha256": "b" * 64 if evidence_type == "implementation" else "c" * 64,
        "produced_by": {
            "actor_kind": "human",
            "actor_ref": f"{producer[0]}-registry-1",
            "human_user_id": str(harness.users[producer[0]]),
            "producer_role": producer[1],
        },
        "produced_at": "2026-12-02T00:10:00Z"
        if evidence_type == "implementation"
        else "2026-12-02T00:11:00Z",
        "redaction_state": "verified",
    }


def qc_decision(harness: RegistryHarness, records: list[dict], *, reviewer: str) -> dict:
    document = {
        "schema_version": "1.0",
        "qc_decision_id": "uqc_registry-1",
        "mode": "review_only",
        "tenant_id": str(harness.tenant_id),
        "no7_project_id": str(harness.project_id),
        "work_item_id": "uwi_registry-1",
        "plan_id": "uwp_registry-1",
        "work_package_id": "wp_impl-1",
        "evidence_refs": ["uev_impl-1", "uev_test-1"],
        "evidence_bundle_sha256": compute_evidence_bundle_sha256(records),
        "reviewed_by": {"user_id": str(harness.users[reviewer]), "role": "reviewer"},
        "reviewed_at": "2026-12-02T00:12:00Z",
        "decision": "passed",
        "handoff_state": "ready_for_delivery",
        "delivery_dispatch_state": "disabled",
        "qc_decision_sha256": "",
    }
    document["qc_decision_sha256"] = compute_qc_decision_sha256(document)
    return document


@asynccontextmanager
async def registry_test_app():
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
        name: User(oidc_subject=f"registry|{name}", email=f"{name}@example.test")
        for name in ("owner", "admin", "developer", "qa", "reviewer", "viewer", "outsider")
    }
    async with factory() as session:
        session.add_all(users.values())
        await session.flush()
        tenant = Tenant(name="Registry tenant", created_by=users["owner"].id)
        session.add(tenant)
        await session.flush()
        project = Project(
            tenant_id=tenant.id,
            name="Registry project",
            description="",
            created_by=users["owner"].id,
        )
        session.add(project)
        await session.flush()
        tenant_memberships = [
            TenantMembership(
                tenant_id=tenant.id,
                user_id=user.id,
                role="owner" if name == "owner" else "admin" if name == "admin" else "member",
            )
            for name, user in users.items()
            if name != "outsider"
        ]
        project_memberships = [
            ProjectMembership(
                tenant_id=tenant.id,
                project_id=project.id,
                user_id=users[name].id,
                role=role,
            )
            for name, role in {
                "owner": "owner",
                "developer": "developer",
                "qa": "reviewer",
                "reviewer": "reviewer",
                "viewer": "viewer",
            }.items()
        ]
        session.add_all(tenant_memberships)
        await session.flush()
        session.add_all(project_memberships)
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
            yield RegistryHarness(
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


async def create_record(harness: RegistryHarness, contract_type: str, document: dict):
    return await harness.client.post(
        f"/api/v1/projects/{harness.project_id}/unified-work/records",
        json={"contract_type": contract_type, "document": document},
    )


def test_registry_persists_a_gated_metadata_chain_and_project_audit() -> None:
    async def scenario() -> None:
        async with registry_test_app() as harness:
            harness.as_user("developer")
            stored_intake = await create_record(harness, "intake", intake(harness))
            assert stored_intake.status_code == 201
            assert stored_intake.json()["storage_state"] == "stored"

            harness.as_user("owner")
            stored_plan = await create_record(harness, "plan", plan(harness))
            assert stored_plan.status_code == 201
            assert stored_plan.json()["record"]["contract_type"] == "plan"

            implementation = evidence(harness, evidence_type="implementation")
            qa_test = evidence(harness, evidence_type="test")
            harness.as_user("developer")
            assert (await create_record(harness, "evidence", implementation)).status_code == 201
            harness.as_user("qa")
            assert (await create_record(harness, "evidence", qa_test)).status_code == 201

            # A human evidence producer cannot perform an independent QC review.
            harness.as_user("qa")
            dependent_qc = qc_decision(harness, [implementation, qa_test], reviewer="qa")
            rejected = await create_record(harness, "qc_decision", dependent_qc)
            assert rejected.status_code == 409
            assert rejected.json()["detail"] == "unified_work_qc_gate_failed"

            harness.as_user("reviewer")
            stored_qc = await create_record(
                harness,
                "qc_decision",
                qc_decision(harness, [implementation, qa_test], reviewer="reviewer"),
            )
            assert stored_qc.status_code == 201
            qc_id = stored_qc.json()["record"]["id"]

            harness.as_user("viewer")
            records = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/records",
                params={"contract_type": "evidence", "work_item_id": "uwi_registry-1"},
            )
            assert records.status_code == 200
            assert len(records.json()) == 2
            assert all("document" not in row for row in records.json())

            record = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/records/{qc_id}"
            )
            assert record.status_code == 200
            assert record.json()["document"]["delivery_dispatch_state"] == "disabled"

            harness.as_user("owner")
            audit = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/audit",
                params={"resource_type": "unified_work_record"},
            )
            assert audit.status_code == 200
            actions = [row["action"] for row in audit.json()]
            assert actions.count("unified_work.recorded") == 5
            assert actions.count("unified_work.approval_recorded") == 1
            assert {row["resource_type"] for row in audit.json()} == {"unified_work_record"}

    asyncio.run(scenario())


def test_registry_is_immutable_scoped_and_rbac_protected() -> None:
    async def scenario() -> None:
        async with registry_test_app() as harness:
            document = intake(harness)
            harness.as_user("developer")
            first = await create_record(harness, "intake", document)
            assert first.status_code == 201
            duplicate = await create_record(harness, "intake", document)
            assert duplicate.status_code == 200
            assert duplicate.json()["storage_state"] == "duplicate"
            assert duplicate.json()["record"]["id"] == first.json()["record"]["id"]

            changed = deepcopy(document)
            changed["origin_ref"] = "request-registry-2"
            conflict = await create_record(harness, "intake", changed)
            assert conflict.status_code == 409
            assert conflict.json()["detail"] == "unified_work_record_conflict"

            foreign_scope = deepcopy(document)
            foreign_scope["work_item_id"] = "uwi_registry-2"
            foreign_scope["tenant_id"] = str(uuid4())
            mismatch = await create_record(harness, "intake", foreign_scope)
            assert mismatch.status_code == 409
            assert mismatch.json()["detail"] == "unified_work_scope_mismatch"

            unsafe = deepcopy(document)
            unsafe["work_item_id"] = "uwi_registry-3"
            unsafe["origin_ref"] = "sk_live_" + "abcdefgh"
            rejected = await create_record(harness, "intake", unsafe)
            assert rejected.status_code == 422
            assert rejected.json()["detail"] == "invalid_unified_work_contract"

            harness.as_user("viewer")
            forbidden = await create_record(harness, "intake", intake(harness))
            assert forbidden.status_code == 403
            assert forbidden.json()["detail"] == "project_role_insufficient"
            visible = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/records"
            )
            assert visible.status_code == 200

            # A tenant Admin inherits access even without a project membership.
            harness.as_user("admin")
            inherited_read = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/records"
            )
            assert inherited_read.status_code == 200
            admin_intake = deepcopy(document)
            admin_intake["work_item_id"] = "uwi_registry-4"
            assert (await create_record(harness, "intake", admin_intake)).status_code == 201

            harness.as_user("outsider")
            hidden = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/unified-work/records"
            )
            assert hidden.status_code == 404
            assert hidden.json()["detail"] == "project_not_found"

            async with harness.factory() as session:
                rows = (
                    await session.scalars(
                        select(AuditLog).where(AuditLog.action == "unified_work.recorded")
                    )
                ).all()
                assert len(rows) == 2

    asyncio.run(scenario())


def test_registry_requires_a_recorded_intake_approved_plan_and_matching_owner() -> None:
    async def scenario() -> None:
        async with registry_test_app() as harness:
            harness.as_user("owner")
            missing_intake = await create_record(harness, "plan", plan(harness))
            assert missing_intake.status_code == 409
            assert missing_intake.json()["detail"] == "unified_work_intake_not_recorded"

            harness.as_user("developer")
            assert (await create_record(harness, "intake", intake(harness))).status_code == 201
            forged_approval = await create_record(harness, "plan", plan(harness))
            assert forged_approval.status_code == 403
            assert forged_approval.json()["detail"] == "unified_work_identity_mismatch"

            draft = plan(harness, approved=False)
            stored_draft = await create_record(harness, "plan", draft)
            assert stored_draft.status_code == 201
            harness.as_user("developer")
            blocked_evidence = await create_record(
                harness, "evidence", evidence(harness, evidence_type="implementation")
            )
            assert blocked_evidence.status_code == 409
            assert blocked_evidence.json()["detail"] == "unified_work_plan_not_approved"

    asyncio.run(scenario())
