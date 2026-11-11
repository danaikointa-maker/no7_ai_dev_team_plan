import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from httpx import ASGITransport, AsyncClient
from no7_api import main
from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import AuditLog, Base, ProjectMembership, User
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@asynccontextmanager
async def tenant_test_app():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    user_a = User(oidc_subject="tenant-issuer|a", email="tenant-a@example.test")
    user_b = User(oidc_subject="tenant-issuer|b", email="tenant-b@example.test")
    async with factory() as session:
        session.add_all([user_a, user_b])
        await session.commit()
        await session.refresh(user_a)
        await session.refresh(user_b)

    active_user = {"id": user_a.id}

    async def override_db():
        async with factory() as session:
            yield session

    async def override_user():
        async with factory() as session:
            return await session.get(User, active_user["id"])

    main.app.dependency_overrides[get_db_session] = override_db
    main.app.dependency_overrides[get_current_user] = override_user
    async with AsyncClient(transport=ASGITransport(app=main.app), base_url="http://test") as client:
        try:
            yield client, active_user, user_a, user_b, factory
        finally:
            main.app.dependency_overrides.clear()
            await engine.dispose()


def test_tenant_membership_roles_and_owner_transfer() -> None:
    async def scenario():
        async with tenant_test_app() as (client, active_user, user_a, user_b, _factory):
            created = await client.post("/api/v1/tenants", json={"name": "  Team One  "})
            assert created.status_code == 201
            tenant = created.json()
            tenant_id = tenant["id"]
            assert tenant["name"] == "Team One"
            assert tenant["role"] == "owner"

            active_user["id"] = user_b.id
            assert (await client.get(f"/api/v1/tenants/{tenant_id}")).status_code == 404
            assert (await client.get("/api/v1/tenants")).json() == []
            denied = await client.patch(f"/api/v1/tenants/{tenant_id}", json={"name": "Stolen"})
            assert denied.status_code == 404

            active_user["id"] = user_a.id
            added = await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "admin"},
            )
            assert added.status_code == 201
            assert added.json()["role"] == "admin"

            active_user["id"] = user_b.id
            member_view = await client.get(f"/api/v1/tenants/{tenant_id}")
            assert member_view.status_code == 200
            assert member_view.json()["role"] == "admin"
            peer_admin = await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_a.id), "role": "admin"},
            )
            assert peer_admin.status_code == 403
            update = await client.patch(
                f"/api/v1/tenants/{tenant_id}", json={"name": "Renamed by admin"}
            )
            assert update.status_code == 200
            assert update.json()["name"] == "Renamed by admin"

            active_user["id"] = user_a.id
            transfer = await client.post(
                f"/api/v1/tenants/{tenant_id}/transfer-owner",
                json={"user_id": str(user_b.id)},
            )
            assert transfer.status_code == 200
            assert transfer.json()["role"] == "owner"
            owner_removed = await client.delete(f"/api/v1/tenants/{tenant_id}/members/{user_b.id}")
            assert owner_removed.status_code == 409
            denied_transfer = await client.post(
                f"/api/v1/tenants/{tenant_id}/transfer-owner",
                json={"user_id": str(user_b.id)},
            )
            assert denied_transfer.status_code == 403

    asyncio.run(scenario())


def test_tenant_removal_revokes_project_access_and_reactivation_is_not_implicit() -> None:
    async def scenario():
        async with tenant_test_app() as (client, active_user, user_a, user_b, factory):
            tenant = (await client.post("/api/v1/tenants", json={"name": "Isolation"})).json()
            tenant_id = tenant["id"]
            add_tenant_member = await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "member"},
            )
            assert add_tenant_member.status_code == 201

            project = await client.post(
                "/api/v1/projects", json={"tenant_id": tenant_id, "name": "Scoped Project"}
            )
            assert project.status_code == 201
            project_id = UUID(project.json()["id"])
            project_member = await client.post(
                f"/api/v1/projects/{project_id}/members",
                json={"user_id": str(user_b.id), "role": "viewer"},
            )
            assert project_member.status_code == 201

            active_user["id"] = user_b.id
            assert (await client.get(f"/api/v1/projects/{project_id}")).status_code == 200
            active_user["id"] = user_a.id
            removed = await client.delete(f"/api/v1/tenants/{tenant_id}/members/{user_b.id}")
            assert removed.status_code == 204

            active_user["id"] = user_b.id
            assert (await client.get(f"/api/v1/projects/{project_id}")).status_code == 404
            active_user["id"] = user_a.id
            reactivated = await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "member"},
            )
            assert reactivated.status_code == 201

            active_user["id"] = user_b.id
            assert (await client.get(f"/api/v1/projects/{project_id}")).status_code == 404
            async with factory() as session:
                project_membership = await session.scalar(
                    select(ProjectMembership).where(
                        ProjectMembership.project_id == project_id,
                        ProjectMembership.user_id == user_b.id,
                    )
                )
                assert project_membership is not None
                assert project_membership.is_active is False
                audit = await session.scalar(
                    select(AuditLog).where(AuditLog.action == "tenant.member_removed")
                )
                assert audit is not None
                assert audit.details["project_memberships_revoked"] == 1

    asyncio.run(scenario())


def test_tenant_list_is_paginated_and_bounded() -> None:
    async def scenario():
        async with tenant_test_app() as (client, _active, _user_a, _user_b, _factory):
            tenant_ids = []
            for name in ("Alpha", "Beta", "Gamma"):
                created = await client.post("/api/v1/tenants", json={"name": name})
                assert created.status_code == 201
                tenant_ids.append(created.json()["id"])

            full = await client.get("/api/v1/tenants")
            assert full.status_code == 200
            assert sorted(row["id"] for row in full.json()) == sorted(tenant_ids)

            first_page = await client.get("/api/v1/tenants", params={"limit": 2, "offset": 0})
            second_page = await client.get("/api/v1/tenants", params={"limit": 2, "offset": 2})
            assert first_page.status_code == 200
            assert second_page.status_code == 200
            assert len(first_page.json()) == 2
            assert len(second_page.json()) == 1
            combined = [row["id"] for row in first_page.json() + second_page.json()]
            assert sorted(combined) == sorted(tenant_ids)
            empty = await client.get("/api/v1/tenants", params={"offset": 50})
            assert empty.status_code == 200
            assert empty.json() == []

            for params in ({"limit": 0}, {"limit": 201}, {"offset": -1}):
                rejected = await client.get("/api/v1/tenants", params=params)
                assert rejected.status_code == 422

    asyncio.run(scenario())


def test_tenant_member_list_is_paginated_and_bounded() -> None:
    async def scenario():
        async with tenant_test_app() as (client, _active, user_a, user_b, _factory):
            tenant = (await client.post("/api/v1/tenants", json={"name": "Members"})).json()
            added = await client.post(
                f"/api/v1/tenants/{tenant['id']}/members",
                json={"user_id": str(user_b.id), "role": "member"},
            )
            assert added.status_code == 201

            full = await client.get(f"/api/v1/tenants/{tenant['id']}/members")
            assert full.status_code == 200
            expected = sorted(row["user_id"] for row in full.json())
            assert expected == sorted([str(user_a.id), str(user_b.id)])

            first_page = await client.get(
                f"/api/v1/tenants/{tenant['id']}/members",
                params={"limit": 1, "offset": 0},
            )
            second_page = await client.get(
                f"/api/v1/tenants/{tenant['id']}/members",
                params={"limit": 1, "offset": 1},
            )
            assert len(first_page.json()) == 1
            assert len(second_page.json()) == 1
            combined = [row["user_id"] for row in first_page.json() + second_page.json()]
            assert sorted(combined) == expected
            assert len(set(combined)) == len(combined)

            beyond = await client.get(
                f"/api/v1/tenants/{tenant['id']}/members",
                params={"offset": 10},
            )
            assert beyond.status_code == 200
            assert beyond.json() == []

            for params in ({"limit": 0}, {"limit": 201}, {"offset": -1}):
                rejected = await client.get(
                    f"/api/v1/tenants/{tenant['id']}/members",
                    params=params,
                )
                assert rejected.status_code == 422

    asyncio.run(scenario())


def test_tenant_audit_log_is_scoped_paginated_and_role_limited() -> None:
    async def scenario():
        async with tenant_test_app() as (client, active_user, user_a, user_b, _factory):
            tenant = (await client.post("/api/v1/tenants", json={"name": "Audited"})).json()
            tenant_id = tenant["id"]
            other = await client.post(
                "/api/v1/tenants",
                json={"name": "Another tenant"},
            )
            assert other.status_code == 201
            other_id = other.json()["id"]
            project = await client.post(
                "/api/v1/projects",
                json={"tenant_id": tenant_id, "name": "Audited project"},
            )
            assert project.status_code == 201

            audit = await client.get(f"/api/v1/tenants/{tenant_id}/audit")
            assert audit.status_code == 200
            actions = [row["action"] for row in audit.json()]
            assert "tenant.created" in actions
            assert "project.created" in actions
            assert all(row["resource_id"] for row in audit.json())
            for row in audit.json():
                assert row["actor_user_id"] == str(user_a.id)
                assert "details" in row
                assert row["created_at"]
            project_rows = [row for row in audit.json() if row["action"] == "project.created"]
            assert project_rows[0]["project_id"] == project.json()["id"]

            first_page = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit", params={"limit": 1, "offset": 0}
            )
            second_page = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit", params={"limit": 1, "offset": 1}
            )
            assert len(first_page.json()) == 1
            assert len(second_page.json()) == 1
            assert first_page.json()[0]["id"] != second_page.json()[0]["id"]

            beyond = await client.get(f"/api/v1/tenants/{tenant_id}/audit", params={"offset": 100})
            assert beyond.json() == []
            for params in ({"limit": 0}, {"limit": 201}, {"offset": -1}):
                rejected = await client.get(f"/api/v1/tenants/{tenant_id}/audit", params=params)
                assert rejected.status_code == 422

            project_rows = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit", params={"resource_type": "project"}
            )
            assert project_rows.json()
            assert {row["resource_type"] for row in project_rows.json()} == {"project"}
            tenant_rows = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit", params={"resource_type": "tenant"}
            )
            assert {row["resource_type"] for row in tenant_rows.json()} == {"tenant"}
            assert (
                await client.get(
                    f"/api/v1/tenants/{tenant_id}/audit", params={"resource_type": "worker"}
                )
            ).status_code == 422

            created_only = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit", params={"action": "tenant.created"}
            )
            assert [row["action"] for row in created_only.json()] == ["tenant.created"]
            assert created_only.json()[0]["resource_type"] == "tenant"
            unknown_action = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit", params={"action": "tenant.nope"}
            )
            assert unknown_action.json() == []
            rejected = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit", params={"action": "not-an-action"}
            )
            assert rejected.status_code == 422

            added = await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "member"},
                headers={"X-Request-ID": "trace-tenant-0001"},
            )
            assert added.status_code == 201
            traced = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit",
                params={"request_id": "trace-tenant-0001"},
            )
            assert [row["action"] for row in traced.json()] == ["tenant.member_added"]
            assert (
                await client.get(
                    f"/api/v1/tenants/{tenant_id}/audit", params={"request_id": "trace-tenant-9999"}
                )
            ).json() == []
            assert (
                await client.get(
                    f"/api/v1/tenants/{tenant_id}/audit", params={"request_id": "bad id"}
                )
            ).status_code == 422
            naive_window = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit", params={"since": "2026-01-01T00:00:00"}
            )
            assert naive_window.status_code == 422
            assert naive_window.json()["detail"] == "since_must_include_timezone"
            future_window = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit",
                params={"since": "2999-01-01T00:00:00+00:00"},
            )
            assert future_window.json() == []
            added_only = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit", params={"action": "tenant.member_added"}
            )
            assert [row["action"] for row in added_only.json()] == ["tenant.member_added"]
            active_user["id"] = user_b.id
            forbidden = await client.get(f"/api/v1/tenants/{tenant_id}/audit")
            assert forbidden.status_code == 403
            assert forbidden.json()["detail"] == "tenant_role_insufficient"

            active_user["id"] = user_a.id
            removed = await client.delete(f"/api/v1/tenants/{tenant_id}/members/{user_b.id}")
            assert removed.status_code == 204
            active_user["id"] = user_b.id
            outsider = await client.get(f"/api/v1/tenants/{tenant_id}/audit")
            assert outsider.status_code == 404
            assert outsider.json()["detail"] == "tenant_not_found"

            cross_tenant = await client.get(f"/api/v1/tenants/{other_id}/audit")
            assert cross_tenant.status_code == 404
            assert cross_tenant.json()["detail"] == "tenant_not_found"

    asyncio.run(scenario())


def test_tenant_member_role_changes_are_owner_only_and_audited() -> None:
    async def scenario():
        async with tenant_test_app() as (client, active_user, user_a, user_b, factory):
            tenant = (await client.post("/api/v1/tenants", json={"name": "Roles"})).json()
            tenant_id = tenant["id"]
            assert (
                await client.post(
                    f"/api/v1/tenants/{tenant_id}/members",
                    json={"user_id": str(user_b.id), "role": "member"},
                )
            ).status_code == 201

            promoted = await client.patch(
                f"/api/v1/tenants/{tenant_id}/members/{user_b.id}",
                json={"role": "admin"},
            )
            assert promoted.status_code == 200
            assert promoted.json()["role"] == "admin"
            assert promoted.json()["user_id"] == str(user_b.id)

            unchanged = await client.patch(
                f"/api/v1/tenants/{tenant_id}/members/{user_b.id}",
                json={"role": "admin"},
            )
            assert unchanged.status_code == 200

            active_user["id"] = user_b.id
            admin_attempt = await client.patch(
                f"/api/v1/tenants/{tenant_id}/members/{user_a.id}",
                json={"role": "member"},
            )
            assert admin_attempt.status_code == 403
            assert admin_attempt.json()["detail"] == "tenant_role_insufficient"

            active_user["id"] = user_a.id
            owner_change = await client.patch(
                f"/api/v1/tenants/{tenant_id}/members/{user_a.id}",
                json={"role": "member"},
            )
            assert owner_change.status_code == 409
            assert owner_change.json()["detail"] == "transfer_tenant_owner_before_role_change"

            unknown = await client.patch(
                f"/api/v1/tenants/{tenant_id}/members/{uuid4()}",
                json={"role": "member"},
            )
            assert unknown.status_code == 404
            assert unknown.json()["detail"] == "tenant_member_not_found"

            invalid = await client.patch(
                f"/api/v1/tenants/{tenant_id}/members/{user_b.id}",
                json={"role": "owner"},
            )
            assert invalid.status_code == 422

            async with factory() as session:
                audits = (
                    await session.scalars(
                        select(AuditLog).where(AuditLog.action == "tenant.member_role_changed")
                    )
                ).all()
                assert len(audits) == 1
                details = dict(audits[0].details)
                request_id = details.pop("request_id")
                assert request_id
                assert details == {
                    "user_id": str(user_b.id),
                    "previous_role": "member",
                    "role": "admin",
                }

    asyncio.run(scenario())


def test_suspended_tenant_hides_members_but_super_admin_can_restore_it() -> None:
    async def scenario():
        async with tenant_test_app() as (client, active_user, user_a, _user_b, factory):
            tenant = (await client.post("/api/v1/tenants", json={"name": "Suspending"})).json()
            tenant_id = tenant["id"]
            assert tenant["status"] == "active"
            project = (
                await client.post(
                    "/api/v1/projects",
                    json={"tenant_id": tenant_id, "name": "Suspending project"},
                )
            ).json()

            super_admin = User(
                oidc_subject="tenant-issuer|ops",
                email="ops@example.test",
                global_role="super_admin",
            )
            async with factory() as session:
                session.add(super_admin)
                await session.commit()
                await session.refresh(super_admin)

            status_path = f"/api/v1/tenants/{tenant_id}/status"
            owner_attempt = await client.patch(status_path, json={"status": "suspended"})
            assert owner_attempt.status_code == 403
            assert owner_attempt.json()["detail"] == "tenant_role_insufficient"

            active_user["id"] = super_admin.id
            suspended = await client.patch(status_path, json={"status": "suspended"})
            assert suspended.status_code == 200
            assert suspended.json()["status"] == "suspended"
            repeat = await client.patch(status_path, json={"status": "suspended"})
            assert repeat.status_code == 409
            assert repeat.json()["detail"] == "tenant_already_suspended"
            invalid = await client.patch(status_path, json={"status": "frozen"})
            assert invalid.status_code == 422
            assert (await client.get(f"/api/v1/tenants/{tenant_id}")).json()["status"] == (
                "suspended"
            )

            suspended_only = await client.get("/api/v1/tenants", params={"status": "suspended"})
            assert [row["id"] for row in suspended_only.json()] == [tenant_id]
            active_only = await client.get("/api/v1/tenants", params={"status": "active"})
            assert tenant_id not in [row["id"] for row in active_only.json()]
            bad_filter = await client.get("/api/v1/tenants", params={"status": "frozen"})
            assert bad_filter.status_code == 422

            super_admin_create = await client.post(
                "/api/v1/projects",
                json={"tenant_id": tenant_id, "name": "Ops project"},
            )
            assert super_admin_create.status_code == 409
            assert super_admin_create.json()["detail"] == "tenant_suspended"

            # Members of a suspended tenant lose visibility entirely.
            active_user["id"] = user_a.id
            hidden = await client.get(f"/api/v1/tenants/{tenant_id}")
            assert hidden.status_code == 404
            assert hidden.json()["detail"] == "tenant_not_found"
            assert (await client.get("/api/v1/tenants")).json() == []
            suspended_list = await client.get("/api/v1/tenants", params={"status": "suspended"})
            assert suspended_list.json() == []
            assert (await client.get("/api/v1/projects")).json() == []
            hidden_project = await client.get(f"/api/v1/projects/{project['id']}")
            assert hidden_project.status_code == 404
            blocked_create = await client.post(
                "/api/v1/projects",
                json={"tenant_id": tenant_id, "name": "Not allowed"},
            )
            assert blocked_create.status_code == 404
            blocked_members = await client.get(f"/api/v1/tenants/{tenant_id}/members")
            assert blocked_members.status_code == 404

            # Restoring re-exposes exactly what was there before.
            active_user["id"] = super_admin.id
            restored = await client.patch(status_path, json={"status": "active"})
            assert restored.status_code == 200
            assert restored.json()["status"] == "active"
            active_user["id"] = user_a.id
            assert (await client.get(f"/api/v1/tenants/{tenant_id}")).status_code == 200
            reopened = await client.post(
                "/api/v1/projects",
                json={"tenant_id": tenant_id, "name": "After restore"},
            )
            assert reopened.status_code == 201
            listed = [row["id"] for row in (await client.get("/api/v1/projects")).json()]
            assert sorted(listed) == sorted([project["id"], reopened.json()["id"]])

            async with factory() as session:
                audits = (
                    await session.scalars(
                        select(AuditLog).where(AuditLog.action == "tenant.status_changed")
                    )
                ).all()
                assert len(audits) == 2
                transitions = []
                for audit in audits:
                    details = dict(audit.details)
                    assert details.pop("request_id")
                    transitions.append(details)
                assert {"previous_status": "active", "status": "suspended"} in transitions
                assert {"previous_status": "suspended", "status": "active"} in transitions

    asyncio.run(scenario())


def test_member_readouts_distinguish_membership_and_account_state() -> None:
    async def scenario():
        async with tenant_test_app() as (client, active_user, user_a, user_b, factory):
            tenant = (await client.post("/api/v1/tenants", json={"name": "Account state"})).json()
            tenant_id = tenant["id"]
            project = (
                await client.post(
                    "/api/v1/projects",
                    json={"tenant_id": tenant_id, "name": "Account state project"},
                )
            ).json()
            await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "member"},
            )
            await client.post(
                f"/api/v1/projects/{project['id']}/members",
                json={"user_id": str(user_b.id), "role": "developer"},
            )

            members = (await client.get(f"/api/v1/tenants/{tenant_id}/members")).json()
            by_email = {row["email"]: row for row in members}
            assert by_email["tenant-b@example.test"]["account_active"] is True
            assert by_email["tenant-b@example.test"]["is_active"] is True

            async with factory() as session:
                retired = await session.get(User, user_b.id)
                retired.is_active = False
                await session.commit()

            members = (await client.get(f"/api/v1/tenants/{tenant_id}/members")).json()
            by_email = {row["email"]: row for row in members}
            assert by_email["tenant-b@example.test"]["account_active"] is False
            assert by_email["tenant-b@example.test"]["is_active"] is True

            project_members = (await client.get(f"/api/v1/projects/{project['id']}/members")).json()
            project_by_email = {row["email"]: row for row in project_members}
            assert project_by_email["tenant-b@example.test"]["account_active"] is False
            assert project_by_email["tenant-a@example.test"]["account_active"] is True

            # A deactivated account cannot be added back, even though its old membership is intact.
            active_user["id"] = user_a.id
            readd = await client.post(
                f"/api/v1/projects/{project['id']}/members",
                json={"user_id": str(user_b.id), "role": "developer"},
            )
            assert readd.status_code == 404
            assert readd.json()["detail"] == "user_not_found"

    asyncio.run(scenario())


def test_ownership_cannot_be_transferred_to_a_deactivated_account() -> None:
    async def scenario():
        async with tenant_test_app() as (client, active_user, user_a, user_b, factory):
            tenant = (await client.post("/api/v1/tenants", json={"name": "Owner target"})).json()
            tenant_id = tenant["id"]
            await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "admin"},
            )

            async with factory() as session:
                retired = await session.get(User, user_b.id)
                retired.is_active = False
                await session.commit()

            blocked = await client.post(
                f"/api/v1/tenants/{tenant_id}/transfer-owner",
                json={"user_id": str(user_b.id)},
            )
            assert blocked.status_code == 409
            assert blocked.json()["detail"] == "user_not_active"
            owner_after = (await client.get(f"/api/v1/tenants/{tenant_id}")).json()
            assert owner_after["role"] == "owner"

            async with factory() as session:
                restored = await session.get(User, user_b.id)
                restored.is_active = True
                await session.commit()

            transferred = await client.post(
                f"/api/v1/tenants/{tenant_id}/transfer-owner",
                json={"user_id": str(user_b.id)},
            )
            assert transferred.status_code == 200
            assert transferred.json()["role"] == "owner"
            active_user["id"] = user_b.id
            assert (await client.get(f"/api/v1/tenants/{tenant_id}")).status_code == 200

    asyncio.run(scenario())


def test_tenant_admins_can_enumerate_every_project_in_their_tenant() -> None:
    async def scenario():
        async with tenant_test_app() as (client, active_user, user_a, user_b, _factory):
            tenant = (await client.post("/api/v1/tenants", json={"name": "Portfolio"})).json()
            tenant_id = tenant["id"]
            created_own = await client.post(
                "/api/v1/projects",
                json={"tenant_id": tenant_id, "name": "Owner project"},
            )
            assert created_own.status_code == 201

            await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "admin"},
            )
            active_user["id"] = user_b.id
            other_project = (
                await client.post(
                    "/api/v1/projects",
                    json={"tenant_id": tenant_id, "name": "Admin project"},
                )
            ).json()
            archived = await client.patch(
                f"/api/v1/projects/{other_project['id']}/status", json={"status": "archived"}
            )
            assert archived.status_code == 200

            active_user["id"] = user_a.id
            listed = await client.get(f"/api/v1/tenants/{tenant_id}/projects")
            assert listed.status_code == 200
            by_name = {row["name"]: row for row in listed.json()}
            assert set(by_name) == {"Owner project", "Admin project"}
            assert by_name["Owner project"]["role"] == "owner"
            assert by_name["Admin project"]["role"] is None

            archived_only = await client.get(
                f"/api/v1/tenants/{tenant_id}/projects", params={"status": "archived"}
            )
            assert [row["name"] for row in archived_only.json()] == ["Admin project"]
            assert archived_only.json()[0]["role"] is None

            demoted = await client.patch(
                f"/api/v1/tenants/{tenant_id}/members/{user_b.id}", json={"role": "member"}
            )
            assert demoted.status_code == 200
            active_user["id"] = user_b.id
            forbidden = await client.get(f"/api/v1/tenants/{tenant_id}/projects")
            assert forbidden.status_code == 403
            assert forbidden.json()["detail"] == "tenant_role_insufficient"

    asyncio.run(scenario())


def test_tenant_audit_log_can_be_filtered_by_actor() -> None:
    async def scenario():
        async with tenant_test_app() as (client, active_user, user_a, user_b, _factory):
            tenant = (await client.post("/api/v1/tenants", json={"name": "Actor trail"})).json()
            tenant_id = tenant["id"]
            await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "admin"},
            )

            active_user["id"] = user_b.id
            created = await client.post(
                "/api/v1/projects",
                json={"tenant_id": tenant_id, "name": "Admin project"},
            )
            assert created.status_code == 201

            active_user["id"] = user_a.id
            whole_trail = await client.get(f"/api/v1/tenants/{tenant_id}/audit")
            assert {row["actor_user_id"] for row in whole_trail.json()} == {
                str(user_a.id),
                str(user_b.id),
            }

            by_admin = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit",
                params={"actor_user_id": str(user_b.id)},
            )
            assert [row["action"] for row in by_admin.json()] == ["project.created"]
            assert by_admin.json()[0]["actor_user_id"] == str(user_b.id)

            by_owner = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit",
                params={"actor_user_id": str(user_a.id)},
            )
            assert [row["action"] for row in by_owner.json()] == [
                "tenant.member_added",
                "tenant.created",
            ]

            combined = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit",
                params={"actor_user_id": str(user_b.id), "action": "tenant.created"},
            )
            assert combined.json() == []

            for invalid in ("not-a-uuid", ""):
                rejected = await client.get(
                    f"/api/v1/tenants/{tenant_id}/audit", params={"actor_user_id": invalid}
                )
                assert rejected.status_code == 422

    asyncio.run(scenario())


def test_tenant_audit_log_can_be_filtered_by_action_prefix() -> None:
    async def scenario():
        async with tenant_test_app() as (client, active_user, user_a, user_b, _factory):
            tenant = (await client.post("/api/v1/tenants", json={"name": "Prefixed"})).json()
            tenant_id = tenant["id"]
            created = await client.post(
                "/api/v1/projects", json={"tenant_id": tenant_id, "name": "Prefixed project"}
            )
            assert created.status_code == 201
            assert (
                await client.post(
                    f"/api/v1/tenants/{tenant_id}/members",
                    json={"user_id": str(user_b.id), "role": "member"},
                )
            ).status_code == 201

            tenant_events = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit", params={"action_prefix": "tenant."}
            )
            assert [row["action"] for row in tenant_events.json()] == [
                "tenant.member_added",
                "tenant.created",
            ]
            assert {row["resource_type"] for row in tenant_events.json()} == {"tenant"}

            project_events = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit", params={"action_prefix": "project."}
            )
            assert [row["action"] for row in project_events.json()] == ["project.created"]

            unknown_domain = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit", params={"action_prefix": "worker."}
            )
            assert unknown_domain.json() == []

            combined = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit",
                params={"action_prefix": "tenant.", "action": "project.created"},
            )
            assert combined.json() == []

            for invalid in ("tenant", "Tenant.", "tenant.*", ".", "tenant.."):
                rejected = await client.get(
                    f"/api/v1/tenants/{tenant_id}/audit", params={"action_prefix": invalid}
                )
                assert rejected.status_code == 422, invalid

    asyncio.run(scenario())


def test_tenant_members_can_be_filtered_by_role_and_account_state() -> None:
    async def scenario():
        async with tenant_test_app() as (client, active_user, user_a, user_b, factory):
            tenant = (await client.post("/api/v1/tenants", json={"name": "Members"})).json()
            tenant_id = tenant["id"]
            assert (
                await client.post(
                    f"/api/v1/tenants/{tenant_id}/members",
                    json={"user_id": str(user_b.id), "role": "admin"},
                )
            ).status_code == 201

            everyone = await client.get(f"/api/v1/tenants/{tenant_id}/members")
            assert {row["role"] for row in everyone.json()} == {"owner", "admin"}

            owners = await client.get(
                f"/api/v1/tenants/{tenant_id}/members", params={"role": "owner"}
            )
            assert [row["user_id"] for row in owners.json()] == [str(user_a.id)]

            admins = await client.get(
                f"/api/v1/tenants/{tenant_id}/members", params={"role": "admin"}
            )
            assert [row["user_id"] for row in admins.json()] == [str(user_b.id)]

            assert (
                await client.get(
                    f"/api/v1/tenants/{tenant_id}/members", params={"role": "super_admin"}
                )
            ).status_code == 422

            async with factory() as session:
                stored = await session.get(User, user_b.id)
                stored.is_active = False
                await session.commit()

            deactivated = await client.get(
                f"/api/v1/tenants/{tenant_id}/members", params={"account_active": "false"}
            )
            assert [row["user_id"] for row in deactivated.json()] == [str(user_b.id)]
            assert deactivated.json()[0]["account_active"] is False
            assert deactivated.json()[0]["is_active"] is True

            still_active = await client.get(
                f"/api/v1/tenants/{tenant_id}/members", params={"account_active": "true"}
            )
            assert [row["user_id"] for row in still_active.json()] == [str(user_a.id)]

            combined = await client.get(
                f"/api/v1/tenants/{tenant_id}/members",
                params={"account_active": "false", "role": "owner"},
            )
            assert combined.json() == []

            assert (
                await client.get(
                    f"/api/v1/tenants/{tenant_id}/members", params={"account_active": "maybe"}
                )
            ).status_code == 422

    asyncio.run(scenario())


def test_tenant_audit_log_can_be_filtered_by_resource_id() -> None:
    async def scenario():
        async with tenant_test_app() as (client, active_user, user_a, user_b, _factory):
            tenant = (await client.post("/api/v1/tenants", json={"name": "Rows"})).json()
            tenant_id = tenant["id"]
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": tenant_id, "name": "Row project"}
            )
            assert project.status_code == 201
            project_id = project.json()["id"]

            about_tenant = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit", params={"resource_id": tenant_id}
            )
            assert [row["action"] for row in about_tenant.json()] == ["tenant.created"]
            assert {row["resource_id"] for row in about_tenant.json()} == {tenant_id}

            about_project = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit", params={"resource_id": project_id}
            )
            assert [row["action"] for row in about_project.json()] == ["project.created"]

            combined = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit",
                params={"resource_id": project_id, "action": "tenant.created"},
            )
            assert combined.json() == []

            unknown = await client.get(
                f"/api/v1/tenants/{tenant_id}/audit",
                params={"resource_id": "00000000-0000-0000-0000-000000000000"},
            )
            assert unknown.json() == []

            for invalid in ("has space", "semi;colon", "x" * 300):
                rejected = await client.get(
                    f"/api/v1/tenants/{tenant_id}/audit", params={"resource_id": invalid}
                )
                assert rejected.status_code == 422, invalid

    asyncio.run(scenario())


def test_audit_window_boundaries_are_inclusive() -> None:
    """`since` and `until` both include a row created exactly at the boundary, as documented."""

    async def scenario():
        async with tenant_test_app() as (client, active_user, _user_a, _user_b, factory):
            tenant = (await client.post("/api/v1/tenants", json={"name": "Window"})).json()
            tenant_id = tenant["id"]
            boundary = datetime(2026, 5, 1, 12, 0, tzinfo=UTC)

            async with factory() as session:
                session.add(
                    AuditLog(
                        actor_user_id=active_user["id"],
                        tenant_id=UUID(tenant_id),
                        action="tenant.renamed",
                        resource_type="tenant",
                        resource_id=tenant_id,
                        details={"marker": "boundary"},
                        created_at=boundary,
                    )
                )
                await session.commit()

            async def markers(**params: str) -> list[str]:
                response = await client.get(
                    f"/api/v1/tenants/{tenant_id}/audit",
                    params={"action": "tenant.renamed", **params},
                )
                assert response.status_code == 200
                return [row["details"].get("marker") for row in response.json()]

            # both ends inclusive: the row sits exactly on `since` and exactly on `until`
            assert await markers(since=boundary.isoformat(), until=boundary.isoformat()) == [
                "boundary"
            ]
            assert await markers(
                since=(boundary - timedelta(seconds=1)).isoformat(),
                until=(boundary + timedelta(seconds=1)).isoformat(),
            ) == ["boundary"]
            # one second outside either end excludes it
            assert await markers(since=(boundary + timedelta(seconds=1)).isoformat()) == []
            assert await markers(until=(boundary - timedelta(seconds=1)).isoformat()) == []
            # without a window the row is still matched by the action filter alone
            assert await markers() == ["boundary"]

    asyncio.run(scenario())
