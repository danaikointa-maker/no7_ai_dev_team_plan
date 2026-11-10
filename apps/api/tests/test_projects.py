import asyncio
from contextlib import asynccontextmanager

from httpx import ASGITransport, AsyncClient
from no7_api import auth, main
from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import AuditLog, Base, User
from no7_api.settings import Settings
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


@asynccontextmanager
async def project_test_app():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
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
            yield client, active_user, user_a, user_b, factory
        finally:
            main.app.dependency_overrides.clear()
            await engine.dispose()


def test_project_create_scope_membership_and_audit() -> None:
    async def scenario():
        async with project_test_app() as (client, active_user, user_a, user_b, factory):
            created = await client.post(
                "/api/v1/projects",
                json={"name": "  Test Project  ", "repository_url": "https://github.com/acme/demo"},
            )
            assert created.status_code == 201
            project = created.json()
            assert project["name"] == "Test Project"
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

    asyncio.run(scenario())


def test_project_member_roles_and_last_owner_protection() -> None:
    async def scenario():
        async with project_test_app() as (client, active_user, user_a, user_b, _factory):
            created = await client.post("/api/v1/projects", json={"name": "Membership test"})
            project_id = created.json()["id"]
            added = await client.post(
                f"/api/v1/projects/{project_id}/members",
                json={"user_id": str(user_b.id), "role": "viewer"},
            )
            assert added.status_code == 201
            assert added.json()["role"] == "viewer"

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
            active_user["id"] = user_b.id
            assert (await client.get(f"/api/v1/projects/{project_id}")).status_code == 404

    asyncio.run(scenario())


def test_project_repository_url_rejects_credentials_and_non_https() -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _user_a, _user_b, _factory):
            for url in (
                "https://user:token@example.com/repo",
                "http://example.com/repo",
                "file:///tmp/repo",
            ):
                response = await client.post(
                    "/api/v1/projects", json={"name": "Invalid URL", "repository_url": url}
                )
                assert response.status_code == 422

    asyncio.run(scenario())


def test_project_routes_fail_closed_without_oidc(monkeypatch) -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _user_a, _user_b, _factory):
            main.app.dependency_overrides.pop(get_current_user)
            monkeypatch.setattr(auth, "get_settings", lambda: Settings())
            response = await client.get("/api/v1/projects")
            assert response.status_code == 503
            assert response.json()["detail"] == "identity_provider_not_configured"

    asyncio.run(scenario())
