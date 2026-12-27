"""Isolated HTTP checks for No7-owned project tasks; no worker is involved."""

import asyncio
from uuid import UUID

import pytest
from no7_api.models import AuditLog, CentralTask, ProjectMembership, Tenant, TenantMembership
from sqlalchemy import event, func, select
from test_projects import project_test_app


def test_create_and_list_tasks_are_project_scoped_and_audited() -> None:
    async def scenario():
        async with project_test_app() as (client, active_user, user_a, user_b, factory, tenant_id):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Central"}
            )
            assert project.status_code == 201
            url = f"/api/v1/projects/{project.json()['id']}/tasks"
            created = await client.post(url, json={"title": "  First task  "})
            assert created.status_code == 201
            assert created.json()["title"] == "First task"
            assert created.json()["status"] == "backlog"
            assert [item["id"] for item in (await client.get(url)).json()] == [created.json()["id"]]
            assert (await client.post(url, json={"title": "   "})).status_code == 422
            async with factory() as session:
                audit = (
                    await session.scalars(select(AuditLog).where(AuditLog.action == "task.created"))
                ).all()
                assert len(audit) == 1
                assert audit[0].actor_user_id == user_a.id
            active_user["id"] = user_b.id
            assert (await client.get(url)).status_code == 404
            assert (await client.post(url, json={"title": "Denied"})).status_code == 404
            async with factory() as session:
                session.add(TenantMembership(tenant_id=tenant_id, user_id=user_b.id, role="member"))
                await session.flush()
                session.add(
                    ProjectMembership(
                        tenant_id=tenant_id,
                        project_id=UUID(project.json()["id"]),
                        user_id=user_b.id,
                        role="viewer",
                    )
                )
                await session.commit()
            assert (await client.get(url)).status_code == 200
            assert (await client.post(url, json={"title": "Denied"})).status_code == 403

    asyncio.run(scenario())


def test_task_detail_requires_project_membership_and_matches_project() -> None:
    async def scenario():
        async with project_test_app() as (client, active_user, _, user_b, _, tenant_id):
            body = {"tenant_id": str(tenant_id), "name": "First"}
            first = (await client.post("/api/v1/projects", json=body)).json()["id"]
            body["name"] = "Second"
            second = (await client.post("/api/v1/projects", json=body)).json()["id"]
            first_url = f"/api/v1/projects/{first}/tasks"
            task = (await client.post(first_url, json={"title": "First"})).json()
            result = await client.get(f"{first_url}/{task['id']}")
            assert result.status_code == 200
            assert result.json()["id"] == task["id"]
            assert (
                await client.get(f"/api/v1/projects/{second}/tasks/{task['id']}")
            ).status_code == 404
            active_user["id"] = user_b.id
            assert (await client.get(f"{first_url}/{task['id']}")).status_code == 404

    asyncio.run(scenario())


def test_archived_project_rejects_task_creation_without_audit() -> None:
    async def scenario():
        async with project_test_app() as (client, _, _, _, factory, tenant_id):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Archive"}
            )
            project_url = f"/api/v1/projects/{project.json()['id']}"
            assert (
                await client.patch(f"{project_url}/status", json={"status": "archived"})
            ).status_code == 200
            assert (
                await client.post(f"{project_url}/tasks", json={"title": "No"})
            ).status_code == 409
            async with factory() as session:
                assert await session.scalar(select(func.count()).select_from(CentralTask)) == 0
                count = await session.scalar(
                    select(func.count())
                    .select_from(AuditLog)
                    .where(AuditLog.action == "task.created")
                )
                assert count == 0

    asyncio.run(scenario())


def test_list_pagination_and_project_isolation() -> None:
    async def scenario():
        async with project_test_app() as (client, _, _, _, _, tenant_id):
            body = {"tenant_id": str(tenant_id), "name": "First"}
            first = (await client.post("/api/v1/projects", json=body)).json()["id"]
            body["name"] = "Second"
            second = (await client.post("/api/v1/projects", json=body)).json()["id"]
            first_url = f"/api/v1/projects/{first}/tasks"
            second_url = f"/api/v1/projects/{second}/tasks"
            for title in ("A", "B"):
                assert (await client.post(first_url, json={"title": title})).status_code == 201
            assert (await client.post(second_url, json={"title": "Other"})).status_code == 201
            assert [item["title"] for item in (await client.get(first_url)).json()] == ["A", "B"]
            assert [
                item["title"]
                for item in (await client.get(first_url, params={"limit": 1, "offset": 1})).json()
            ] == ["B"]
            assert (await client.get(first_url, params={"limit": 201})).status_code == 422

    asyncio.run(scenario())


def test_update_title_requires_current_version_and_audits() -> None:
    async def scenario():
        async with project_test_app() as (client, _, _, _, factory, tenant_id):
            project = (
                await client.post(
                    "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Project"}
                )
            ).json()["id"]
            url = f"/api/v1/projects/{project}/tasks"
            created = (await client.post(url, json={"title": "Initial"})).json()
            assert created["version"] == 1
            target = f"{url}/{created['id']}"
            updated = await client.patch(target, json={"title": "  Changed  ", "version": 1})
            assert updated.status_code == 200
            assert updated.json()["title"] == "Changed"
            assert updated.json()["version"] == 2
            assert (
                await client.patch(target, json={"title": "Lost", "version": 1})
            ).status_code == 409
            assert (await client.get(target)).json()["title"] == "Changed"
            async with factory() as session:
                logs = (
                    await session.scalars(select(AuditLog).where(AuditLog.action == "task.updated"))
                ).all()
                assert len(logs) == 1
                assert "Changed" not in str(logs[0].details)

    asyncio.run(scenario())


def test_update_permissions_revocation_invalid_and_archived() -> None:
    async def scenario():
        async with project_test_app() as (client, active_user, user_a, user_b, factory, tenant_id):
            project = (
                await client.post(
                    "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Project"}
                )
            ).json()["id"]
            project_url = f"/api/v1/projects/{project}"
            task = (await client.post(f"{project_url}/tasks", json={"title": "Task"})).json()
            target = f"{project_url}/tasks/{task['id']}"
            for payload in (
                {"title": "  ", "version": 1},
                {"title": "X", "version": True},
                {"title": "X", "version": 1, "status": "done"},
            ):
                assert (await client.patch(target, json=payload)).status_code == 422
            async with factory() as session:
                session.add(TenantMembership(tenant_id=tenant_id, user_id=user_b.id, role="member"))
                await session.flush()
                session.add(
                    ProjectMembership(
                        tenant_id=tenant_id,
                        project_id=UUID(project),
                        user_id=user_b.id,
                        role="viewer",
                    )
                )
                await session.commit()
            active_user["id"] = user_b.id
            assert (
                await client.patch(target, json={"title": "No", "version": 1})
            ).status_code == 403
            async with factory() as session:
                membership = await session.scalar(
                    select(ProjectMembership).where(
                        ProjectMembership.project_id == UUID(project),
                        ProjectMembership.user_id == user_b.id,
                    )
                )
                membership.is_active = False
                await session.commit()
            assert (await client.get(target)).status_code == 404
            assert (
                await client.patch(target, json={"title": "No", "version": 1})
            ).status_code == 404
            active_user["id"] = user_a.id
            assert (
                await client.patch(f"{project_url}/status", json={"status": "archived"})
            ).status_code == 200
            assert (
                await client.patch(target, json={"title": "No", "version": 1})
            ).status_code == 409
            assert (await client.get(target)).json()["version"] == 1
            async with factory() as session:
                count = await session.scalar(
                    select(func.count())
                    .select_from(AuditLog)
                    .where(AuditLog.action == "task.updated")
                )
                assert count == 0

    asyncio.run(scenario())


def test_audit_failure_rolls_back_task_update() -> None:
    async def scenario():
        async with project_test_app() as (client, _, _, _, _, tenant_id):
            project = (
                await client.post(
                    "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Project"}
                )
            ).json()["id"]
            url = f"/api/v1/projects/{project}/tasks"
            task = (await client.post(url, json={"title": "Initial"})).json()
            target = f"{url}/{task['id']}"

            def reject_audit(_mapper, _connection, audit):
                if audit.action == "task.updated":
                    raise RuntimeError("synthetic audit failure")

            event.listen(AuditLog, "before_insert", reject_audit)
            try:
                with pytest.raises(RuntimeError, match="synthetic audit failure"):
                    await client.patch(target, json={"title": "Changed", "version": 1})
            finally:
                event.remove(AuditLog, "before_insert", reject_audit)
            current = (await client.get(target)).json()
            assert current["title"] == "Initial"
            assert current["version"] == 1

    asyncio.run(scenario())


def test_rejects_version_exceeding_database_integer_range() -> None:
    async def scenario():
        async with project_test_app() as (client, _, _, _, _, tenant_id):
            project = (
                await client.post(
                    "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Project"}
                )
            ).json()["id"]
            url = f"/api/v1/projects/{project}/tasks"
            task = (await client.post(url, json={"title": "Initial"})).json()
            response = await client.patch(
                f"{url}/{task['id']}", json={"title": "Change", "version": 2147483648}
            )
            assert response.status_code == 422

    asyncio.run(scenario())


def test_central_tasks_are_isolated_across_tenants() -> None:
    async def scenario():
        async with project_test_app() as (client, active_user, user_a, user_b, factory, tenant_a):
            async with factory() as session:
                tenant = Tenant(name="Second tenant", created_by=user_b.id)
                session.add(tenant)
                await session.flush()
                tenant_b = tenant.id
                session.add(TenantMembership(tenant_id=tenant_b, user_id=user_b.id, role="owner"))
                await session.commit()
            first = (
                await client.post(
                    "/api/v1/projects", json={"tenant_id": str(tenant_a), "name": "First"}
                )
            ).json()["id"]
            first_url = f"/api/v1/projects/{first}/tasks"
            task_a = (await client.post(first_url, json={"title": "Tenant A"})).json()
            active_user["id"] = user_b.id
            second = (
                await client.post(
                    "/api/v1/projects", json={"tenant_id": str(tenant_b), "name": "Second"}
                )
            ).json()["id"]
            second_url = f"/api/v1/projects/{second}/tasks"
            task_b = (await client.post(second_url, json={"title": "Tenant B"})).json()
            assert (await client.get(first_url)).status_code == 404
            assert (await client.get(f"{first_url}/{task_a['id']}")).status_code == 404
            assert (
                await client.patch(
                    f"{first_url}/{task_a['id']}", json={"title": "No", "version": 1}
                )
            ).status_code == 404
            assert (await client.get(f"{second_url}/{task_a['id']}")).status_code == 404
            active_user["id"] = user_a.id
            assert (await client.get(second_url)).status_code == 404
            assert (await client.get(f"{first_url}/{task_a['id']}")).json()["title"] == "Tenant A"
            async with factory() as session:
                tasks = (await session.scalars(select(CentralTask))).all()
                assert {(str(t.tenant_id), str(t.id)) for t in tasks} == {
                    (str(tenant_a), task_a["id"]),
                    (str(tenant_b), task_b["id"]),
                }

    asyncio.run(scenario())


def test_audit_failure_rolls_back_task_creation() -> None:
    async def scenario():
        async with project_test_app() as (client, _, _, _, factory, tenant_id):
            project = (
                await client.post(
                    "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Project"}
                )
            ).json()["id"]

            def reject_audit(_mapper, _connection, audit):
                if audit.action == "task.created":
                    raise RuntimeError("synthetic create audit failure")

            event.listen(AuditLog, "before_insert", reject_audit)
            try:
                with pytest.raises(RuntimeError, match="synthetic create audit failure"):
                    await client.post(f"/api/v1/projects/{project}/tasks", json={"title": "Task"})
            finally:
                event.remove(AuditLog, "before_insert", reject_audit)
            async with factory() as session:
                assert await session.scalar(select(func.count()).select_from(CentralTask)) == 0
                assert (
                    await session.scalar(
                        select(func.count())
                        .select_from(AuditLog)
                        .where(AuditLog.action == "task.created")
                    )
                    == 0
                )

    asyncio.run(scenario())
