"""Additional task API checks using the disposable SQLite project fixture."""

import asyncio
from uuid import uuid4

from no7_api.models import AuditLog, CentralTask
from sqlalchemy import func, select
from test_projects import project_test_app


async def make_project(client, tenant_id):
    response = await client.post(
        "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Test project"}
    )
    assert response.status_code == 201
    return f"/api/v1/projects/{response.json()['id']}/tasks"


def test_invalid_creation_does_not_write_task_or_audit():
    async def scenario():
        async with project_test_app() as (client, _, _, _, factory, tenant_id):
            url = await make_project(client, tenant_id)
            for body in ({"title": " "}, {"title": "x", "status": "done"}, {"title": "x" * 301}):
                assert (await client.post(url, json=body)).status_code == 422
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


def test_unknown_task_read_and_update_do_not_create_update_audit():
    async def scenario():
        async with project_test_app() as (client, _, _, _, factory, tenant_id):
            url = f"{await make_project(client, tenant_id)}/{uuid4()}"
            assert (await client.get(url)).status_code == 404
            assert (await client.patch(url, json={"title": "New", "version": 1})).status_code == 404
            async with factory() as session:
                assert (
                    await session.scalar(
                        select(func.count())
                        .select_from(AuditLog)
                        .where(AuditLog.action == "task.updated")
                    )
                    == 0
                )

    asyncio.run(scenario())


def test_task_cannot_be_updated_through_a_different_project():
    async def scenario():
        async with project_test_app() as (client, _, _, _, factory, tenant_id):
            first = await make_project(client, tenant_id)
            second = await make_project(client, tenant_id)
            created = await client.post(first, json={"title": "Original"})
            assert created.status_code == 201
            task_id = created.json()["id"]
            assert (
                await client.patch(f"{second}/{task_id}", json={"title": "Wrong", "version": 1})
            ).status_code == 404
            current = (await client.get(f"{first}/{task_id}")).json()
            assert (current["title"], current["version"]) == ("Original", 1)
            async with factory() as session:
                assert (
                    await session.scalar(
                        select(func.count())
                        .select_from(AuditLog)
                        .where(AuditLog.action == "task.updated")
                    )
                    == 0
                )

    asyncio.run(scenario())


def test_stale_update_does_not_add_audit_or_change_database():
    async def scenario():
        async with project_test_app() as (client, _, _, _, factory, tenant_id):
            url = await make_project(client, tenant_id)
            created = await client.post(url, json={"title": "Original"})
            assert created.status_code == 201
            target = f"{url}/{created.json()['id']}"
            assert (
                await client.patch(target, json={"title": "Accepted", "version": 1})
            ).status_code == 200
            assert (
                await client.patch(target, json={"title": "Stale", "version": 1})
            ).status_code == 409
            async with factory() as session:
                task = (await session.scalars(select(CentralTask))).one()
                assert (task.title, task.version) == ("Accepted", 2)
                assert (
                    await session.scalar(
                        select(func.count())
                        .select_from(AuditLog)
                        .where(AuditLog.action == "task.updated")
                    )
                    == 1
                )

    asyncio.run(scenario())


def test_invalid_pagination_is_rejected():
    async def scenario():
        async with project_test_app() as (client, _, _, _, _, tenant_id):
            url = await make_project(client, tenant_id)
            for params in ({"limit": 0}, {"limit": 201}, {"offset": -1}):
                assert (await client.get(url, params=params)).status_code == 422
            assert (await client.get(url, params={"limit": 1, "offset": 0})).json() == []

    asyncio.run(scenario())


def test_task_audit_correlates_requests_without_recording_titles():
    async def scenario():
        async with project_test_app() as (client, _, user, _, factory, tenant_id):
            url = await make_project(client, tenant_id)
            created = await client.post(
                url,
                json={"title": "Synthetic private create title"},
                headers={"X-Request-ID": "task-create-0001"},
            )
            assert created.status_code == 201
            task = created.json()
            updated = await client.patch(
                f"{url}/{task['id']}",
                json={"title": "Synthetic private update title", "version": 1},
                headers={"X-Request-ID": "task-update-0001"},
            )
            assert updated.status_code == 200
            async with factory() as session:
                logs = (
                    await session.scalars(
                        select(AuditLog).where(
                            AuditLog.action.in_(["task.created", "task.updated"])
                        )
                    )
                ).all()
                assert len(logs) == 2
                by_action = {row.action: row for row in logs}
                for action, request_id in (
                    ("task.created", "task-create-0001"),
                    ("task.updated", "task-update-0001"),
                ):
                    row = by_action[action]
                    assert row.actor_user_id == user.id
                    assert row.tenant_id == tenant_id
                    assert str(row.project_id) == task["project_id"]
                    assert row.resource_id == task["id"]
                    assert row.details["request_id"] == request_id
                    assert "Synthetic private" not in str(row.details)
                assert by_action["task.updated"].details["changed_fields"] == ["title"]

    asyncio.run(scenario())
