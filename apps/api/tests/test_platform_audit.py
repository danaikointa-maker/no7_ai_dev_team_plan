import asyncio
from contextlib import asynccontextmanager

from httpx import ASGITransport, AsyncClient
from no7_api import main
from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import AuditLog, Base, TenantMembership, User
from no7_api.provisioning import provision_user, set_user_active
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@asynccontextmanager
async def platform_test_app():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async with factory() as session:
        operator = await provision_user(
            session,
            oidc_subject="platform|operator",
            email="operator@example.test",
            display_name="Operator",
            global_role="super_admin",
        )
        await provision_user(
            session,
            oidc_subject="platform|member",
            email="member@example.test",
            display_name="Member",
            actor_user_id=operator.id,
        )
        await provision_user(
            session,
            oidc_subject="platform|retired",
            email="retired@example.test",
            display_name="Retired",
            actor_user_id=operator.id,
        )
        await set_user_active(
            session,
            oidc_subject="platform|retired",
            is_active=False,
            actor_user_id=operator.id,
        )

    active_user = {"subject": "platform|operator"}

    async def override_db():
        async with factory() as session:
            yield session

    async def override_user():
        async with factory() as session:
            return await session.scalar(
                select(User).where(User.oidc_subject == active_user["subject"])
            )

    main.app.dependency_overrides[get_db_session] = override_db
    main.app.dependency_overrides[get_current_user] = override_user
    async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://test") as client:
        try:
            yield client, active_user, operator, factory
        finally:
            main.app.dependency_overrides.clear()
            await engine.dispose()


def test_platform_audit_readout_is_super_admin_only_and_account_scoped() -> None:
    async def scenario():
        async with platform_test_app() as (client, active_user, operator, _factory):
            full = await client.get("/api/v1/platform/audit")
            assert full.status_code == 200
            actions = [row["action"] for row in full.json()]
            assert actions == [
                "account.deactivated",
                "account.provisioned",
                "account.provisioned",
                "account.provisioned",
            ]
            assert {row["resource_type"] for row in full.json()} == {"account"}
            assert all(row["project_id"] is None for row in full.json())
            assert {row["actor_user_id"] for row in full.json()} == {None, str(operator.id)}

            account_prefix = await client.get(
                "/api/v1/platform/audit", params={"action_prefix": "account."}
            )
            assert len(account_prefix.json()) == 4
            assert {row["action"].split(".")[0] for row in account_prefix.json()} == {"account"}
            assert (
                await client.get(
                    "/api/v1/platform/audit", params={"action_prefix": "account.deactivated"}
                )
            ).status_code == 422

            deactivated = await client.get(
                "/api/v1/platform/audit", params={"action": "account.deactivated"}
            )
            assert [row["action"] for row in deactivated.json()] == ["account.deactivated"]
            assert deactivated.json()[0]["details"]["email"] == "retired@example.test"

            by_actor = await client.get(
                "/api/v1/platform/audit", params={"actor_user_id": str(operator.id)}
            )
            assert len(by_actor.json()) == 3
            assert {row["actor_user_id"] for row in by_actor.json()} == {str(operator.id)}

            account_kind = await client.get(
                "/api/v1/platform/audit", params={"resource_type": "account"}
            )
            assert len(account_kind.json()) == 4
            tenant_kind = await client.get(
                "/api/v1/platform/audit", params={"resource_type": "tenant"}
            )
            assert tenant_kind.json() == []

            assert (
                await client.get("/api/v1/platform/audit", params={"limit": 0})
            ).status_code == 422
            naive = await client.get(
                "/api/v1/platform/audit", params={"since": "2026-01-01T00:00:00"}
            )
            assert naive.status_code == 422
            assert naive.json()["detail"] == "since_must_include_timezone"

            tenant_scoped = await client.post("/api/v1/tenants", json={"name": "Platform trail"})
            assert tenant_scoped.status_code == 201
            after_tenant_work = await client.get("/api/v1/platform/audit")
            assert len(after_tenant_work.json()) == 4

            active_user["subject"] = "platform|member"
            forbidden = await client.get("/api/v1/platform/audit")
            assert forbidden.status_code == 403
            assert forbidden.json()["detail"] == "super_admin_required"

    asyncio.run(scenario())


def test_platform_audit_rows_are_re_sanitized_on_read() -> None:
    async def scenario():
        async with platform_test_app() as (client, _active_user, _operator, factory):
            async with factory() as session:
                session.add(
                    AuditLog(
                        actor_user_id=None,
                        tenant_id=None,
                        project_id=None,
                        action="account.provisioned",
                        resource_type="account",
                        resource_id="legacy",
                        details={"api_token": "secret", "note": "x" * 400},
                    )
                )
                await session.commit()

            rows = (await client.get("/api/v1/platform/audit")).json()
            legacy = next(row for row in rows if row["resource_id"] == "legacy")
            assert "api_token" not in legacy["details"]
            assert len(legacy["details"]["note"]) < 400

    asyncio.run(scenario())


def test_platform_tenant_registry_reports_size_and_status_for_super_admins() -> None:
    async def scenario():
        async with platform_test_app() as (client, active_user, _operator, factory):
            first = await client.post("/api/v1/tenants", json={"name": "Alpha"})
            assert first.status_code == 201
            first_id = first.json()["id"]
            second = await client.post("/api/v1/tenants", json={"name": "Beta"})
            assert second.status_code == 201

            async with factory() as session:
                members = await session.scalar(select(func.count()).select_from(TenantMembership))
                assert members == 2  # one owner membership per tenant

            project = await client.post(
                "/api/v1/projects", json={"tenant_id": first_id, "name": "Alpha project"}
            )
            assert project.status_code == 201

            registry = await client.get("/api/v1/platform/tenants")
            assert registry.status_code == 200
            by_name = {row["name"]: row for row in registry.json()}
            assert set(by_name) == {"Alpha", "Beta"}
            assert by_name["Alpha"]["active_member_count"] == 1
            assert by_name["Alpha"]["project_count"] == 1
            assert by_name["Alpha"]["status"] == "active"
            assert by_name["Beta"]["project_count"] == 0

            suspended = await client.patch(
                f"/api/v1/tenants/{first_id}/status", json={"status": "suspended"}
            )
            assert suspended.status_code == 200

            only_suspended = await client.get(
                "/api/v1/platform/tenants", params={"status": "suspended"}
            )
            assert [row["name"] for row in only_suspended.json()] == ["Alpha"]
            assert only_suspended.json()[0]["project_count"] == 1

            only_active = await client.get("/api/v1/platform/tenants", params={"status": "active"})
            assert [row["name"] for row in only_active.json()] == ["Beta"]

            assert (
                await client.get("/api/v1/platform/tenants", params={"status": "retired"})
            ).status_code == 422
            assert (
                await client.get("/api/v1/platform/tenants", params={"limit": 201})
            ).status_code == 422

            active_user["subject"] = "platform|member"
            forbidden = await client.get("/api/v1/platform/tenants")
            assert forbidden.status_code == 403
            assert forbidden.json()["detail"] == "super_admin_required"

    asyncio.run(scenario())
