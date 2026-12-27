import asyncio
import os
from uuid import UUID, uuid4

import asyncpg
import pytest
from alembic import command
from alembic.config import Config
from fastapi import Request
from httpx import ASGITransport, AsyncClient
from no7_api import main
from no7_api.auth import get_current_user
from no7_api.database import database_url, get_db_session
from no7_api.models import AuditLog, CentralTask, ProjectMembership, TenantMembership, User
from sqlalchemy import event, func, select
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
            # Exercise canonical task authority on the migrated PostgreSQL schema.
            tasks_url = f"/api/v1/projects/{new_project_id}/tasks"
            created_task = await client.post(tasks_url, json={"title": "Concurrent task"})
            assert created_task.status_code == 201
            task_id = created_task.json()["id"]
            task_url = f"{tasks_url}/{task_id}"
            # Both independent HTTP requests carry v1; exactly one may commit.
            updates = await asyncio.gather(
                client.patch(task_url, json={"title": "Writer A", "version": 1}),
                client.patch(task_url, json={"title": "Writer B", "version": 1}),
            )
            assert sorted(response.status_code for response in updates) == [200, 409]
            winner = next(response.json() for response in updates if response.status_code == 200)
            assert winner["version"] == 2

            # Same failure injection already covered on SQLite, now exercise real PG rollback.
            def reject_task_audit(_mapper, _connection, audit):
                if audit.resource_id == task_id and audit.action == "task.updated":
                    raise RuntimeError("synthetic PostgreSQL audit failure")

            event.listen(AuditLog, "before_insert", reject_task_audit)
            try:
                with pytest.raises(RuntimeError, match="synthetic PostgreSQL audit failure"):
                    await client.patch(task_url, json={"title": "Must roll back", "version": 2})
            finally:
                event.remove(AuditLog, "before_insert", reject_task_audit)
            current_task = (await client.get(task_url)).json()
            assert (current_task["title"], current_task["version"]) == (winner["title"], 2)
            hidden_headers = {"x-test-user": str(member_id)}
            assert (await client.get(task_url, headers=hidden_headers)).status_code == 404
            # outsider_id was deliberately promoted to super_admin in schema verification;
            # that identity has authorized global read, so do not assert it is hidden.
            cross_tenant_user = uuid4()
            async with factory() as session:
                session.add(
                    User(
                        id=cross_tenant_user,
                        oidc_subject=str(cross_tenant_user),
                        email=f"{cross_tenant_user}@example.test",
                    )
                )
                await session.commit()
            assert (
                await client.get(task_url, headers={"x-test-user": str(cross_tenant_user)})
            ).status_code == 404
            assert (
                await client.patch(
                    task_url, headers=hidden_headers, json={"title": "Denied", "version": 2}
                )
            ).status_code == 404
            assert (
                await client.get(f"/api/v1/projects/{project_id}/tasks/{task_id}")
            ).status_code == 404
            async with factory() as session:
                persisted = await session.get(CentralTask, UUID(task_id))
                assert persisted.title == winner["title"]
                assert persisted.version == 2
                audit_rows = list(
                    await session.scalars(select(AuditLog).where(AuditLog.resource_id == task_id))
                )
                assert sorted(row.action for row in audit_rows) == ["task.created", "task.updated"]
                assert all(row.actor_user_id == creator_id for row in audit_rows)
                assert all(row.project_id == UUID(new_project_id) for row in audit_rows)
                assert all(row.tenant_id == tenant_id for row in audit_rows)
            added_member = await client.post(
                f"/api/v1/projects/{new_project_id}/members",
                json={"user_id": str(member_id), "role": "viewer"},
            )
            assert added_member.status_code == 201
            assert (await client.get(task_url, headers=hidden_headers)).status_code == 200
            assert (
                await client.patch(
                    task_url, headers=hidden_headers, json={"title": "Viewer denied", "version": 2}
                )
            ).status_code == 403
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


def test_postgres_migration_backfills_tenant_scope() -> None:
    if os.getenv("NO7_TEST_POSTGRES") != "1":
        pytest.skip("set NO7_TEST_POSTGRES=1 to run the disposable PostgreSQL migration test")

    config = Config("alembic.ini")
    command.upgrade(config, "20261110_01")

    creator_id, member_id, outsider_id, project_id = uuid4(), uuid4(), uuid4(), uuid4()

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

            head_tables = {
                row["tablename"]
                for row in await connection.fetch(
                    "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
                )
            }
            assert {
                "kanbo_project_links",
                "cross_project_events",
                "cross_project_run_cursors",
                "kanbo_project_projections",
                "kanbo_task_projections",
                "unified_work_records",
                "unified_work_runtime_tasks",
                "unified_work_risky_action_approvals",
                "local_control_events",
                "local_control_run_cursors",
                "local_control_run_snapshots",
                "central_tasks",
            } <= head_tables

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

    tenant_id = asyncio.run(verify())
    asyncio.run(
        verify_postgres_api_scope_and_concurrency(
            tenant_id, project_id, creator_id, member_id, outsider_id
        )
    )
    command.downgrade(config, "20261110_01")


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
