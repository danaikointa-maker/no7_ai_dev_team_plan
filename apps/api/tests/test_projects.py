import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from httpx import ASGITransport, AsyncClient
from no7_api import auth, main
from no7_api.audit import AUDIT_QUERY_PARAMETERS
from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import AuditLog, Base, Tenant, TenantMembership, User
from no7_api.settings import Settings
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@asynccontextmanager
async def project_test_app():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    user_a, user_b = (
        User(oidc_subject="issuer|a", email="a@example.test"),
        User(oidc_subject="issuer|b", email="b@example.test"),
    )
    async with factory() as session:
        session.add_all([user_a, user_b])
        await session.commit()
        await session.refresh(user_a)
        await session.refresh(user_b)
        tenant = Tenant(name="User A tenant", created_by=user_a.id)
        session.add(tenant)
        await session.flush()
        session.add(TenantMembership(tenant_id=tenant.id, user_id=user_a.id, role="owner"))
        await session.commit()
        await session.refresh(tenant)

    active_user = {"id": user_a.id}

    async def override_db():
        async with factory() as session:
            yield session

    async def override_user():
        async with factory() as session:
            return await session.get(User, active_user["id"])

    main.app.dependency_overrides[get_db_session] = override_db
    main.app.dependency_overrides[get_current_user] = override_user
    transport = ASGITransport(app=main.app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        try:
            yield client, active_user, user_a, user_b, factory, tenant.id
        finally:
            main.app.dependency_overrides.clear()
            await engine.dispose()


def test_project_create_scope_and_audit() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            active_user,
            user_a,
            user_b,
            factory,
            tenant_id,
        ):
            created = await client.post(
                "/api/v1/projects",
                json={
                    "tenant_id": str(tenant_id),
                    "name": "  Test Project  ",
                    "repository_url": "https://github.com/acme/demo",
                },
            )
            assert created.status_code == 201
            project = created.json()
            assert project["name"] == "Test Project"
            assert project["tenant_id"] == str(tenant_id)
            assert project["role"] == "owner"

            listed = await client.get("/api/v1/projects")
            assert [row["id"] for row in listed.json()] == [project["id"]]
            assert (await client.get(f"/api/v1/projects/{project['id']}")).status_code == 200

            active_user["id"] = user_b.id
            assert (await client.get("/api/v1/projects")).json() == []
            hidden = await client.get(f"/api/v1/projects/{project['id']}")
            assert hidden.status_code == 404
            assert hidden.json()["detail"] == "project_not_found"

            async with factory() as session:
                audit = (await session.scalars(select(AuditLog))).one()
                assert audit.action == "project.created"
                assert audit.actor_user_id == user_a.id
                assert audit.tenant_id == tenant_id

    asyncio.run(scenario())


def test_project_roles_reactivation_and_last_owner_protection() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            active_user,
            user_a,
            user_b,
            _factory,
            tenant_id,
        ):
            tenant_added = await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "member"},
            )
            assert tenant_added.status_code == 201
            created = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "RBAC"}
            )
            project_id = created.json()["id"]
            added = await client.post(
                f"/api/v1/projects/{project_id}/members",
                json={"user_id": str(user_b.id), "role": "viewer"},
            )
            assert added.status_code == 201

            active_user["id"] = user_b.id
            assert (await client.get(f"/api/v1/projects/{project_id}")).json()["role"] == "viewer"
            forbidden = await client.patch(
                f"/api/v1/projects/{project_id}", json={"name": "Unauthorized change"}
            )
            assert forbidden.status_code == 403

            active_user["id"] = user_a.id
            owner_remove = await client.delete(f"/api/v1/projects/{project_id}/members/{user_a.id}")
            assert owner_remove.status_code == 409
            removed = await client.delete(f"/api/v1/projects/{project_id}/members/{user_b.id}")
            assert removed.status_code == 204
            readded = await client.post(
                f"/api/v1/projects/{project_id}/members",
                json={"user_id": str(user_b.id), "role": "reviewer"},
            )
            assert readded.status_code == 201
            assert readded.json()["role"] == "reviewer"

            tenant_removed = await client.delete(f"/api/v1/tenants/{tenant_id}/members/{user_b.id}")
            assert tenant_removed.status_code == 204
            active_user["id"] = user_b.id
            assert (await client.get(f"/api/v1/projects/{project_id}")).status_code == 404

    asyncio.run(scenario())


def test_project_repository_url_rejects_credentials_and_non_https() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            _active,
            _user_a,
            _user_b,
            _factory,
            tenant_id,
        ):
            for url in (
                "https://user:token@example.com/repo",
                "http://example.com/repo",
                "file:///tmp/repo",
            ):
                response = await client.post(
                    "/api/v1/projects",
                    json={
                        "tenant_id": str(tenant_id),
                        "name": "Invalid URL",
                        "repository_url": url,
                    },
                )
                assert response.status_code == 422

    asyncio.run(scenario())


def test_project_routes_fail_closed_without_oidc(monkeypatch) -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _a, _b, _factory, _tenant_id):
            main.app.dependency_overrides.pop(get_current_user)
            monkeypatch.setattr(auth, "get_settings", lambda: Settings())
            response = await client.get("/api/v1/projects")
            assert response.status_code == 503
            assert response.json()["detail"] == "identity_provider_not_configured"

    asyncio.run(scenario())


def test_project_list_is_paginated_and_bounded() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            _active,
            _user_a,
            _user_b,
            _factory,
            tenant_id,
        ):
            project_ids = []
            for name in ("One", "Two", "Three"):
                created = await client.post(
                    "/api/v1/projects",
                    json={"tenant_id": str(tenant_id), "name": name},
                )
                assert created.status_code == 201
                project_ids.append(created.json()["id"])

            full = await client.get("/api/v1/projects")
            assert full.status_code == 200
            assert sorted(row["id"] for row in full.json()) == sorted(project_ids)

            first_page = await client.get("/api/v1/projects", params={"limit": 2, "offset": 0})
            second_page = await client.get("/api/v1/projects", params={"limit": 2, "offset": 2})
            assert first_page.status_code == 200
            assert second_page.status_code == 200
            assert len(first_page.json()) == 2
            assert len(second_page.json()) == 1
            combined = [row["id"] for row in first_page.json() + second_page.json()]
            assert sorted(combined) == sorted(project_ids)
            assert len(set(combined)) == len(combined)

            for params in ({"limit": 0}, {"limit": 201}, {"offset": -1}):
                rejected = await client.get("/api/v1/projects", params=params)
                assert rejected.status_code == 422

    asyncio.run(scenario())


def test_project_member_list_is_paginated_and_bounded() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            _active,
            user_a,
            user_b,
            _factory,
            tenant_id,
        ):
            project = (
                await client.post(
                    "/api/v1/projects",
                    json={"tenant_id": str(tenant_id), "name": "Members"},
                )
            ).json()
            tenant_member = await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "member"},
            )
            assert tenant_member.status_code == 201
            added = await client.post(
                f"/api/v1/projects/{project['id']}/members",
                json={"user_id": str(user_b.id), "role": "viewer"},
            )
            assert added.status_code == 201

            full = await client.get(f"/api/v1/projects/{project['id']}/members")
            assert full.status_code == 200
            expected = sorted(row["user_id"] for row in full.json())
            assert expected == sorted([str(user_a.id), str(user_b.id)])

            first_page = await client.get(
                f"/api/v1/projects/{project['id']}/members",
                params={"limit": 1, "offset": 0},
            )
            second_page = await client.get(
                f"/api/v1/projects/{project['id']}/members",
                params={"limit": 1, "offset": 1},
            )
            assert len(first_page.json()) == 1
            assert len(second_page.json()) == 1
            combined = [row["user_id"] for row in first_page.json() + second_page.json()]
            assert sorted(combined) == expected
            assert len(set(combined)) == len(combined)

            beyond = await client.get(
                f"/api/v1/projects/{project['id']}/members",
                params={"offset": 10},
            )
            assert beyond.status_code == 200
            assert beyond.json() == []

            for params in ({"limit": 0}, {"limit": 201}, {"offset": -1}):
                rejected = await client.get(
                    f"/api/v1/projects/{project['id']}/members",
                    params=params,
                )
                assert rejected.status_code == 422

    asyncio.run(scenario())


def test_project_audit_log_is_scoped_paginated_and_owner_only() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            active_user,
            user_a,
            user_b,
            factory,
            tenant_id,
        ):
            traced_create = await client.post(
                "/api/v1/projects",
                json={"tenant_id": str(tenant_id), "name": "Audited"},
                headers={"X-Request-ID": "trace-audit-0001"},
            )
            project = traced_create.json()
            project_id = project["id"]
            other_project = await client.post(
                "/api/v1/projects",
                json={"tenant_id": str(tenant_id), "name": "Other project"},
            )
            assert other_project.status_code == 201
            other_id = other_project.json()["id"]
            updated = await client.patch(f"/api/v1/projects/{project_id}", json={"name": "Renamed"})
            assert updated.status_code == 200

            audit = await client.get(f"/api/v1/projects/{project_id}/audit")
            assert audit.status_code == 200
            actions = [row["action"] for row in audit.json()]
            assert actions.count("project.created") == 1
            assert "project.updated" in actions
            for row in audit.json():
                assert row["project_id"] == project_id
                assert row["actor_user_id"] == str(user_a.id)

            first_page = await client.get(
                f"/api/v1/projects/{project_id}/audit", params={"limit": 1, "offset": 0}
            )
            second_page = await client.get(
                f"/api/v1/projects/{project_id}/audit", params={"limit": 1, "offset": 1}
            )
            assert len(first_page.json()) == 1
            assert len(second_page.json()) == 1
            assert first_page.json()[0]["id"] != second_page.json()[0]["id"]

            beyond = await client.get(
                f"/api/v1/projects/{project_id}/audit", params={"offset": 100}
            )
            assert beyond.json() == []
            for params in ({"limit": 0}, {"limit": 201}, {"offset": -1}):
                rejected = await client.get(f"/api/v1/projects/{project_id}/audit", params=params)
                assert rejected.status_code == 422

            tenant_member = await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "member"},
            )
            assert tenant_member.status_code == 201
            project_member = await client.post(
                f"/api/v1/projects/{project_id}/members",
                json={"user_id": str(user_b.id), "role": "viewer"},
            )
            assert project_member.status_code == 201

            created_only = await client.get(
                f"/api/v1/projects/{project_id}/audit", params={"action": "project.created"}
            )
            assert [row["action"] for row in created_only.json()] == ["project.created"]
            members_only = await client.get(
                f"/api/v1/projects/{project_id}/audit",
                params={"action": "project.member_added", "limit": 1},
            )
            assert len(members_only.json()) == 1
            assert members_only.json()[0]["action"] == "project.member_added"
            unknown_action = await client.get(
                f"/api/v1/projects/{project_id}/audit", params={"action": "project.nope"}
            )
            assert unknown_action.json() == []
            project_scope_only = await client.get(
                f"/api/v1/projects/{project_id}/audit", params={"resource_type": "project"}
            )
            assert project_scope_only.json()
            assert {row["resource_type"] for row in project_scope_only.json()} == {"project"}
            assert (
                await client.get(
                    f"/api/v1/projects/{project_id}/audit", params={"resource_type": "tenant"}
                )
            ).json() == []

            traced = await client.get(
                f"/api/v1/projects/{project_id}/audit",
                params={"request_id": "trace-audit-0001"},
            )
            assert [row["action"] for row in traced.json()] == ["project.created"]
            assert traced.json()[0]["details"]["request_id"] == "trace-audit-0001"
            combined = await client.get(
                f"/api/v1/projects/{project_id}/audit",
                params={"request_id": "trace-audit-0001", "action": "project.updated"},
            )
            assert combined.json() == []
            other_request = await client.get(
                f"/api/v1/projects/{project_id}/audit",
                params={"request_id": "trace-audit-9999"},
            )
            assert other_request.json() == []
            malformed_request = await client.get(
                f"/api/v1/projects/{project_id}/audit", params={"request_id": "short"}
            )
            assert malformed_request.status_code == 422

            async with factory() as session:
                # An audit row from 2020 must fall outside any recent window.
                session.add(
                    AuditLog(
                        actor_user_id=user_a.id,
                        tenant_id=tenant_id,
                        project_id=UUID(project_id),
                        action="project.created",
                        resource_type="project",
                        resource_id=str(project_id),
                        details={"name": "Ancient"},
                        created_at=datetime(2020, 1, 1, tzinfo=UTC),
                    )
                )
                await session.commit()

            recent = await client.get(
                f"/api/v1/projects/{project_id}/audit",
                params={"since": (datetime.now(UTC) - timedelta(days=1)).isoformat()},
            )
            assert all(row["details"].get("name") != "Ancient" for row in recent.json())
            assert recent.json()
            future = await client.get(
                f"/api/v1/projects/{project_id}/audit",
                params={"since": (datetime.now(UTC) + timedelta(days=1)).isoformat()},
            )
            assert future.json() == []
            old_window = await client.get(
                f"/api/v1/projects/{project_id}/audit",
                params={
                    "until": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
                },
            )
            assert [row["details"].get("name") for row in old_window.json()] == ["Ancient"]
            inverted = await client.get(
                f"/api/v1/projects/{project_id}/audit",
                params={
                    "since": datetime.now(UTC).isoformat(),
                    "until": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
                },
            )
            assert inverted.status_code == 422
            assert inverted.json()["detail"] == "invalid_audit_window"
            naive_until = await client.get(
                f"/api/v1/projects/{project_id}/audit",
                params={"until": "2026-01-01T00:00:00"},
            )
            assert naive_until.status_code == 422
            assert naive_until.json()["detail"] == "until_must_include_timezone"

            naive = await client.get(
                f"/api/v1/projects/{project_id}/audit",
                params={"since": "2026-01-01T00:00:00"},
            )
            assert naive.status_code == 422
            assert naive.json()["detail"] == "since_must_include_timezone"
            malformed = await client.get(
                f"/api/v1/projects/{project_id}/audit", params={"since": "yesterday"}
            )
            assert malformed.status_code == 422

            invalid_actions = (
                {"action": "project"},
                {"action": "project.created "},
                {"action": ""},
            )
            for bad_action in invalid_actions:
                rejected = await client.get(
                    f"/api/v1/projects/{project_id}/audit", params=bad_action
                )
                assert rejected.status_code == 422
            active_user["id"] = user_b.id
            forbidden = await client.get(f"/api/v1/projects/{project_id}/audit")
            assert forbidden.status_code == 403
            assert forbidden.json()["detail"] == "project_role_insufficient"

            cross_project = await client.get(f"/api/v1/projects/{other_id}/audit")
            assert cross_project.status_code == 404
            assert cross_project.json()["detail"] == "project_not_found"

    asyncio.run(scenario())


def test_project_member_role_changes_are_owner_only_and_audited() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            active_user,
            user_a,
            user_b,
            factory,
            tenant_id,
        ):
            project = (
                await client.post(
                    "/api/v1/projects",
                    json={"tenant_id": str(tenant_id), "name": "Roles"},
                )
            ).json()
            project_id = project["id"]
            assert (
                await client.post(
                    f"/api/v1/tenants/{tenant_id}/members",
                    json={"user_id": str(user_b.id), "role": "member"},
                )
            ).status_code == 201
            assert (
                await client.post(
                    f"/api/v1/projects/{project_id}/members",
                    json={"user_id": str(user_b.id), "role": "viewer"},
                )
            ).status_code == 201

            promoted = await client.patch(
                f"/api/v1/projects/{project_id}/members/{user_b.id}",
                json={"role": "reviewer"},
            )
            assert promoted.status_code == 200
            assert promoted.json()["role"] == "reviewer"
            assert promoted.json()["email"] == user_b.email

            last_owner = await client.patch(
                f"/api/v1/projects/{project_id}/members/{user_a.id}",
                json={"role": "developer"},
            )
            assert last_owner.status_code == 409
            assert last_owner.json()["detail"] == "project_requires_an_active_owner"

            co_owner = await client.patch(
                f"/api/v1/projects/{project_id}/members/{user_b.id}",
                json={"role": "owner"},
            )
            assert co_owner.status_code == 200
            demoted = await client.patch(
                f"/api/v1/projects/{project_id}/members/{user_a.id}",
                json={"role": "viewer"},
            )
            assert demoted.status_code == 200
            assert demoted.json()["role"] == "viewer"

            active_user["id"] = user_a.id
            viewer_attempt = await client.patch(
                f"/api/v1/projects/{project_id}/members/{user_b.id}",
                json={"role": "developer"},
            )
            assert viewer_attempt.status_code == 403
            assert viewer_attempt.json()["detail"] == "project_role_insufficient"

            active_user["id"] = user_b.id
            unknown = await client.patch(
                f"/api/v1/projects/{project_id}/members/{uuid4()}",
                json={"role": "viewer"},
            )
            assert unknown.status_code == 404
            assert unknown.json()["detail"] == "project_member_not_found"

            invalid = await client.patch(
                f"/api/v1/projects/{project_id}/members/{user_b.id}",
                json={"role": "member"},
            )
            assert invalid.status_code == 422

            async with factory() as session:
                audits = (
                    await session.scalars(
                        select(AuditLog).where(AuditLog.action == "project.member_role_changed")
                    )
                ).all()
                assert len(audits) == 3
                changes = {audit.details["role"] for audit in audits}
                assert changes == {"reviewer", "owner", "viewer"}

    asyncio.run(scenario())


def test_project_status_transitions_and_archived_write_guard() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            active_user,
            _user_a,
            user_b,
            factory,
            tenant_id,
        ):
            project = (
                await client.post(
                    "/api/v1/projects",
                    json={"tenant_id": str(tenant_id), "name": "Lifecycle"},
                )
            ).json()
            assert project["status"] == "registered"
            path = f"/api/v1/projects/{project['id']}/status"

            activated = await client.patch(path, json={"status": "active"})
            assert activated.status_code == 200
            assert activated.json()["status"] == "active"
            assert (await client.patch(path, json={"status": "active"})).json()["detail"] == (
                "project_already_active"
            )

            # The developer joins while the project is still active.
            await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "member"},
            )
            joined = await client.post(
                f"/api/v1/projects/{project['id']}/members",
                json={"user_id": str(user_b.id), "role": "developer"},
            )
            assert joined.status_code == 201

            archived = await client.patch(path, json={"status": "archived"})
            assert archived.status_code == 200
            assert archived.json()["status"] == "archived"

            blocked = await client.patch(
                f"/api/v1/projects/{project['id']}", json={"name": "Renamed"}
            )
            assert blocked.status_code == 409
            assert blocked.json()["detail"] == "project_archived"

            member_blocked = await client.post(
                f"/api/v1/projects/{project['id']}/members",
                json={"user_id": str(user_b.id), "role": "developer"},
            )
            assert member_blocked.status_code == 409
            assert member_blocked.json()["detail"] == "project_archived"

            # A non-owner cannot change project lifecycle.
            active_user["id"] = user_b.id
            forbidden = await client.patch(path, json={"status": "active"})
            assert forbidden.status_code == 403

            active_user["id"] = _user_a.id
            restored = await client.patch(path, json={"status": "active"})
            assert restored.status_code == 200
            assert restored.json()["status"] == "active"

            active_list = await client.get("/api/v1/projects", params={"status": "active"})
            assert [row["id"] for row in active_list.json()] == [project["id"]]
            archived_list = await client.get("/api/v1/projects", params={"status": "archived"})
            assert archived_list.json() == []
            registered_list = await client.get("/api/v1/projects", params={"status": "registered"})
            assert registered_list.json() == []
            bad_filter = await client.get("/api/v1/projects", params={"status": "paused"})
            assert bad_filter.status_code == 422

            invalid = await client.patch(path, json={"status": "registered"})
            assert invalid.status_code == 422
            not_found = await client.patch(
                f"/api/v1/projects/{uuid4()}/status", json={"status": "active"}
            )
            assert not_found.status_code == 404

            async with factory() as session:
                actions = (
                    await session.scalars(select(AuditLog.action).order_by(AuditLog.created_at))
                ).all()
                status_changes = [a for a in actions if a == "project.status_changed"]
                assert len(status_changes) == 3
                details = (
                    await session.scalars(
                        select(AuditLog.details).where(AuditLog.action == "project.status_changed")
                    )
                ).first()
                status_details = dict(details)
                assert status_details.pop("request_id")
                assert status_details == {"previous_status": "registered", "status": "active"}

    asyncio.run(scenario())


def test_audit_rows_carry_the_request_id() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            _active_user,
            _user_a,
            _user_b,
            factory,
            tenant_id,
        ):
            traced = await client.post(
                "/api/v1/projects",
                json={"tenant_id": str(tenant_id), "name": "Traced"},
                headers={"X-Request-ID": "trace-12345678"},
            )
            assert traced.status_code == 201
            assert traced.headers["X-Request-ID"] == "trace-12345678"

            untraced = await client.post(
                "/api/v1/projects",
                json={"tenant_id": str(tenant_id), "name": "Untraced"},
            )
            generated = untraced.headers["X-Request-ID"]

            async with factory() as session:
                rows = (await session.scalars(select(AuditLog).order_by(AuditLog.created_at))).all()
                by_name = {row.details.get("name"): row.details for row in rows}
                assert by_name["Traced"]["request_id"] == "trace-12345678"
                assert by_name["Untraced"]["request_id"] == generated
                assert len(generated) == 32

    asyncio.run(scenario())


def test_project_ownership_requires_an_active_account() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            active_user,
            user_a,
            user_b,
            factory,
            tenant_id,
        ):
            project = (
                await client.post(
                    "/api/v1/projects",
                    json={"tenant_id": str(tenant_id), "name": "Owner check"},
                )
            ).json()
            project_id = project["id"]
            await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "member"},
            )
            await client.post(
                f"/api/v1/projects/{project_id}/members",
                json={"user_id": str(user_b.id), "role": "developer"},
            )

            async with factory() as session:
                retired = await session.get(User, user_b.id)
                retired.is_active = False
                await session.commit()

            path = f"/api/v1/projects/{project_id}/members/{user_b.id}"
            blocked = await client.patch(path, json={"role": "owner"})
            assert blocked.status_code == 409
            assert blocked.json()["detail"] == "user_not_active"
            unchanged = await client.get(f"/api/v1/projects/{project_id}/members")
            roles = {row["email"]: row["role"] for row in unchanged.json()}
            assert roles["b@example.test"] == "developer"

            # Non-owner roles stay assignable so a retired account can still be wound down.
            assert (await client.patch(path, json={"role": "viewer"})).status_code == 200

            async with factory() as session:
                restored = await session.get(User, user_b.id)
                restored.is_active = True
                await session.commit()

            promoted = await client.patch(path, json={"role": "owner"})
            assert promoted.status_code == 200
            assert promoted.json()["role"] == "owner"
            assert promoted.json()["account_active"] is True
            active_user["id"] = user_a.id

    asyncio.run(scenario())


def test_deactivated_co_owner_does_not_satisfy_the_last_owner_guard() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            active_user,
            user_a,
            user_b,
            factory,
            tenant_id,
        ):
            project = (
                await client.post(
                    "/api/v1/projects",
                    json={"tenant_id": str(tenant_id), "name": "Co-owned"},
                )
            ).json()
            project_id = project["id"]
            await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "member"},
            )
            second_owner = await client.post(
                f"/api/v1/projects/{project_id}/members",
                json={"user_id": str(user_b.id), "role": "owner"},
            )
            assert second_owner.status_code == 201

            async with factory() as session:
                retired = await session.get(User, user_b.id)
                retired.is_active = False
                await session.commit()

            demote = await client.patch(
                f"/api/v1/projects/{project_id}/members/{user_a.id}", json={"role": "advisor"}
            )
            assert demote.status_code == 422
            demote_self = await client.patch(
                f"/api/v1/projects/{project_id}/members/{user_a.id}", json={"role": "developer"}
            )
            assert demote_self.status_code == 409
            assert demote_self.json()["detail"] == "project_requires_an_active_owner"
            remove_self = await client.delete(f"/api/v1/projects/{project_id}/members/{user_a.id}")
            assert remove_self.status_code == 409
            assert remove_self.json()["detail"] == "project_requires_an_active_owner"

            async with factory() as session:
                restored = await session.get(User, user_b.id)
                restored.is_active = True
                await session.commit()

            active_user["id"] = user_a.id
            demoted = await client.patch(
                f"/api/v1/projects/{project_id}/members/{user_a.id}", json={"role": "developer"}
            )
            assert demoted.status_code == 200
            assert demoted.json()["role"] == "developer"

    asyncio.run(scenario())


def test_audit_readout_sanitizes_preexisting_rows() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            _active_user,
            user_a,
            _user_b,
            factory,
            tenant_id,
        ):
            project = (
                await client.post(
                    "/api/v1/projects",
                    json={"tenant_id": str(tenant_id), "name": "Legacy rows"},
                )
            ).json()
            project_id = project["id"]

            async with factory() as session:
                # Simulates a row written before the write-side redaction guard existed.
                session.add(
                    AuditLog(
                        actor_user_id=user_a.id,
                        tenant_id=tenant_id,
                        project_id=UUID(project_id),
                        action="project.imported",
                        resource_type="project",
                        resource_id=project_id,
                        details={
                            "api_token": "should-never-be-returned",
                            "nested": {"password": "hidden", "note": "kept"},
                            "long": "x" * 500,
                        },
                    )
                )
                await session.commit()

            response = await client.get(f"/api/v1/projects/{project_id}/audit")
            assert response.status_code == 200
            row = next(item for item in response.json() if item["action"] == "project.imported")
            details = row["details"]
            assert "api_token" not in details
            assert "password" not in details["nested"]
            assert details["nested"]["note"] == "kept"
            assert details["long"].endswith("[truncated]")
            assert len(details["long"]) == 200 + len("[truncated]")

    asyncio.run(scenario())


def test_tenant_administrators_can_read_project_audit_without_membership() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            active_user,
            user_a,
            user_b,
            _factory,
            tenant_id,
        ):
            created = await client.post(
                "/api/v1/projects",
                json={"tenant_id": str(tenant_id), "name": "Tenant audited"},
            )
            project_id = created.json()["id"]

            await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "admin"},
            )
            active_user["id"] = user_b.id
            tenant_admin_view = await client.get(f"/api/v1/projects/{project_id}/audit")
            assert tenant_admin_view.status_code == 200
            assert "project.created" in [row["action"] for row in tenant_admin_view.json()]

            active_user["id"] = user_a.id
            demoted = await client.patch(
                f"/api/v1/tenants/{tenant_id}/members/{user_b.id}", json={"role": "member"}
            )
            assert demoted.status_code == 200
            active_user["id"] = user_b.id
            # A plain tenant member is answered like a stranger: the project is not disclosed.
            hidden = await client.get(f"/api/v1/projects/{project_id}/audit")
            assert hidden.status_code == 404
            assert hidden.json()["detail"] == "project_not_found"

            active_user["id"] = user_a.id
            assert (await client.get(f"/api/v1/projects/{project_id}/audit")).status_code == 200

    asyncio.run(scenario())


def test_tenant_administrators_can_open_a_project_they_do_not_belong_to() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            active_user,
            user_a,
            user_b,
            _factory,
            tenant_id,
        ):
            created = await client.post(
                "/api/v1/projects",
                json={"tenant_id": str(tenant_id), "name": "Visible to admins"},
            )
            project_id = created.json()["id"]
            await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "admin"},
            )

            active_user["id"] = user_b.id
            watched = await client.get(f"/api/v1/projects/{project_id}")
            assert watched.status_code == 200
            assert watched.json()["name"] == "Visible to admins"
            assert watched.json()["role"] is None

            # The listing and the detail read agree, which was not true before this change.
            listed = await client.get(f"/api/v1/tenants/{tenant_id}/projects")
            assert [row["id"] for row in listed.json()] == [project_id]

            active_user["id"] = user_a.id
            demoted = await client.patch(
                f"/api/v1/tenants/{tenant_id}/members/{user_b.id}", json={"role": "member"}
            )
            assert demoted.status_code == 200
            active_user["id"] = user_b.id
            hidden = await client.get(f"/api/v1/projects/{project_id}")
            assert hidden.status_code == 404
            assert hidden.json()["detail"] == "project_not_found"

            active_user["id"] = user_a.id
            mine = await client.get(f"/api/v1/projects/{project_id}")
            assert mine.status_code == 200
            assert mine.json()["role"] == "owner"

    asyncio.run(scenario())


def test_project_listing_can_be_narrowed_to_one_tenant() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            active_user,
            user_a,
            _user_b,
            factory,
            tenant_id,
        ):
            first = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "First tenant"}
            )
            assert first.status_code == 201
            second_tenant = (
                await client.post("/api/v1/tenants", json={"name": "Second tenant"})
            ).json()
            second = await client.post(
                "/api/v1/projects",
                json={"tenant_id": second_tenant["id"], "name": "Second tenant project"},
            )
            assert second.status_code == 201

            everything = await client.get("/api/v1/projects")
            assert {row["name"] for row in everything.json()} == {
                "First tenant",
                "Second tenant project",
            }

            only_first = await client.get("/api/v1/projects", params={"tenant_id": str(tenant_id)})
            assert [row["id"] for row in only_first.json()] == [first.json()["id"]]

            only_second = await client.get(
                "/api/v1/projects", params={"tenant_id": second_tenant["id"]}
            )
            assert [row["id"] for row in only_second.json()] == [second.json()["id"]]

            foreign = await client.get(
                "/api/v1/projects", params={"tenant_id": "00000000-0000-0000-0000-000000000000"}
            )
            assert foreign.json() == []

            assert (
                await client.get("/api/v1/projects", params={"tenant_id": "not-a-uuid"})
            ).status_code == 422

            combined = await client.get(
                "/api/v1/projects",
                params={"tenant_id": str(tenant_id), "status": "archived"},
            )
            assert combined.json() == []

            async with factory() as session:
                promoted = await session.get(User, user_a.id)
                promoted.global_role = "super_admin"
                await session.commit()
            super_admin_view = await client.get(
                "/api/v1/projects", params={"tenant_id": second_tenant["id"]}
            )
            assert super_admin_view.status_code == 200
            assert [row["id"] for row in super_admin_view.json()] == [second.json()["id"]]
            assert super_admin_view.json()[0]["role"] == "super_admin"

    asyncio.run(scenario())


def test_project_members_can_be_filtered_by_role_and_account_state() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            active_user,
            user_a,
            user_b,
            factory,
            tenant_id,
        ):
            await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "member"},
            )
            created = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Filtered"}
            )
            project_id = created.json()["id"]
            added = await client.post(
                f"/api/v1/projects/{project_id}/members",
                json={"user_id": str(user_b.id), "role": "developer"},
            )
            assert added.status_code == 201

            owners = await client.get(
                f"/api/v1/projects/{project_id}/members", params={"role": "owner"}
            )
            assert [row["user_id"] for row in owners.json()] == [str(user_a.id)]

            developers = await client.get(
                f"/api/v1/projects/{project_id}/members", params={"role": "developer"}
            )
            assert [row["user_id"] for row in developers.json()] == [str(user_b.id)]

            assert (
                await client.get(f"/api/v1/projects/{project_id}/members", params={"role": "admin"})
            ).status_code == 422

            async with factory() as session:
                stored = await session.get(User, user_b.id)
                stored.is_active = False
                await session.commit()

            deactivated = await client.get(
                f"/api/v1/projects/{project_id}/members", params={"account_active": "false"}
            )
            assert [row["user_id"] for row in deactivated.json()] == [str(user_b.id)]
            assert deactivated.json()[0]["account_active"] is False

            active_only = await client.get(
                f"/api/v1/projects/{project_id}/members", params={"account_active": "true"}
            )
            assert [row["user_id"] for row in active_only.json()] == [str(user_a.id)]

            combined = await client.get(
                f"/api/v1/projects/{project_id}/members",
                params={"account_active": "false", "role": "owner"},
            )
            assert combined.json() == []

    asyncio.run(scenario())


def test_tenant_administrators_can_read_project_members_without_membership() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            active_user,
            user_a,
            user_b,
            _factory,
            tenant_id,
        ):
            created = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Members view"}
            )
            project_id = created.json()["id"]
            await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "admin"},
            )

            active_user["id"] = user_b.id
            watched = await client.get(f"/api/v1/projects/{project_id}/members")
            assert watched.status_code == 200
            assert [(row["email"], row["role"]) for row in watched.json()] == [
                ("a@example.test", "owner")
            ]

            only_owners = await client.get(
                f"/api/v1/projects/{project_id}/members", params={"role": "owner"}
            )
            assert [row["user_id"] for row in only_owners.json()] == [str(user_a.id)]

            active_user["id"] = user_a.id
            demoted = await client.patch(
                f"/api/v1/tenants/{tenant_id}/members/{user_b.id}", json={"role": "member"}
            )
            assert demoted.status_code == 200
            active_user["id"] = user_b.id
            hidden = await client.get(f"/api/v1/projects/{project_id}/members")
            assert hidden.status_code == 404
            assert hidden.json()["detail"] == "project_not_found"

    asyncio.run(scenario())


def test_all_three_audit_readouts_expose_the_same_filter_contract() -> None:
    """A new audit filter must land on every readout, not just the one being edited."""
    schema = main.app.openapi()
    query_parameters = {}
    for path in (
        "/api/v1/tenants/{tenant_id}/audit",
        "/api/v1/projects/{project_id}/audit",
        "/api/v1/platform/audit",
    ):
        operation = schema["paths"][path]["get"]
        names = tuple(
            parameter["name"]
            for parameter in operation.get("parameters", [])
            if parameter["in"] == "query"
        )
    query_parameters[path] = names

    for path, names in query_parameters.items():
        assert names == AUDIT_QUERY_PARAMETERS, path
