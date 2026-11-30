import asyncio
import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from uuid import UUID

from no7_api import office_tasks
from no7_api.artifact_store import ImmutableArtifactStore
from no7_api.models import (
    AuditLog,
    OfficeTask,
    OfficeTaskDependency,
    OfficeWorkerCredential,
    Tenant,
)
from no7_api.rate_limit import FixedWindowRequestLimiter
from sqlalchemy import func, select
from test_projects import project_test_app

ROOT = Path(__file__).resolve().parents[3]


def task_request(project_id: str, *, depends_on: list[str] | None = None) -> dict:
    payload = json.loads((ROOT / "examples" / "office-task-v1.json").read_text(encoding="utf-8"))
    payload["project_id"] = project_id
    payload["expires_at"] = (datetime.now(UTC) + timedelta(minutes=10)).isoformat()
    payload["depends_on"] = depends_on or []
    return payload


def assert_versioned_task_events(rows) -> None:
    assert rows
    assert all(row.get("event_version") == 1 for row in rows)


def test_office_task_create_list_cancel_and_audit() -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _user_a, _user_b, factory, tenant_id):
            project_response = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Office task"}
            )
            project_id = project_response.json()["id"]
            url = f"/api/v1/projects/{project_id}/office-tasks"
            headers = {"Idempotency-Key": "request-00000001"}
            payload = task_request(project_id)
            created = await client.post(url, json=payload, headers=headers)
            assert created.status_code == 201
            task = created.json()
            assert task["state"] == "queued"
            assert task["task_type"] == "quality_review"
            assert task["requester_id"] == str(_user_a.id)
            assert task["task_contract"]["requested_capabilities"] == ["repo.read"]

            replay = await client.post(url, json=payload, headers=headers)
            assert replay.status_code == 200
            assert replay.json()["id"] == task["id"]
            assert (await client.get(url + "?state=queued")).json()[0]["id"] == task["id"]

            cancelled = await client.post(f"{url}/{task['id']}/cancel")
            assert cancelled.status_code == 200
            assert cancelled.json()["state"] == "cancelled"
            assert cancelled.json()["cancelled_at"] is not None
            assert (await client.post(f"{url}/{task['id']}/cancel")).json()["state"] == "cancelled"
            assert (await client.get(url + "?state=queued")).json() == []

            async with factory() as session:
                assert await session.scalar(select(func.count()).select_from(OfficeTask)) == 1
                actions = set(
                    await session.scalars(
                        select(AuditLog.action).where(AuditLog.resource_type == "office_task")
                    )
                )
                assert actions == {"office.task_queued", "office.task_cancelled"}
                assert_versioned_task_events(
                    list(
                        await session.scalars(
                            select(AuditLog.details).where(AuditLog.resource_type == "office_task")
                        )
                    )
                )

    asyncio.run(scenario())


def test_office_task_rejects_unsafe_scope_and_expiry() -> None:
    async def scenario():
        async with project_test_app() as (client, _active, *_rest):
            tenant_id = _rest[-1]
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Contract"}
            )
            project_id = project.json()["id"]
            url = f"/api/v1/projects/{project_id}/office-tasks"
            headers = {"Idempotency-Key": "request-unsafe-01"}

            payload = task_request(project_id)
            payload["resource_scope"]["allowed_paths"] = ["../../.env"]
            assert (await client.post(url, json=payload, headers=headers)).status_code == 422

            payload = task_request(project_id)
            payload["resource_scope"]["allowed_paths"] = ["workspace/.env.production"]
            assert (
                await client.post(
                    url, json=payload, headers={"Idempotency-Key": "request-unsafe-path"}
                )
            ).status_code == 422

            payload = task_request(project_id)
            payload["requested_capabilities"] = ["mt5.order.send"]
            assert (
                await client.post(
                    url, json=payload, headers={"Idempotency-Key": "request-unsafe-02"}
                )
            ).status_code == 422

            payload = task_request(project_id)
            payload["command"] = ["sh", "-c", "touch /tmp/executed"]
            assert (
                await client.post(
                    url, json=payload, headers={"Idempotency-Key": "request-untrusted-command"}
                )
            ).status_code == 422

            payload = task_request(project_id)
            payload["requested_capabilities"] = ["patch.propose"]
            assert (
                await client.post(
                    url, json=payload, headers={"Idempotency-Key": "request-unpinned-patch"}
                )
            ).status_code == 422

            payload["base_sha"] = "a" * 40
            pinned = await client.post(
                url, json=payload, headers={"Idempotency-Key": "request-pinned-patch"}
            )
            assert pinned.status_code == 201
            assert pinned.json()["task_contract"]["base_sha"] == "a" * 40

            payload["base_sha"] = "b" * 40
            changed_source_replay = await client.post(
                url,
                json=payload,
                headers={"Idempotency-Key": "request-pinned-patch"},
            )
            assert changed_source_replay.status_code == 409
            assert changed_source_replay.json()["detail"] == "idempotency_scope_conflict"

            payload = task_request(project_id)
            payload["expires_at"] = (datetime.now(UTC) - timedelta(seconds=1)).isoformat()
            assert (
                await client.post(
                    url, json=payload, headers={"Idempotency-Key": "request-unsafe-03"}
                )
            ).status_code == 422

    asyncio.run(scenario())


def test_office_task_is_project_scoped_and_viewer_cannot_submit_or_cancel() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            active_user,
            user_a,
            user_b,
            _factory,
            tenant_id,
        ):
            first = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "First"}
            )
            first_id = first.json()["id"]
            second = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Second"}
            )
            second_id = second.json()["id"]
            await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "member"},
            )
            await client.post(
                f"/api/v1/projects/{first_id}/members",
                json={"user_id": str(user_b.id), "role": "viewer"},
            )
            url = f"/api/v1/projects/{first_id}/office-tasks"
            created = await client.post(
                url,
                json=task_request(first_id),
                headers={"Idempotency-Key": "request-owner-0001"},
            )
            task_id = created.json()["id"]

            active_user["id"] = user_b.id
            assert (await client.get(url)).status_code == 200
            assert (
                await client.post(
                    url,
                    json=task_request(first_id),
                    headers={"Idempotency-Key": "request-viewer-001"},
                )
            ).status_code == 403
            assert (await client.post(f"{url}/{task_id}/cancel")).status_code == 403
            assert (
                await client.get(f"/api/v1/projects/{second_id}/office-tasks")
            ).status_code == 404

            active_user["id"] = user_a.id
            assert (await client.get(f"/api/v1/projects/{second_id}/office-tasks")).json() == []

    asyncio.run(scenario())


def test_office_task_dependencies_are_same_project_and_blocked() -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _user_a, _user_b, _factory, tenant_id):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "DAG"}
            )
            project_id = project.json()["id"]
            url = f"/api/v1/projects/{project_id}/office-tasks"
            parent = await client.post(
                url,
                json=task_request(project_id),
                headers={"Idempotency-Key": "request-parent-001"},
            )
            child = await client.post(
                url,
                json=task_request(project_id, depends_on=[parent.json()["id"]]),
                headers={"Idempotency-Key": "request-child-0001"},
            )
            assert child.status_code == 201
            assert child.json()["state"] == "blocked"

            other_project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Other DAG"}
            )
            other_id = other_project.json()["id"]
            bad_dependency = await client.post(
                url,
                json=task_request(project_id, depends_on=[parent.json()["id"], other_id]),
                headers={"Idempotency-Key": "request-cross-project"},
            )
            assert bad_dependency.status_code == 422

    asyncio.run(scenario())


def test_office_task_dependency_fanout_is_bounded(monkeypatch) -> None:
    monkeypatch.setattr("no7_api.office_tasks.MAX_TASK_DEPENDENTS", 1)

    async def scenario():
        async with project_test_app() as (client, _active, _user_a, _user_b, _factory, tenant_id):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Fanout cap"}
            )
            project_id = project.json()["id"]
            task_url = f"/api/v1/projects/{project_id}/office-tasks"
            parent = await client.post(
                task_url,
                json=task_request(project_id),
                headers={"Idempotency-Key": "fanout-parent-0001"},
            )
            assert parent.status_code == 201
            child_payload = task_request(project_id, depends_on=[parent.json()["id"]])
            first = await client.post(
                task_url,
                json=child_payload,
                headers={"Idempotency-Key": "fanout-child-first-0001"},
            )
            assert first.status_code == 201
            second = await client.post(
                task_url,
                json=child_payload,
                headers={"Idempotency-Key": "fanout-child-second-0001"},
            )
            assert second.status_code == 409
            assert second.json()["detail"] == "office_task_dependency_fanout_limit"

    asyncio.run(scenario())


def test_fenced_completion_unblocks_only_after_all_dependencies_report_complete() -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _user_a, _user_b, factory, tenant_id):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Task DAG"}
            )
            project_id = project.json()["id"]
            url = f"/api/v1/projects/{project_id}/office-tasks"
            first = await client.post(
                url,
                json=task_request(project_id),
                headers={"Idempotency-Key": "dag-parent-first-0001"},
            )
            second = await client.post(
                url,
                json=task_request(project_id),
                headers={"Idempotency-Key": "dag-parent-second-01"},
            )
            dependent = await client.post(
                url,
                json=task_request(project_id, depends_on=[first.json()["id"], second.json()["id"]]),
                headers={"Idempotency-Key": "dag-dependent-task-01"},
            )
            assert dependent.json()["state"] == "blocked"
            async with factory() as session:
                assert (
                    await session.scalar(select(func.count()).select_from(OfficeTaskDependency))
                    == 2
                )

            issued = await client.post(url + "/worker-credentials", json={"name": "dag-worker"})
            worker_headers = {"X-No7-Office-Worker": issued.json()["token"]}
            first_lease = await client.post(url + "/claim", json={}, headers=worker_headers)
            first_done = await client.post(
                f"{url}/{first_lease.json()['id']}/complete",
                json={"lease_generation": first_lease.json()["lease_generation"]},
                headers=worker_headers,
            )
            assert first_done.status_code == 200
            assert first_done.json()["state"] == "completed"
            assert first_done.json()["completed_at"] is not None
            assert (await client.get(url + "?state=blocked")).json()[0]["id"] == dependent.json()[
                "id"
            ]

            stale = await client.post(
                f"{url}/{first_lease.json()['id']}/complete",
                json={"lease_generation": first_lease.json()["lease_generation"]},
                headers=worker_headers,
            )
            assert stale.status_code == 409
            second_lease = await client.post(url + "/claim", json={}, headers=worker_headers)
            second_done = await client.post(
                f"{url}/{second_lease.json()['id']}/complete",
                json={"lease_generation": second_lease.json()["lease_generation"]},
                headers=worker_headers,
            )
            assert second_done.status_code == 200
            ready = await client.get(url + "?state=queued")
            assert [entry["id"] for entry in ready.json()] == [dependent.json()["id"]]
            async with factory() as session:
                actions = set(await session.scalars(select(AuditLog.action)))
                assert "office.task_completion_reported" in actions
                assert "office.task_unblocked" in actions
                assert_versioned_task_events(
                    list(
                        await session.scalars(
                            select(AuditLog.details).where(AuditLog.resource_type == "office_task")
                        )
                    )
                )

    asyncio.run(scenario())


def test_office_task_idempotency_conflict() -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _user_a, _user_b, _factory, tenant_id):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Idempotency"}
            )
            project_id = project.json()["id"]
            url = f"/api/v1/projects/{project_id}/office-tasks"
            headers = {"Idempotency-Key": "request-conflict-1"}
            assert (
                await client.post(url, json=task_request(project_id), headers=headers)
            ).status_code == 201
            changed = task_request(project_id)
            changed["title"] = "Different content"
            conflict = await client.post(url, json=changed, headers=headers)
            assert conflict.status_code == 409
            assert conflict.json()["detail"] == "idempotency_scope_conflict"

    asyncio.run(scenario())


def test_project_worker_credential_is_scoped_hashed_expiring_and_revocable() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            active_user,
            user_a,
            user_b,
            factory,
            tenant_id,
        ):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Worker identity"}
            )
            project_id = project.json()["id"]
            task_url = f"/api/v1/projects/{project_id}/office-tasks"
            issued = await client.post(
                task_url + "/worker-credentials",
                json={"name": "vm100-office-worker", "ttl_seconds": 600},
            )
            assert issued.status_code == 201
            assert issued.headers["cache-control"] == "no-store"
            credential = issued.json()
            assert credential["token"].startswith("no7ow1.")
            worker_headers = {"X-No7-Office-Worker": credential["token"]}
            listed_credentials = await client.get(task_url + "/worker-credentials")
            assert listed_credentials.status_code == 200
            assert listed_credentials.json()[0]["id"] == credential["credential_id"]
            assert "token" not in listed_credentials.json()[0]

            identity = await client.get(task_url + "/worker-identity", headers=worker_headers)
            assert identity.status_code == 200
            assert identity.json()["credential_id"] == credential["credential_id"]
            assert identity.json()["project_id"] == project_id

            async with factory() as session:
                stored = await session.get(
                    OfficeWorkerCredential, UUID(credential["credential_id"])
                )
                assert stored.token_hash != credential["token"]
                assert len(stored.token_hash) == 64
                audit_details = list(
                    await session.scalars(
                        select(AuditLog.details).where(
                            AuditLog.action == "office.worker_credential_issued"
                        )
                    )
                )
                assert credential["token"] not in json.dumps(audit_details)
                assert stored.last_used_at is not None

            await client.post(
                f"/api/v1/tenants/{tenant_id}/members",
                json={"user_id": str(user_b.id), "role": "member"},
            )
            await client.post(
                f"/api/v1/projects/{project_id}/members",
                json={"user_id": str(user_b.id), "role": "developer"},
            )
            active_user["id"] = user_b.id
            assert (
                await client.post(
                    task_url + "/worker-credentials",
                    json={"name": "unauthorized", "ttl_seconds": 600},
                )
            ).status_code == 403

            active_user["id"] = user_a.id
            revoked = await client.post(
                f"{task_url}/worker-credentials/{credential['credential_id']}/revoke"
            )
            assert revoked.status_code == 204
            assert (
                await client.get(task_url + "/worker-identity", headers=worker_headers)
            ).status_code == 401
            assert (
                await client.post(task_url + "/expire", headers=worker_headers)
            ).status_code == 401

    asyncio.run(scenario())


def test_project_worker_credential_rejects_wrong_scope_expiry_and_bad_tokens() -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _user_a, _user_b, factory, tenant_id):
            first = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Worker A"}
            )
            second = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Worker B"}
            )
            project_id = first.json()["id"]
            other_id = second.json()["id"]
            task_url = f"/api/v1/projects/{project_id}/office-tasks"
            issued = await client.post(
                task_url + "/worker-credentials", json={"name": "expiring", "ttl_seconds": 60}
            )
            token = issued.json()["token"]
            assert (
                await client.get(
                    f"/api/v1/projects/{other_id}/office-tasks/worker-identity",
                    headers={"X-No7-Office-Worker": token},
                )
            ).status_code == 401
            assert (
                await client.get(
                    task_url + "/worker-identity",
                    headers={"X-No7-Office-Worker": "no7ow1.invalid"},
                )
            ).status_code == 401

            credential_id = issued.json()["credential_id"]
            async with factory() as session:
                record = await session.get(OfficeWorkerCredential, UUID(credential_id))
                record.expires_at = datetime.now(UTC) - timedelta(seconds=1)
                await session.commit()
            expired = await client.get(
                task_url + "/worker-identity", headers={"X-No7-Office-Worker": token}
            )
            assert expired.status_code == 401
            assert expired.json()["detail"] == "office_worker_token_expired"

    asyncio.run(scenario())


def test_office_worker_claims_one_task_and_expired_lease_gets_new_fence() -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _user_a, _user_b, factory, tenant_id):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Worker claim"}
            )
            project_id = project.json()["id"]
            task_url = f"/api/v1/projects/{project_id}/office-tasks"
            payload = task_request(project_id)
            payload["limits"]["max_attempts"] = 3
            created = await client.post(
                task_url,
                json=payload,
                headers={"Idempotency-Key": "claim-task-000001"},
            )
            issued = await client.post(
                task_url + "/worker-credentials", json={"name": "claim-worker"}
            )
            headers = {"X-No7-Office-Worker": issued.json()["token"]}

            claimed = await client.post(
                task_url + "/claim", json={"lease_seconds": 30}, headers=headers
            )
            assert claimed.status_code == 200
            lease = claimed.json()
            assert lease["id"] == created.json()["id"]
            assert lease["lease_generation"] == 1
            assert lease["attempt_count"] == 1
            assert (await client.get(task_url + "?state=leased")).json()[0]["id"] == lease["id"]
            assert (
                await client.post(task_url + "/claim", json={}, headers=headers)
            ).status_code == 204

            heartbeat = await client.post(
                f"{task_url}/{lease['id']}/heartbeat",
                json={"lease_generation": 1, "lease_seconds": 120},
                headers=headers,
            )
            assert heartbeat.status_code == 200
            assert heartbeat.json()["lease_expires_at"] > lease["lease_expires_at"]
            stale_fence = await client.post(
                f"{task_url}/{lease['id']}/heartbeat",
                json={"lease_generation": 0},
                headers=headers,
            )
            assert stale_fence.status_code == 422

            async with factory() as session:
                task = await session.get(OfficeTask, UUID(lease["id"]))
                task.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
                await session.commit()
            reclaimed = await client.post(task_url + "/claim", json={}, headers=headers)
            assert reclaimed.status_code == 200
            assert reclaimed.json()["lease_generation"] == 2
            stale_heartbeat = await client.post(
                f"{task_url}/{lease['id']}/heartbeat",
                json={"lease_generation": 1},
                headers=headers,
            )
            assert stale_heartbeat.status_code == 409

            async with factory() as session:
                actions = set(
                    await session.scalars(
                        select(AuditLog.action).where(AuditLog.action == "office.task_claimed")
                    )
                )
                assert actions == {"office.task_claimed"}
                assert_versioned_task_events(
                    list(
                        await session.scalars(
                            select(AuditLog.details).where(AuditLog.action == "office.task_claimed")
                        )
                    )
                )

            released = await client.post(
                f"{task_url}/{lease['id']}/release",
                json={"lease_generation": 2, "reason": "test_yield"},
                headers=headers,
            )
            assert released.status_code == 200
            assert released.json()["state"] == "queued"
            async with factory() as session:
                task = await session.get(OfficeTask, UUID(lease["id"]))
                assert task.lease_generation == 3
                assert task.leased_by_credential_id is None
                assert task.lease_expires_at is None
            reclaimed_after_release = await client.post(
                task_url + "/claim", json={}, headers=headers
            )
            assert reclaimed_after_release.status_code == 200
            assert reclaimed_after_release.json()["lease_generation"] == 4
            stale_release = await client.post(
                f"{task_url}/{lease['id']}/release",
                json={"lease_generation": 2},
                headers=headers,
            )
            assert stale_release.status_code == 409

    asyncio.run(scenario())


def test_office_worker_scope_is_rechecked_after_project_archive_and_tenant_suspend() -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _owner, _dev, factory, tenant_id):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Scope recheck"}
            )
            project_id = project.json()["id"]
            task_url = f"/api/v1/projects/{project_id}/office-tasks"
            task = await client.post(
                task_url,
                json=task_request(project_id),
                headers={"Idempotency-Key": "scope-recheck-0001"},
            )
            issued = await client.post(
                task_url + "/worker-credentials", json={"name": "scope-recheck-worker"}
            )
            headers = {"X-No7-Office-Worker": issued.json()["token"]}

            archived = await client.patch(
                f"/api/v1/projects/{project_id}/status", json={"status": "archived"}
            )
            assert archived.status_code == 200
            blocked_by_archive = await client.post(task_url + "/claim", json={}, headers=headers)
            assert blocked_by_archive.status_code == 409
            assert blocked_by_archive.json()["detail"] == "project_archived"

            restored = await client.patch(
                f"/api/v1/projects/{project_id}/status", json={"status": "active"}
            )
            assert restored.status_code == 200
            claim = await client.post(task_url + "/claim", json={}, headers=headers)
            assert claim.status_code == 200
            lease = claim.json()

            async with factory() as session:
                tenant = await session.get(Tenant, tenant_id)
                tenant.status = "suspended"
                await session.commit()
            blocked_by_suspension = await client.post(
                f"{task_url}/{task.json()['id']}/heartbeat",
                json={"lease_generation": lease["lease_generation"]},
                headers=headers,
            )
            assert blocked_by_suspension.status_code == 409
            assert blocked_by_suspension.json()["detail"] == "tenant_suspended"

    asyncio.run(scenario())


def test_office_worker_request_rate_limit_is_per_credential(monkeypatch) -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _owner, _dev, _factory, tenant_id):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Rate limit"}
            )
            task_url = f"/api/v1/projects/{project.json()['id']}/office-tasks"
            first = await client.post(task_url + "/worker-credentials", json={"name": "budget-a"})
            second = await client.post(task_url + "/worker-credentials", json={"name": "budget-b"})
            monkeypatch.setattr(
                office_tasks,
                "OFFICE_WORKER_REQUEST_LIMITER",
                FixedWindowRequestLimiter(max_requests=1, window_seconds=60),
            )

            first_headers = {"X-No7-Office-Worker": first.json()["token"]}
            second_headers = {"X-No7-Office-Worker": second.json()["token"]}
            assert (
                await client.get(task_url + "/worker-identity", headers=first_headers)
            ).status_code == 200
            limited = await client.get(task_url + "/worker-identity", headers=first_headers)
            assert limited.status_code == 429
            assert limited.json()["detail"] == "office_worker_rate_limited"
            assert limited.headers["retry-after"] == "60"
            assert (
                await client.get(task_url + "/worker-identity", headers=second_headers)
            ).status_code == 200

    asyncio.run(scenario())


def test_office_task_attempt_cap_dead_letters_expired_and_released_leases() -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _user_a, _user_b, factory, tenant_id):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Attempt cap"}
            )
            project_id = project.json()["id"]
            task_url = f"/api/v1/projects/{project_id}/office-tasks"
            created = []
            for key in ("attempt-cap-expired-0001", "attempt-cap-release-0001"):
                response = await client.post(
                    task_url,
                    json=task_request(project_id),
                    headers={"Idempotency-Key": key},
                )
                assert response.status_code == 201
                created.append(response.json())

            issued = await client.post(
                task_url + "/worker-credentials", json={"name": "cap-worker"}
            )
            headers = {"X-No7-Office-Worker": issued.json()["token"]}
            first = await client.post(task_url + "/claim", json={}, headers=headers)
            assert first.status_code == 200
            assert first.json()["id"] == created[0]["id"]
            async with factory() as session:
                task = await session.get(OfficeTask, UUID(first.json()["id"]))
                task.lease_expires_at = datetime.now(UTC) - timedelta(seconds=1)
                await session.commit()

            # The final expired attempt is fenced and dead-lettered on the next poll.
            assert (
                await client.post(task_url + "/claim", json={}, headers=headers)
            ).status_code == 204
            second = await client.post(task_url + "/claim", json={}, headers=headers)
            assert second.status_code == 200
            assert second.json()["id"] == created[1]["id"]
            released = await client.post(
                f"{task_url}/{second.json()['id']}/release",
                json={"lease_generation": second.json()["lease_generation"]},
                headers=headers,
            )
            assert released.status_code == 200
            assert released.json()["state"] == "dead_letter"
            assert released.json()["attempt_count"] == 1
            assert {
                row["id"] for row in (await client.get(task_url + "?state=dead_letter")).json()
            } == {row["id"] for row in created}
            async with factory() as session:
                actions = set(
                    await session.scalars(
                        select(AuditLog.action).where(
                            AuditLog.action == "office.task_dead_lettered"
                        )
                    )
                )
                assert actions == {"office.task_dead_lettered"}
                assert_versioned_task_events(
                    list(
                        await session.scalars(
                            select(AuditLog.details).where(
                                AuditLog.action == "office.task_dead_lettered"
                            )
                        )
                    )
                )

    asyncio.run(scenario())


def test_office_task_expiry_sweeper_expires_a_bounded_project_batch_and_fences_leases() -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _user_a, _user_b, factory, tenant_id):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Expiry sweep"}
            )
            project_id = project.json()["id"]
            task_url = f"/api/v1/projects/{project_id}/office-tasks"
            created = []
            for key in ("expiry-sweep-queued-0001", "expiry-sweep-leased-0001"):
                response = await client.post(
                    task_url,
                    json=task_request(project_id),
                    headers={"Idempotency-Key": key},
                )
                assert response.status_code == 201
                created.append(response.json())

            issued = await client.post(
                task_url + "/worker-credentials", json={"name": "expiry-worker"}
            )
            headers = {"X-No7-Office-Worker": issued.json()["token"]}
            lease = await client.post(task_url + "/claim", json={}, headers=headers)
            assert lease.status_code == 200
            leased_id = lease.json()["id"]

            async with factory() as session:
                for task_id in created:
                    task = await session.get(OfficeTask, UUID(task_id["id"]))
                    task.expires_at = datetime.now(UTC) - timedelta(seconds=1)
                await session.commit()

            swept = await client.post(task_url + "/expire", headers=headers)
            assert swept.status_code == 200
            assert swept.json() == {"expired_count": 2, "has_more": False}
            assert (await client.post(task_url + "/expire", headers=headers)).json() == {
                "expired_count": 0,
                "has_more": False,
            }
            assert {
                row["id"] for row in (await client.get(task_url + "?state=expired")).json()
            } == {row["id"] for row in created}
            stale_heartbeat = await client.post(
                f"{task_url}/{leased_id}/heartbeat",
                json={"lease_generation": lease.json()["lease_generation"]},
                headers=headers,
            )
            assert stale_heartbeat.status_code == 409
            async with factory() as session:
                task = await session.get(OfficeTask, UUID(leased_id))
                assert task.state == "expired"
                assert task.lease_generation == lease.json()["lease_generation"] + 1
                assert task.leased_by_credential_id is None
                assert task.lease_expires_at is None
                assert (
                    await session.scalar(
                        select(func.count()).where(AuditLog.action == "office.task_expired")
                    )
                    == 2
                )
                assert_versioned_task_events(
                    list(
                        await session.scalars(
                            select(AuditLog.details).where(AuditLog.action == "office.task_expired")
                        )
                    )
                )

    asyncio.run(scenario())


def test_office_task_expiry_sweeper_stops_at_one_hundred_and_resumes() -> None:
    async def scenario():
        async with project_test_app() as (
            client,
            _active,
            user_a,
            _user_b,
            factory,
            tenant_id,
        ):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Expiry batch"}
            )
            project_id = UUID(project.json()["id"])
            task_url = f"/api/v1/projects/{project_id}/office-tasks"
            payload = task_request(str(project_id))
            expires_at = datetime.now(UTC) - timedelta(seconds=5)
            async with factory() as session:
                session.add_all(
                    OfficeTask(
                        tenant_id=tenant_id,
                        project_id=project_id,
                        requester_id=user_a.id,
                        idempotency_key=f"expiry-page-{index:04d}",
                        request_fingerprint="a" * 64,
                        task_type="documentation",
                        state="queued",
                        task_contract=payload,
                        expires_at=expires_at,
                    )
                    for index in range(101)
                )
                await session.commit()

            issued = await client.post(
                task_url + "/worker-credentials", json={"name": "expiry-batch-worker"}
            )
            headers = {"X-No7-Office-Worker": issued.json()["token"]}
            first = await client.post(task_url + "/expire", headers=headers)
            assert first.status_code == 200
            assert first.json() == {"expired_count": 100, "has_more": True}
            second = await client.post(task_url + "/expire", headers=headers)
            assert second.status_code == 200
            assert second.json() == {"expired_count": 1, "has_more": False}
            async with factory() as session:
                assert (
                    await session.scalar(
                        select(func.count())
                        .select_from(OfficeTask)
                        .where(OfficeTask.project_id == project_id, OfficeTask.state == "expired")
                    )
                    == 101
                )

    asyncio.run(scenario())


def test_office_worker_claims_oldest_available_task_first_with_stable_tie_break() -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _user_a, _user_b, factory, tenant_id):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "FIFO queue"}
            )
            project_id = project.json()["id"]
            task_url = f"/api/v1/projects/{project_id}/office-tasks"
            created = []
            for key in (
                "fifo-task-older-000001",
                "fifo-task-tie-a-000001",
                "fifo-task-tie-b-000001",
            ):
                response = await client.post(
                    task_url,
                    json=task_request(project_id),
                    headers={"Idempotency-Key": key},
                )
                assert response.status_code == 201
                created.append(response.json())
            async with factory() as session:
                older = await session.get(OfficeTask, UUID(created[0]["id"]))
                tied = [await session.get(OfficeTask, UUID(row["id"])) for row in created[1:]]
                now = datetime.now(UTC)
                older.created_at = now - timedelta(minutes=2)
                for task in tied:
                    task.created_at = now - timedelta(minutes=1)
                await session.commit()

            issued = await client.post(
                task_url + "/worker-credentials", json={"name": "fifo-worker"}
            )
            headers = {"X-No7-Office-Worker": issued.json()["token"]}
            first = await client.post(task_url + "/claim", json={}, headers=headers)
            claims = [first]
            claims.extend(
                [await client.post(task_url + "/claim", json={}, headers=headers) for _ in range(2)]
            )
            assert all(response.status_code == 200 for response in claims)
            expected = [created[0]["id"], *sorted(row["id"] for row in created[1:])]
            assert [response.json()["id"] for response in claims] == expected

    asyncio.run(scenario())


def test_office_task_claim_scope_expiry_and_owner_cancellation() -> None:
    async def scenario():
        async with project_test_app() as (client, _active, _user_a, _user_b, factory, tenant_id):
            first = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Claim A"}
            )
            second = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Claim B"}
            )
            project_id = first.json()["id"]
            other_id = second.json()["id"]
            url = f"/api/v1/projects/{project_id}/office-tasks"
            other_url = f"/api/v1/projects/{other_id}/office-tasks"
            task = await client.post(
                url,
                json=task_request(project_id),
                headers={"Idempotency-Key": "claim-cancel-0001"},
            )
            issued = await client.post(url + "/worker-credentials", json={"name": "scope-worker"})
            headers = {"X-No7-Office-Worker": issued.json()["token"]}
            assert (
                await client.post(other_url + "/claim", json={}, headers=headers)
            ).status_code == 401
            assert (
                await client.post(url + "/claim", json={"lease_seconds": 9}, headers=headers)
            ).status_code == 422
            claimed = await client.post(url + "/claim", json={}, headers=headers)
            cancelled = await client.post(f"{url}/{task.json()['id']}/cancel")
            assert claimed.status_code == 200
            assert cancelled.status_code == 200
            assert cancelled.json()["state"] == "cancelled"
            async with factory() as session:
                stored = await session.get(OfficeTask, UUID(task.json()["id"]))
                assert stored.leased_by_credential_id is None
                assert stored.lease_expires_at is None

    asyncio.run(scenario())


def test_worker_task_artifacts_are_fenced_immutable_and_project_readable(
    tmp_path: Path, monkeypatch
) -> None:
    store = ImmutableArtifactStore(tmp_path / "artifacts")
    monkeypatch.setattr(office_tasks, "task_artifact_store", lambda: store)

    async def scenario():
        async with project_test_app() as (client, _active, _user_a, _user_b, factory, tenant_id):
            project = await client.post(
                "/api/v1/projects", json={"tenant_id": str(tenant_id), "name": "Artifact task"}
            )
            project_id = project.json()["id"]
            task_url = f"/api/v1/projects/{project_id}/office-tasks"
            payload = task_request(project_id)
            payload["requested_capabilities"] = ["repo.read", "patch.propose"]
            payload["base_sha"] = "a" * 40
            created = await client.post(
                task_url,
                json=payload,
                headers={"Idempotency-Key": "artifact-task-000001"},
            )
            assert created.status_code == 201
            task_id = created.json()["id"]

            issued = await client.post(
                task_url + "/worker-credentials", json={"name": "artifact-worker"}
            )
            headers = {"X-No7-Office-Worker": issued.json()["token"]}
            lease = await client.post(task_url + "/claim", json={}, headers=headers)
            assert lease.status_code == 200
            generation = lease.json()["lease_generation"]

            content = b"diff --git a/source.py b/source.py\n"
            digest = sha256(content).hexdigest()
            upload_headers = {
                **headers,
                "X-No7-Office-Lease-Generation": str(generation),
                "X-Artifact-Sha256": digest,
                "Content-Type": "application/octet-stream",
            }
            upload_url = f"{task_url}/{task_id}/artifacts/patch"
            uploaded = await client.put(upload_url, content=content, headers=upload_headers)
            assert uploaded.status_code == 200
            assert uploaded.json() == {
                "task_id": task_id,
                "kind": "patch",
                "sha256": digest,
                "size_bytes": len(content),
                "immutable": True,
            }

            repeated = await client.put(upload_url, content=content, headers=upload_headers)
            assert repeated.status_code == 200
            changed = b"different patch\n"
            changed_headers = {**upload_headers, "X-Artifact-Sha256": sha256(changed).hexdigest()}
            conflict = await client.put(upload_url, content=changed, headers=changed_headers)
            assert conflict.status_code == 409
            stale_headers = {**upload_headers, "X-No7-Office-Lease-Generation": "0"}
            stale = await client.put(upload_url, content=content, headers=stale_headers)
            assert stale.status_code == 409
            oversized = b"x" * (64 * 1024 + 1)
            oversized_headers = {
                **upload_headers,
                "X-Artifact-Sha256": sha256(oversized).hexdigest(),
            }
            too_large = await client.put(upload_url, content=oversized, headers=oversized_headers)
            assert too_large.status_code == 413

            task_read = await client.get(task_url)
            assert task_read.status_code == 200
            assert task_read.json()[0]["artifact_manifest"]["patch"] == {
                "sha256": digest,
                "size_bytes": len(content),
            }
            download = await client.get(upload_url)
            assert download.status_code == 200
            assert download.content == content

            async with factory() as session:
                task = await session.get(OfficeTask, UUID(task_id))
                assert task.artifact_manifest["patch"]["sha256"] == digest
                events = list(
                    await session.scalars(
                        select(AuditLog.details).where(
                            AuditLog.action == "office.task.artifact_stored"
                        )
                    )
                )
                assert len(events) == 1
                assert_versioned_task_events(events)

    asyncio.run(scenario())
