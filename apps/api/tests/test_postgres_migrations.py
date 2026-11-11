import asyncio
import os
from uuid import uuid4

import asyncpg
import pytest
from alembic import command
from alembic.config import Config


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

    async def verify() -> None:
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
        finally:
            await connection.close()

    asyncio.run(verify())
    command.downgrade(config, "20261110_01")
