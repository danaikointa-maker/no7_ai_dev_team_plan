import asyncio
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from fastapi import Request
from httpx import ASGITransport, AsyncClient
from no7_api import approvals, main
from no7_api.auth import get_current_user
from no7_api.database import database_url, get_db_session
from no7_api.models import AuditLog, OfficeTask, ProjectMembership, TenantMembership, User
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


async def verify_postgres_api_scope_and_concurrency(
    tenant_id, project_id, creator_id, member_id, outsider_id
) -> None:
    engine = create_async_engine(database_url())
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_db():
        async with factory() as session:
            yield session

    async def override_user(request: Request) -> User | None:
        user_id = UUID(request.headers.get("x-test-user", str(creator_id)))
        async with factory() as session:
            return await session.get(User, user_id)

    main.app.dependency_overrides[get_db_session] = override_db
    main.app.dependency_overrides[get_current_user] = override_user
    try:
        async with AsyncClient(
            transport=ASGITransport(app=main.app),
            base_url="http://test",
            headers={"x-test-user": str(creator_id)},
        ) as client:
            assert (await client.get(f"/api/v1/tenants/{tenant_id}")).status_code == 200
            assert (await client.get(f"/api/v1/projects/{project_id}")).status_code == 200
            member_hidden = await client.get(
                f"/api/v1/projects/{project_id}", headers={"x-test-user": str(member_id)}
            )
            assert member_hidden.status_code == 404

            reactivated = await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(member_id), "role": "member"},
            )
            assert reactivated.status_code == 201
            added_owner = await client.post(
                f"/api/v1/projects/{project_id}/members",
                json={"user_id": str(member_id), "role": "owner"},
            )
            assert added_owner.status_code == 201

            # PostgreSQL row locks must serialize duplicate requests/approval clicks.
            from no7_api.models import OfficeApproval
            from test_office_approvals import (
                payload,
                upload_required_artifacts,
                with_required_artifacts,
            )

            configured = await client.patch(
                f"/api/v1/projects/{project_id}",
                json={"repository_url": "https://github.com/acme/office-test"},
            )
            assert configured.status_code == 200
            inbox = f"/api/v1/projects/{project_id}/approvals"
            request_body, artifacts = with_required_artifacts(payload())
            requests = await asyncio.gather(
                *[
                    client.post(inbox, json=request_body, headers={"x-test-user": str(member_id)})
                    for _ in range(2)
                ]
            )
            assert [response.status_code for response in requests] == [201, 201]
            approval = requests[0].json()
            assert requests[1].json()["id"] == approval["id"]
            await upload_required_artifacts(client, inbox, approval, request_body, artifacts)
            decisions = await asyncio.gather(
                *[
                    client.post(
                        inbox + f"/{approval['id']}/decision",
                        json={"decision": "approve", "fingerprint": approval["fingerprint"]},
                    )
                    for _ in range(2)
                ]
            )
            assert sorted(response.status_code for response in decisions) == [200, 409]
            async with factory() as session:
                stored = await session.get(OfficeApproval, UUID(approval["id"]))
                assert stored.state == "queued"
                # Preserve application evidence by blocking non-empty rollback.
            async with factory() as session:
                reviewer = User(oidc_subject=f"review|{uuid4()}", email=f"{uuid4()}@example.test")
                session.add(reviewer)
                await session.flush()
                session.add(
                    TenantMembership(tenant_id=tenant_id, user_id=reviewer.id, role="member")
                )
                await session.flush()
                session.add(
                    ProjectMembership(
                        tenant_id=tenant_id,
                        project_id=project_id,
                        user_id=reviewer.id,
                        role="reviewer",
                    )
                )
                await session.commit()
            inspections = await asyncio.gather(
                *[
                    client.post(
                        inbox + f"/{approval['id']}/review",
                        json={"fingerprint": approval["fingerprint"]},
                        headers={"x-test-user": str(reviewer.id)},
                    )
                    for _ in range(2)
                ]
            )
            assert sorted(response.status_code for response in inspections) == [200, 409]
            completed = next(
                response.json() for response in inspections if response.status_code == 200
            )
            assert completed["execution_enabled"] is False
            assert completed["artifact_content_verified"] is False
            review_decisions = await asyncio.gather(
                *[
                    client.post(
                        inbox + f"/{approval['id']}/review-decision",
                        json={
                            "fingerprint": approval["fingerprint"],
                            "decision": "accepted",
                            "inspected_artifacts": True,
                        },
                        headers={"x-test-user": str(reviewer.id)},
                    )
                    for _ in range(2)
                ]
            )
            assert sorted(response.status_code for response in review_decisions) == [200, 409]
            review_result = next(
                response.json() for response in review_decisions if response.status_code == 200
            )
            assert review_result["review_decision"] == "accepted"
            assert review_result["state"] == "queued"
            assert review_result["execution_enabled"] is False

            from sqlalchemy import delete

            async with factory() as session:
                # Test-only cleanup allows the migration test below to downgrade.
                await session.execute(
                    delete(OfficeApproval).where(OfficeApproval.id == UUID(approval["id"]))
                )
                await session.commit()

            concurrent_removals = await asyncio.gather(
                client.delete(
                    f"/api/v1/projects/{project_id}/members/{member_id}",
                    headers={"x-test-user": str(creator_id)},
                ),
                client.delete(
                    f"/api/v1/projects/{project_id}/members/{creator_id}",
                    headers={"x-test-user": str(member_id)},
                ),
            )
            assert sorted(response.status_code for response in concurrent_removals) == [204, 404]
            async with factory() as session:
                active_owners = await session.scalar(
                    select(func.count())
                    .select_from(ProjectMembership)
                    .where(
                        ProjectMembership.project_id == project_id,
                        ProjectMembership.role == "owner",
                        ProjectMembership.is_active.is_(True),
                    )
                )
                assert active_owners == 1

            created_project = await client.post(
                "/api/v1/projects",
                json={"tenant_id": str(tenant_id), "name": "API Isolation Check"},
            )
            assert created_project.status_code == 201
            new_project_id = created_project.json()["id"]
            added_member = await client.post(
                f"/api/v1/projects/{new_project_id}/members",
                json={"user_id": str(member_id), "role": "viewer"},
            )
            assert added_member.status_code == 201
            assert (
                await client.get(
                    f"/api/v1/projects/{new_project_id}",
                    headers={"x-test-user": str(member_id)},
                )
            ).status_code == 200

            removed = await client.delete(f"/api/v1/tenants/{tenant_id}/members/{member_id}")
            assert removed.status_code == 204
            hidden_after_removal = await client.get(
                f"/api/v1/projects/{new_project_id}",
                headers={"x-test-user": str(member_id)},
            )
            assert hidden_after_removal.status_code == 404
            readded = await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(member_id), "role": "admin"},
            )
            assert readded.status_code == 201
            # Tenant administration grants tenant-wide read visibility (role null, no membership),
            # never the project membership that the removal just revoked.
            admin_visible = await client.get(
                f"/api/v1/projects/{new_project_id}",
                headers={"x-test-user": str(member_id)},
            )
            assert admin_visible.status_code == 200
            assert admin_visible.json()["role"] is None

            async with factory() as session:
                revoked = await session.scalar(
                    select(ProjectMembership).where(
                        ProjectMembership.project_id == UUID(new_project_id),
                        ProjectMembership.user_id == member_id,
                    )
                )
                assert revoked is not None and revoked.is_active is False
                audit = await session.scalar(
                    select(AuditLog).where(AuditLog.action == "tenant.member_removed")
                )
                assert audit is not None
                assert audit.details["project_memberships_revoked"] >= 1

            racing_create, racing_removal = await asyncio.gather(
                client.post(
                    "/api/v1/projects",
                    json={"tenant_id": str(tenant_id), "name": "Concurrent Tenant Project"},
                    headers={"x-test-user": str(member_id)},
                ),
                client.delete(f"/api/v1/tenants/{tenant_id}/members/{member_id}"),
            )
            assert racing_removal.status_code == 204
            assert racing_create.status_code in {201, 404}
            race_project_id = (
                racing_create.json()["id"] if racing_create.status_code == 201 else None
            )
            if race_project_id is not None:
                race_access = await client.get(
                    f"/api/v1/projects/{race_project_id}",
                    headers={"x-test-user": str(member_id)},
                )
                assert race_access.status_code == 404

            reactivated_again = await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(member_id), "role": "member"},
            )
            assert reactivated_again.status_code == 201
            if race_project_id is not None:
                race_access_after_reactivation = await client.get(
                    f"/api/v1/projects/{race_project_id}",
                    headers={"x-test-user": str(member_id)},
                )
                assert race_access_after_reactivation.status_code == 404

            owner_transfers = await asyncio.gather(
                client.post(
                    f"/api/v1/tenants/{tenant_id}/transfer-owner",
                    json={"user_id": str(member_id)},
                ),
                client.post(
                    f"/api/v1/tenants/{tenant_id}/transfer-owner",
                    json={"user_id": str(member_id)},
                ),
            )
            assert sorted(response.status_code for response in owner_transfers) == [200, 403]
            async with factory() as session:
                active_tenant_owners = await session.scalar(
                    select(func.count())
                    .select_from(TenantMembership)
                    .where(
                        TenantMembership.tenant_id == tenant_id,
                        TenantMembership.role == "owner",
                        TenantMembership.is_active.is_(True),
                    )
                )
                assert active_tenant_owners == 1

            admin_tenants = await client.get(
                "/api/v1/tenants", headers={"x-test-user": str(outsider_id)}
            )
            assert admin_tenants.status_code == 200
            assert any(tenant["id"] == str(tenant_id) for tenant in admin_tenants.json())
            admin_project = await client.post(
                "/api/v1/projects",
                json={"tenant_id": str(tenant_id), "name": "Superadmin Project"},
                headers={"x-test-user": str(outsider_id)},
            )
            assert admin_project.status_code == 201
            assert admin_project.json()["role"] == "super_admin"
            assert (
                await client.get(
                    f"/api/v1/projects/{admin_project.json()['id']}",
                    headers={"x-test-user": str(outsider_id)},
                )
            ).status_code == 200
            async with factory() as session:
                membership = await session.scalar(
                    select(ProjectMembership).where(
                        ProjectMembership.project_id == UUID(admin_project.json()["id"]),
                        ProjectMembership.user_id == outsider_id,
                    )
                )
                assert membership is None
    finally:
        main.app.dependency_overrides.clear()
        await engine.dispose()


async def verify_postgres_office_claim_fencing(tenant_id, super_admin_id) -> None:
    """PostgreSQL must fence competing claims and serialize dependency fanout."""
    engine = create_async_engine(database_url())
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_db():
        async with factory() as session:
            yield session

    async def override_user(request: Request) -> User | None:
        user_id = UUID(request.headers.get("x-test-user", str(super_admin_id)))
        async with factory() as session:
            return await session.get(User, user_id)

    main.app.dependency_overrides[get_db_session] = override_db
    main.app.dependency_overrides[get_current_user] = override_user
    project_id: UUID | None = None
    try:
        async with AsyncClient(
            transport=ASGITransport(app=main.app),
            base_url="http://test",
            headers={"x-test-user": str(super_admin_id)},
        ) as client:
            created_project = await client.post(
                "/api/v1/projects",
                json={"tenant_id": str(tenant_id), "name": "Concurrent Office claim"},
            )
            assert created_project.status_code == 201
            project_id = UUID(created_project.json()["id"])
            url = f"/api/v1/projects/{project_id}/office-tasks"
            payload = json.loads(
                (
                    Path(__file__).resolve().parents[3] / "examples" / "office-task-v1.json"
                ).read_text(encoding="utf-8")
            )
            payload["project_id"] = str(project_id)
            payload["expires_at"] = (datetime.now(UTC) + timedelta(minutes=10)).isoformat()
            submitted = await client.post(
                url, json=payload, headers={"Idempotency-Key": "postgres-claim-task-001"}
            )
            assert submitted.status_code == 201
            dependent_payload = {**payload, "depends_on": [submitted.json()["id"]]}
            dependent = await client.post(
                url,
                json=dependent_payload,
                headers={"Idempotency-Key": "postgres-dependent-task-01"},
            )
            assert dependent.status_code == 201
            assert dependent.json()["state"] == "blocked"
            issued = await client.post(url + "/worker-credentials", json={"name": "pg-worker"})
            assert issued.status_code == 201
            headers = {"X-No7-Office-Worker": issued.json()["token"]}
            claims = await asyncio.gather(
                client.post(url + "/claim", json={}, headers=headers),
                client.post(url + "/claim", json={}, headers=headers),
            )
            assert sorted(response.status_code for response in claims) == [200, 204]
            lease = next(response.json() for response in claims if response.status_code == 200)
            completed = await client.post(
                f"{url}/{lease['id']}/complete",
                json={"lease_generation": lease["lease_generation"]},
                headers=headers,
            )
            assert completed.status_code == 200
            assert completed.json()["state"] == "completed"
            assert completed.json()["attempt_count"] == 1
            ready = await client.get(url + "?state=queued")
            assert [row["id"] for row in ready.json()] == [dependent.json()["id"]]
            async with factory() as session:
                task = await session.get(OfficeTask, UUID(dependent.json()["id"]))
                assert task is not None
                assert task.state == "queued"

            fanout_parent = await client.post(
                url,
                json=payload,
                headers={"Idempotency-Key": "postgres-fanout-parent-01"},
            )
            assert fanout_parent.status_code == 201
            fanout_payload = {**payload, "depends_on": [fanout_parent.json()["id"]]}
            fanout_requests = await asyncio.gather(
                client.post(
                    url,
                    json=fanout_payload,
                    headers={"Idempotency-Key": "postgres-fanout-child-a1"},
                ),
                client.post(
                    url,
                    json=fanout_payload,
                    headers={"Idempotency-Key": "postgres-fanout-child-b1"},
                ),
            )
            assert sorted(response.status_code for response in fanout_requests) == [201, 409]
            refused = next(response for response in fanout_requests if response.status_code == 409)
            assert refused.json()["detail"] == "office_task_dependency_fanout_limit"
    finally:
        if project_id is not None:
            async with engine.begin() as connection:
                await connection.execute(
                    text(
                        "DELETE FROM audit_logs WHERE project_id = :project_id "
                        "AND action = 'office.task_claimed'"
                    ),
                    {"project_id": project_id},
                )
                await connection.execute(
                    text("DELETE FROM projects WHERE id = :project_id"),
                    {"project_id": project_id},
                )
        main.app.dependency_overrides.pop(get_db_session, None)
        main.app.dependency_overrides.pop(get_current_user, None)
        await engine.dispose()


def test_postgres_migration_backfills_tenant_scope(monkeypatch, tmp_path) -> None:
    if os.getenv("NO7_TEST_POSTGRES") != "1":
        pytest.skip("set NO7_TEST_POSTGRES=1 to run the disposable PostgreSQL migration test")

    config = Config("alembic.ini")
    command.upgrade(config, "20261110_01")

    creator_id, member_id, outsider_id, project_id, attempt_backfill_id = (
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
    )

    async def scenario() -> None:
        connection = await asyncpg.connect(
            host=os.environ["NO7_DATABASE_HOST"],
            port=int(os.getenv("NO7_DATABASE_PORT", "5432")),
            user=os.environ["NO7_DATABASE_USER"],
            password=os.environ["NO7_DATABASE_PASSWORD"],
            database=os.environ["NO7_DATABASE_NAME"],
        )
        try:
            await connection.execute(
                "INSERT INTO users (id, oidc_subject, email) "
                "VALUES ($1, $2, $3), ($4, $5, $6), ($7, $8, $9)",
                creator_id,
                "legacy|creator",
                "creator@example.test",
                member_id,
                "legacy|member",
                "member@example.test",
                outsider_id,
                "legacy|outsider",
                "outsider@example.test",
            )
            await connection.execute(
                "INSERT INTO projects (id, name, created_by) VALUES ($1, $2, $3)",
                project_id,
                "Legacy Project",
                creator_id,
            )
            await connection.execute(
                "INSERT INTO project_memberships (id, project_id, user_id, role, is_active) "
                "VALUES ($1, $2, $3, 'owner', TRUE), ($4, $2, $5, 'viewer', FALSE)",
                uuid4(),
                project_id,
                creator_id,
                uuid4(),
                member_id,
            )
            await connection.execute(
                "INSERT INTO audit_logs "
                "(id, actor_user_id, project_id, action, resource_type, resource_id, details) "
                "VALUES ($1, $2, $3, 'project.created', 'project', $4, '{}')",
                uuid4(),
                creator_id,
                project_id,
                str(project_id),
            )
        finally:
            await connection.close()

    asyncio.run(scenario())
    command.upgrade(config, "20261128_12")

    async def insert_pre_cap_task() -> None:
        connection = await asyncpg.connect(
            host=os.environ["NO7_DATABASE_HOST"],
            port=int(os.getenv("NO7_DATABASE_PORT", "5432")),
            user=os.environ["NO7_DATABASE_USER"],
            password=os.environ["NO7_DATABASE_PASSWORD"],
            database=os.environ["NO7_DATABASE_NAME"],
        )
        try:
            tenant_id = await connection.fetchval(
                "SELECT tenant_id FROM projects WHERE id = $1", project_id
            )
            await connection.execute(
                "INSERT INTO office_tasks "
                "(id, tenant_id, project_id, requester_id, idempotency_key, "
                "request_fingerprint, task_type, state, task_contract, expires_at, "
                "lease_generation) "
                "VALUES ($1, $2, $3, $4, $5, $6, 'documentation', 'queued', $7::json, "
                "NOW() + interval '1 hour', 2)",
                attempt_backfill_id,
                tenant_id,
                project_id,
                creator_id,
                "migration-attempt-backfill",
                "1" * 64,
                json.dumps({"limits": {"max_attempts": 3}}),
            )
        finally:
            await connection.close()

    asyncio.run(insert_pre_cap_task())
    command.upgrade(config, "head")

    async def verify():
        connection = await asyncpg.connect(
            host=os.environ["NO7_DATABASE_HOST"],
            port=int(os.getenv("NO7_DATABASE_PORT", "5432")),
            user=os.environ["NO7_DATABASE_USER"],
            password=os.environ["NO7_DATABASE_PASSWORD"],
            database=os.environ["NO7_DATABASE_NAME"],
        )
        try:
            project = await connection.fetchrow(
                "SELECT tenant_id FROM projects WHERE id = $1", project_id
            )
            assert project is not None
            tenant_id = project["tenant_id"]

            tenant = await connection.fetchrow("SELECT name FROM tenants WHERE id = $1", tenant_id)
            assert tenant["name"] == "Legacy: Legacy Project"

            actor_nullable = await connection.fetchval(
                "SELECT is_nullable FROM information_schema.columns "
                "WHERE table_name = 'audit_logs' AND column_name = 'actor_user_id'"
            )
            assert actor_nullable == "YES"
            assert (
                await connection.fetchval("SELECT to_regclass('public.office_tasks')")
                == "office_tasks"
            )
            assert (
                await connection.fetchval("SELECT to_regclass('public.office_worker_credentials')")
                == "office_worker_credentials"
            )
            assert (
                await connection.fetchval("SELECT to_regclass('public.office_task_dependencies')")
                == "office_task_dependencies"
            )
            lease_columns = {
                row["column_name"]
                for row in await connection.fetch(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_name = 'office_tasks'"
                )
            }
            assert {
                "lease_generation",
                "leased_by_credential_id",
                "lease_expires_at",
                "completed_at",
                "attempt_count",
            } <= lease_columns
            assert (
                await connection.fetchval(
                    "SELECT attempt_count FROM office_tasks WHERE id = $1", attempt_backfill_id
                )
                == 2
            )
            await connection.execute("DELETE FROM office_tasks WHERE id = $1", attempt_backfill_id)

            audit_indexes = {
                row["indexname"]
                for row in await connection.fetch(
                    "SELECT indexname FROM pg_indexes WHERE tablename = 'audit_logs'"
                )
            }
            assert {
                "ix_audit_logs_tenant_created",
                "ix_audit_logs_project_created",
                "ix_audit_logs_tenant_actor_created",
                "ix_audit_logs_project_actor_created",
            } <= audit_indexes

            memberships = await connection.fetch(
                "SELECT user_id, role, is_active FROM tenant_memberships "
                "WHERE tenant_id = $1 ORDER BY role DESC",
                tenant_id,
            )
            tenant_memberships = {row["user_id"]: row for row in memberships}
            assert tenant_memberships[creator_id]["role"] == "owner"
            assert tenant_memberships[creator_id]["is_active"] is True
            assert tenant_memberships[member_id]["role"] == "member"
            assert tenant_memberships[member_id]["is_active"] is False

            project_memberships = await connection.fetch(
                "SELECT tenant_id, user_id, is_active FROM project_memberships "
                "WHERE project_id = $1",
                project_id,
            )
            assert len(project_memberships) == 2
            assert all(row["tenant_id"] == tenant_id for row in project_memberships)

            audit = await connection.fetchrow(
                "SELECT tenant_id FROM audit_logs WHERE project_id = $1", project_id
            )
            assert audit["tenant_id"] == tenant_id

            with pytest.raises(asyncpg.ForeignKeyViolationError):
                async with connection.transaction():
                    await connection.execute(
                        "INSERT INTO project_memberships "
                        "(id, tenant_id, project_id, user_id, role, is_active) "
                        "VALUES ($1, $2, $3, $4, 'viewer', TRUE)",
                        uuid4(),
                        uuid4(),
                        project_id,
                        outsider_id,
                    )
            await connection.execute(
                "UPDATE users SET global_role = 'super_admin' WHERE id = $1", outsider_id
            )
            return tenant_id
        finally:
            await connection.close()

    from no7_api import office_tasks

    monkeypatch.setattr(
        approvals,
        "get_settings",
        lambda: type("Settings", (), {"artifact_root": str(tmp_path)})(),
    )

    monkeypatch.setattr(office_tasks, "MAX_TASK_DEPENDENTS", 1)
    tenant_id = asyncio.run(verify())
    asyncio.run(
        verify_postgres_api_scope_and_concurrency(
            tenant_id, project_id, creator_id, member_id, outsider_id
        )
    )
    asyncio.run(verify_postgres_office_claim_fencing(tenant_id, outsider_id))
    credential_id = uuid4()
    task_id = uuid4()

    async def insert_and_remove_credential(remove: bool = False) -> None:
        connection = await asyncpg.connect(
            host=os.environ["NO7_DATABASE_HOST"],
            port=int(os.getenv("NO7_DATABASE_PORT", "5432")),
            user=os.environ["NO7_DATABASE_USER"],
            password=os.environ["NO7_DATABASE_PASSWORD"],
            database=os.environ["NO7_DATABASE_NAME"],
        )
        try:
            if remove:
                await connection.execute(
                    "DELETE FROM office_worker_credentials WHERE id = $1", credential_id
                )
            else:
                await connection.execute(
                    "INSERT INTO office_worker_credentials "
                    "(id, tenant_id, project_id, created_by, token_hash, name, expires_at) "
                    "VALUES ($1, $2, $3, $4, $5, 'migration-proof', NOW() + interval '1 hour')",
                    credential_id,
                    tenant_id,
                    project_id,
                    creator_id,
                    "a" * 64,
                )
        finally:
            await connection.close()

    async def insert_and_remove_task(remove: bool = False) -> None:
        connection = await asyncpg.connect(
            host=os.environ["NO7_DATABASE_HOST"],
            port=int(os.getenv("NO7_DATABASE_PORT", "5432")),
            user=os.environ["NO7_DATABASE_USER"],
            password=os.environ["NO7_DATABASE_PASSWORD"],
            database=os.environ["NO7_DATABASE_NAME"],
        )
        try:
            if remove:
                await connection.execute("DELETE FROM office_tasks WHERE id = $1", task_id)
            else:
                await connection.execute(
                    "INSERT INTO office_tasks "
                    "(id, tenant_id, project_id, requester_id, idempotency_key, "
                    "request_fingerprint, task_type, state, task_contract, expires_at) "
                    "VALUES ($1, $2, $3, $4, $5, $6, 'documentation', 'queued', '{}', "
                    "NOW() + interval '1 hour')",
                    task_id,
                    tenant_id,
                    project_id,
                    creator_id,
                    "migration-downgrade-proof",
                    "0" * 64,
                )
        finally:
            await connection.close()

    async def set_task_state(state: str) -> None:
        connection = await asyncpg.connect(
            host=os.environ["NO7_DATABASE_HOST"],
            port=int(os.getenv("NO7_DATABASE_PORT", "5432")),
            user=os.environ["NO7_DATABASE_USER"],
            password=os.environ["NO7_DATABASE_PASSWORD"],
            database=os.environ["NO7_DATABASE_NAME"],
        )
        try:
            await connection.execute(
                "UPDATE office_tasks SET state = $1, lease_generation = 1, "
                "lease_expires_at = NOW() + interval '1 minute' WHERE id = $2",
                state,
                task_id,
            )
        finally:
            await connection.close()

    asyncio.run(insert_and_remove_task())
    asyncio.run(set_task_state("expired"))
    with pytest.raises(RuntimeError, match="refusing to remove Office task expiry history"):
        command.downgrade(config, "20261128_13")
    asyncio.run(set_task_state("completed"))
    with pytest.raises(
        RuntimeError, match="refusing to remove Office task completion/dependency history"
    ):
        command.downgrade(config, "20261128_11")
    asyncio.run(set_task_state("queued"))
    asyncio.run(set_task_state("leased"))
    with pytest.raises(RuntimeError, match="refusing to remove active Office task leases"):
        command.downgrade(config, "20261128_10")
    asyncio.run(set_task_state("queued"))
    command.downgrade(config, "20261128_10")

    asyncio.run(insert_and_remove_credential())
    with pytest.raises(RuntimeError, match="refusing to remove Office worker credential history"):
        command.downgrade(config, "20261128_09")
    asyncio.run(insert_and_remove_credential(remove=True))
    command.downgrade(config, "20261128_09")
    with pytest.raises(RuntimeError, match="refusing to remove non-empty office task backlog"):
        command.downgrade(config, "20261128_08")
    asyncio.run(insert_and_remove_task(remove=True))
    command.downgrade(config, "20261128_08")
    # The API paths above intentionally write platform audit rows without an actor.
    # Downgrading 20261110_06 would make actor_user_id NOT NULL and must refuse to
    # strand those rows. Keep the disposable database at the last compatible schema.
    with pytest.raises(IntegrityError, match="actor_user_id"):
        command.downgrade(config, "20261110_01")

    async def verify_guarded_downgrade() -> None:
        connection = await asyncpg.connect(
            host=os.environ["NO7_DATABASE_HOST"],
            port=int(os.getenv("NO7_DATABASE_PORT", "5432")),
            user=os.environ["NO7_DATABASE_USER"],
            password=os.environ["NO7_DATABASE_PASSWORD"],
            database=os.environ["NO7_DATABASE_NAME"],
        )
        try:
            # Alembic rolls the whole downgrade command back, including earlier revisions.
            assert await connection.fetchval("SELECT version_num FROM alembic_version") == (
                "20261128_08"
            )
            assert (
                await connection.fetchval(
                    "SELECT COUNT(*) FROM audit_logs WHERE actor_user_id IS NULL"
                )
                > 0
            )
        finally:
            await connection.close()

    asyncio.run(verify_guarded_downgrade())


def test_audit_composite_indexes_are_declared_on_the_model() -> None:
    declared = {index.name for index in AuditLog.__table__.indexes}
    assert {
        "ix_audit_logs_tenant_created",
        "ix_audit_logs_project_created",
        "ix_audit_logs_tenant_actor_created",
        "ix_audit_logs_project_actor_created",
    } <= declared
    columns = {
        index.name: [column.name for column in index.columns]
        for index in AuditLog.__table__.indexes
    }
    # The actor filter reads one scope, one account, newest first: indexes must follow that order.
    assert columns["ix_audit_logs_tenant_actor_created"] == [
        "tenant_id",
        "actor_user_id",
        "created_at",
        "id",
    ]
    assert columns["ix_audit_logs_project_actor_created"] == [
        "project_id",
        "actor_user_id",
        "created_at",
        "id",
    ]
