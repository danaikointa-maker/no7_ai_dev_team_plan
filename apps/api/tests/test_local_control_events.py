"""HTTP/RBAC/atomicity coverage for P4.1 local control-event persistence."""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from copy import deepcopy
from dataclasses import dataclass
from uuid import UUID, uuid4

from httpx import ASGITransport, AsyncClient
from no7_api import local_control_events, main
from no7_api.auth import get_current_user
from no7_api.database import get_db_session
from no7_api.models import (
    AuditLog,
    Base,
    LocalControlEvent,
    LocalControlRunCursor,
    LocalControlRunSnapshot,
    Project,
    ProjectMembership,
    Tenant,
    TenantMembership,
    UnifiedWorkRuntimeTask,
    User,
)
from no7_api.unified_work import RUNTIME_TASK_NON_EXECUTING_STATES
from sqlalchemy import event as sqlalchemy_event
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

DIGEST = "a" * 64
RUNTIME_TASK_ID = "urt_control-42"
RUN_ID = "ucr_control-42"


@dataclass
class LocalControlEventHarness:
    client: AsyncClient
    factory: async_sessionmaker[AsyncSession]
    active_user: dict[str, UUID]
    users: dict[str, UUID]
    tenant_id: UUID
    project_id: UUID

    def as_user(self, name: str) -> None:
        self.active_user["id"] = self.users[name]


def event_document(
    *,
    event_type: str,
    sequence: int,
    event_id: UUID | None = None,
    run_id: str = RUN_ID,
    runtime_task_id: str = RUNTIME_TASK_ID,
) -> dict:
    payloads = {
        "control.run.opened": {"control_state": "registered_not_enqueued"},
        "control.review.recorded": {"review_state": "metadata_reviewed"},
        "control.approval.requested": {"approval_state": "pending"},
        "control.approval.resolved": {"approval_state": "approved"},
        "control.run.closed": {"closure_state": "closed_without_execution"},
    }
    return {
        "event_id": str(event_id or uuid4()),
        "event_type": event_type,
        "schema_version": "1.0",
        "runtime_task_id": runtime_task_id,
        "run_id": run_id,
        "sequence": sequence,
        "occurred_at": f"2026-12-02T00:0{sequence}:00Z",
        "correlation_id": str(uuid4()),
        "payload": payloads[event_type],
    }


@asynccontextmanager
async def local_control_event_test_app():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @sqlalchemy_event.listens_for(engine.sync_engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    users = {
        name: User(oidc_subject=f"local-control-event|{name}", email=f"{name}@example.test")
        for name in ("owner", "admin", "developer", "viewer", "outsider")
    }
    async with factory() as session:
        session.add_all(users.values())
        await session.flush()
        tenant = Tenant(name="Local control tenant", created_by=users["owner"].id)
        session.add(tenant)
        await session.flush()
        project = Project(
            tenant_id=tenant.id,
            name="Local control project",
            description="",
            created_by=users["owner"].id,
        )
        session.add(project)
        await session.flush()
        session.add_all(
            [
                TenantMembership(tenant_id=tenant.id, user_id=users["owner"].id, role="owner"),
                TenantMembership(tenant_id=tenant.id, user_id=users["admin"].id, role="admin"),
                TenantMembership(
                    tenant_id=tenant.id,
                    user_id=users["developer"].id,
                    role="member",
                ),
                TenantMembership(tenant_id=tenant.id, user_id=users["viewer"].id, role="member"),
            ]
        )
        await session.flush()
        session.add_all(
            [
                ProjectMembership(
                    tenant_id=tenant.id,
                    project_id=project.id,
                    user_id=users["owner"].id,
                    role="owner",
                ),
                ProjectMembership(
                    tenant_id=tenant.id,
                    project_id=project.id,
                    user_id=users["developer"].id,
                    role="developer",
                ),
                ProjectMembership(
                    tenant_id=tenant.id,
                    project_id=project.id,
                    user_id=users["viewer"].id,
                    role="viewer",
                ),
            ]
        )
        session.add(
            UnifiedWorkRuntimeTask(
                tenant_id=tenant.id,
                project_id=project.id,
                runtime_task_id=RUNTIME_TASK_ID,
                work_item_id="uwi_control-42",
                plan_id="uwp_control-42-v1",
                plan_sha256=DIGEST,
                work_package_id="wp_control-1",
                document_sha256=DIGEST,
                document={},
                registered_by=users["owner"].id,
                **RUNTIME_TASK_NON_EXECUTING_STATES,
            )
        )
        await session.commit()

    active_user = {"id": users["owner"].id}

    async def override_db():
        async with factory() as session:
            yield session

    async def override_user() -> User:
        async with factory() as session:
            user = await session.get(User, active_user["id"])
            assert user is not None
            return user

    main.app.dependency_overrides[get_db_session] = override_db
    main.app.dependency_overrides[get_current_user] = override_user
    transport = ASGITransport(app=main.app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        try:
            yield LocalControlEventHarness(
                client=client,
                factory=factory,
                active_user=active_user,
                users={name: user.id for name, user in users.items()},
                tenant_id=tenant.id,
                project_id=project.id,
            )
        finally:
            main.app.dependency_overrides.clear()
            await engine.dispose()


async def submit_event(harness: LocalControlEventHarness, document: dict):
    return await harness.client.post(
        f"/api/v1/projects/{harness.project_id}/control-events",
        json={"event": document},
    )


async def ledger_counts(harness: LocalControlEventHarness) -> tuple[int, int, int, int]:
    async with harness.factory() as session:
        event_count = await session.scalar(select(func.count()).select_from(LocalControlEvent))
        cursor_count = await session.scalar(select(func.count()).select_from(LocalControlRunCursor))
        snapshot_count = await session.scalar(
            select(func.count()).select_from(LocalControlRunSnapshot)
        )
        audit_count = await session.scalar(
            select(func.count())
            .select_from(AuditLog)
            .where(AuditLog.resource_type == "local_control_event")
        )
    return event_count or 0, cursor_count or 0, snapshot_count or 0, audit_count or 0


def test_local_control_events_are_idempotent_durable_ordered_and_nonexecuting() -> None:
    async def scenario() -> None:
        async with local_control_event_test_app() as harness:
            opened = event_document(event_type="control.run.opened", sequence=0)
            harness.as_user("owner")
            stored = await submit_event(harness, opened)
            assert stored.status_code == 201, stored.text
            receipt = stored.json()
            assert receipt["storage_state"] == "stored"
            assert receipt["event"]["sequence"] == 0
            assert receipt["event_cursor"] == {
                "run_id": RUN_ID,
                "after_sequence": 0,
                "after_event_id": opened["event_id"],
            }
            snapshot = receipt["snapshot"]
            assert snapshot["snapshot_sequence"] == 0
            assert snapshot["event_count"] == 1
            assert snapshot["stream_state"] == "open"
            assert snapshot["snapshot_state"] == "metadata_only_non_authoritative"
            assert snapshot["runtime_authorization_state"] == "not_authorized"
            assert snapshot["queue_admission_state"] == "not_admitted"
            assert snapshot["queue_state"] == "not_created"
            assert snapshot["worker_runtime_state"] == "disabled"
            assert snapshot["execution_state"] == "disabled"
            assert snapshot["source_access_state"] == "not_granted"
            assert snapshot["external_dispatch_state"] == "disabled"

            duplicate = await submit_event(harness, opened)
            assert duplicate.status_code == 200, duplicate.text
            assert duplicate.json()["storage_state"] == "duplicate"
            assert duplicate.json()["event"]["event_id"] == opened["event_id"]
            assert await ledger_counts(harness) == (1, 1, 1, 1)

            # An inherited tenant admin can append, while the event history itself
            # stays actor-free to project readers.
            harness.as_user("admin")
            reviewed = event_document(event_type="control.review.recorded", sequence=1)
            assert (await submit_event(harness, reviewed)).status_code == 201

            harness.as_user("owner")
            requested = event_document(event_type="control.approval.requested", sequence=2)
            resolved = event_document(event_type="control.approval.resolved", sequence=3)
            closed = event_document(event_type="control.run.closed", sequence=4)
            assert (await submit_event(harness, requested)).status_code == 201
            assert (await submit_event(harness, resolved)).status_code == 201
            final = await submit_event(harness, closed)
            assert final.status_code == 201
            assert final.json()["snapshot"]["stream_state"] == "closed"
            assert final.json()["snapshot"]["snapshot_sequence"] == 4
            assert final.json()["snapshot"]["event_count"] == 5
            assert await ledger_counts(harness) == (5, 1, 1, 5)

            harness.as_user("viewer")
            snapshot_response = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/control-events/runs/{RUN_ID}/snapshot"
            )
            assert snapshot_response.status_code == 200
            rendered_snapshot = json.dumps(snapshot_response.json()).lower()
            assert "recorded_by" not in rendered_snapshot
            assert "agent_id" not in rendered_snapshot
            assert "command" not in rendered_snapshot
            assert "source_path" not in rendered_snapshot

            replay = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/control-events/runs/{RUN_ID}/replay",
                params={"after_sequence": -1, "limit": 2},
            )
            assert replay.status_code == 200
            first_page = replay.json()
            assert first_page["replay_state"] == "historical_metadata_only"
            assert first_page["transport_state"] == "http_read_only"
            assert first_page["websocket_state"] == "not_available"
            assert [event["sequence"] for event in first_page["events"]] == [0, 1]
            assert first_page["has_more"] is True
            assert first_page["next_cursor"]["after_sequence"] == 1

            second_page = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/control-events/runs/{RUN_ID}/replay",
                params={"after_sequence": 1, "limit": 2},
            )
            assert second_page.status_code == 200
            assert [event["sequence"] for event in second_page.json()["events"]] == [2, 3]
            assert second_page.json()["has_more"] is True

            final_page = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/control-events/runs/{RUN_ID}/replay",
                params={"after_sequence": 3, "limit": 2},
            )
            assert final_page.status_code == 200
            assert [event["sequence"] for event in final_page.json()["events"]] == [4]
            assert final_page.json()["has_more"] is False
            assert final_page.json()["next_cursor"]["after_sequence"] == 4

            assert (
                await harness.client.patch(
                    f"/api/v1/projects/{harness.project_id}/control-events/runs/{RUN_ID}/snapshot",
                    json={},
                )
            ).status_code == 405
            assert (
                await harness.client.delete(
                    f"/api/v1/projects/{harness.project_id}/control-events/runs/{RUN_ID}/snapshot"
                )
            ).status_code == 405

    asyncio.run(scenario())


def test_local_control_events_are_isolated_between_projects_in_same_tenant() -> None:
    async def scenario() -> None:
        async with local_control_event_test_app() as harness:
            async with harness.factory() as session:
                other = Project(
                    tenant_id=harness.tenant_id,
                    name="Other project",
                    description="",
                    created_by=harness.users["owner"],
                )
                session.add(other)
                await session.commit()
                other_id = other.id

            opening = event_document(event_type="control.run.opened", sequence=0)
            assert (await submit_event(harness, opening)).status_code == 201
            other_base = f"/api/v1/projects/{other_id}/control-events"
            missing_task = await harness.client.post(other_base, json={"event": opening})
            assert missing_task.status_code == 409
            assert missing_task.json()["detail"] == "local_control_event_runtime_task_not_found"
            board = await harness.client.get(f"{other_base}/board")
            assert board.status_code == 200
            assert board.json()["snapshots"] == []
            for suffix in ("snapshot", "replay"):
                response = await harness.client.get(f"{other_base}/runs/{RUN_ID}/{suffix}")
                assert response.status_code == 404
            assert await ledger_counts(harness) == (1, 1, 1, 1)

            harness.as_user("viewer")
            for path in (f"{other_base}/board", f"{other_base}/runs/{RUN_ID}/snapshot"):
                response = await harness.client.get(path)
                assert response.status_code == 404
                assert response.json()["detail"] == "project_not_found"
            assert await ledger_counts(harness) == (1, 1, 1, 1)

    asyncio.run(scenario())


def test_local_control_events_isolate_tenants_and_recheck_revoked_membership() -> None:
    async def scenario() -> None:
        async with local_control_event_test_app() as harness:
            async with harness.factory() as session:
                tenant = Tenant(name="Other tenant", created_by=harness.users["outsider"])
                session.add(tenant)
                await session.flush()
                project = Project(
                    tenant_id=tenant.id,
                    name="Other tenant project",
                    description="",
                    created_by=harness.users["outsider"],
                )
                session.add(project)
                await session.flush()
                session.add_all(
                    [
                        TenantMembership(
                            tenant_id=tenant.id, user_id=harness.users["outsider"], role="owner"
                        ),
                        UnifiedWorkRuntimeTask(
                            tenant_id=tenant.id,
                            project_id=project.id,
                            runtime_task_id="urt_other-tenant-42",
                            work_item_id="uwi_other-tenant-42",
                            plan_id="uwp_other-tenant-42-v1",
                            plan_sha256=DIGEST,
                            work_package_id="wp_other-tenant-1",
                            document_sha256=DIGEST,
                            document={},
                            registered_by=harness.users["outsider"],
                            **RUNTIME_TASK_NON_EXECUTING_STATES,
                        ),
                    ]
                )
                await session.commit()
                other_id = project.id

            original = event_document(event_type="control.run.opened", sequence=0)
            assert (await submit_event(harness, original)).status_code == 201
            other_path = f"/api/v1/projects/{other_id}/control-events"
            harness.as_user("outsider")
            other_event = event_document(
                event_type="control.run.opened",
                sequence=0,
                runtime_task_id="urt_other-tenant-42",
            )
            created = await harness.client.post(other_path, json={"event": other_event})
            assert created.status_code == 201, created.text
            for project_id, own_event in (
                (other_id, other_event),
                (harness.project_id, original),
            ):
                harness.as_user("outsider" if project_id == other_id else "owner")
                base = f"/api/v1/projects/{project_id}/control-events"
                replay = await harness.client.get(f"{base}/runs/{RUN_ID}/replay")
                assert replay.status_code == 200
                assert [event["event_id"] for event in replay.json()["events"]] == [
                    own_event["event_id"]
                ]
                board = await harness.client.get(f"{base}/board")
                assert board.status_code == 200
                assert board.json()["total_persisted_snapshots"] == 1

            harness.as_user("outsider")
            original_base = f"/api/v1/projects/{harness.project_id}/control-events"
            for path in (f"{original_base}/board", f"{original_base}/runs/{RUN_ID}/replay"):
                response = await harness.client.get(path)
                assert response.status_code == 404
                assert response.json()["detail"] == "project_not_found"
            denied = await harness.client.post(original_base, json={"event": original})
            assert denied.status_code == 404
            assert denied.json()["detail"] == "project_not_found"

            harness.as_user("viewer")
            replay_path = f"{original_base}/runs/{RUN_ID}/replay"
            before = await harness.client.get(replay_path)
            assert before.status_code == 200
            cursor = before.json()["next_cursor"]["after_sequence"]
            async with harness.factory() as session:
                membership = await session.scalar(
                    select(ProjectMembership).where(
                        ProjectMembership.project_id == harness.project_id,
                        ProjectMembership.user_id == harness.users["viewer"],
                    )
                )
                assert membership is not None
                await session.delete(membership)
                await session.commit()
            revoked = await harness.client.get(replay_path, params={"after_sequence": cursor})
            assert revoked.status_code == 404
            assert revoked.json()["detail"] == "project_not_found"
            assert await ledger_counts(harness) == (2, 2, 2, 2)

    asyncio.run(scenario())


def test_local_control_event_transaction_failure_rolls_back_every_staged_row(monkeypatch) -> None:
    async def reject_snapshot(*_args, **_kwargs):
        # Simulate a database write failure after the handler staged the event and
        # cursor but before any commit. The public response must not leave either
        # object (or an audit row) durable.
        raise IntegrityError("INSERT local_control_run_snapshots", {}, RuntimeError("forced"))

    monkeypatch.setattr(local_control_events, "_materialize_snapshot", reject_snapshot)

    async def scenario() -> None:
        async with local_control_event_test_app() as harness:
            response = await submit_event(
                harness,
                event_document(event_type="control.run.opened", sequence=0),
            )
            assert response.status_code == 409
            assert response.json()["detail"] == "local_control_event_conflict"
            assert await ledger_counts(harness) == (0, 0, 0, 0)

    asyncio.run(scenario())


def test_local_control_event_refusals_are_scoped_and_leave_no_partial_ledger_state() -> None:
    async def scenario() -> None:
        async with local_control_event_test_app() as harness:
            opening = event_document(event_type="control.run.opened", sequence=0)

            harness.as_user("developer")
            forbidden = await submit_event(harness, opening)
            assert forbidden.status_code == 403
            assert forbidden.json()["detail"] == "local_control_event_role_insufficient"
            assert await ledger_counts(harness) == (0, 0, 0, 0)

            harness.as_user("owner")
            unsafe = deepcopy(opening)
            unsafe["payload"]["command"] = "run tests now"
            invalid = await submit_event(harness, unsafe)
            assert invalid.status_code == 422
            assert invalid.json()["detail"] == "invalid_local_control_event_contract"
            assert await ledger_counts(harness) == (0, 0, 0, 0)

            missing_task = event_document(
                event_type="control.run.opened",
                sequence=0,
                runtime_task_id="urt_missing-42",
            )
            missing = await submit_event(harness, missing_task)
            assert missing.status_code == 409
            assert missing.json()["detail"] == "local_control_event_runtime_task_not_found"
            assert await ledger_counts(harness) == (0, 0, 0, 0)

            gap_first = event_document(event_type="control.run.opened", sequence=1)
            gap = await submit_event(harness, gap_first)
            assert gap.status_code == 409
            assert gap.json()["detail"] == "local_control_event_sequence_gap"
            assert await ledger_counts(harness) == (0, 0, 0, 0)

            accepted = await submit_event(harness, opening)
            assert accepted.status_code == 201
            assert await ledger_counts(harness) == (1, 1, 1, 1)

            stale = await submit_event(
                harness,
                event_document(event_type="control.review.recorded", sequence=0),
            )
            assert stale.status_code == 409
            assert stale.json()["detail"] == "local_control_event_sequence_stale"

            gap = await submit_event(
                harness,
                event_document(event_type="control.review.recorded", sequence=2),
            )
            assert gap.status_code == 409
            assert gap.json()["detail"] == "local_control_event_sequence_gap"

            reopened = await submit_event(
                harness,
                event_document(event_type="control.run.opened", sequence=1),
            )
            assert reopened.status_code == 409
            assert reopened.json()["detail"] == "local_control_event_run_already_open"
            assert await ledger_counts(harness) == (1, 1, 1, 1)

            reviewed = event_document(event_type="control.review.recorded", sequence=1)
            assert (await submit_event(harness, reviewed)).status_code == 201
            closed = event_document(event_type="control.run.closed", sequence=2)
            assert (await submit_event(harness, closed)).status_code == 201
            assert await ledger_counts(harness) == (3, 1, 1, 3)

            closed_reject = await submit_event(
                harness,
                event_document(event_type="control.review.recorded", sequence=3),
            )
            assert closed_reject.status_code == 409
            assert closed_reject.json()["detail"] == "local_control_event_run_closed"

            conflicting_id = deepcopy(opening)
            conflicting_id["run_id"] = "ucr_conflict-42"
            conflict = await submit_event(harness, conflicting_id)
            assert conflict.status_code == 409
            assert conflict.json()["detail"] == "local_control_event_conflict"
            assert await ledger_counts(harness) == (3, 1, 1, 3)

            outside_cursor = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/control-events/runs/{RUN_ID}/replay",
                params={"after_sequence": 3},
            )
            assert outside_cursor.status_code == 409
            assert outside_cursor.json()["detail"] == "local_control_replay_cursor_out_of_range"

            harness.as_user("outsider")
            hidden = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/control-events/runs/{RUN_ID}/snapshot"
            )
            assert hidden.status_code == 404
            assert hidden.json()["detail"] == "project_not_found"

    asyncio.run(scenario())


def test_local_control_project_board_is_bounded_persisted_only_and_read_only() -> None:
    async def scenario() -> None:
        async with local_control_event_test_app() as harness:
            board_path = f"/api/v1/projects/{harness.project_id}/control-events/board"

            # A successful empty response is deliberately distinct from an unavailable API or an
            # inferred idle worker: it only says there are no persisted P4.1 checkpoints here.
            empty = await harness.client.get(board_path)
            assert empty.status_code == 200, empty.text
            assert empty.json() == {
                "board_state": "persisted_local_control_metadata_only",
                "source_state": "local_control_run_snapshots",
                "transport_state": "http_read_only",
                "websocket_state": "not_available",
                "live_progress_state": "not_available",
                "total_persisted_snapshots": 0,
                "limit": 25,
                "offset": 0,
                "snapshots": [],
            }
            assert await ledger_counts(harness) == (0, 0, 0, 0)

            first_run = "ucr_board-first-42"
            second_run = "ucr_board-second-42"
            assert (
                await submit_event(
                    harness,
                    event_document(
                        event_type="control.run.opened",
                        sequence=0,
                        run_id=first_run,
                    ),
                )
            ).status_code == 201
            assert (
                await submit_event(
                    harness,
                    event_document(
                        event_type="control.run.opened",
                        sequence=0,
                        run_id=second_run,
                    ),
                )
            ).status_code == 201
            before_read = await ledger_counts(harness)

            # A direct viewer can read only this deliberately safe project metadata.
            # The page has no event body, actor, opaque task document, approval value, command,
            # source, or live state.
            harness.as_user("viewer")
            first_page = await harness.client.get(board_path, params={"limit": 1, "offset": 0})
            assert first_page.status_code == 200, first_page.text
            rendered = first_page.json()
            assert rendered["board_state"] == "persisted_local_control_metadata_only"
            assert rendered["source_state"] == "local_control_run_snapshots"
            assert rendered["transport_state"] == "http_read_only"
            assert rendered["websocket_state"] == "not_available"
            assert rendered["live_progress_state"] == "not_available"
            assert rendered["total_persisted_snapshots"] == 2
            assert rendered["limit"] == 1
            assert rendered["offset"] == 0
            assert len(rendered["snapshots"]) == 1
            snapshot_text = json.dumps(rendered["snapshots"]).lower()
            for forbidden in (
                "recorded_by",
                '"payload"',
                '"document"',
                "approval_state",
                '"command"',
                "source_path",
                "agent_id",
            ):
                assert forbidden not in snapshot_text
            # A board read cannot append, advance, re-materialize, or audit anything.
            assert await ledger_counts(harness) == before_read

            second_page = await harness.client.get(board_path, params={"limit": 1, "offset": 1})
            assert second_page.status_code == 200, second_page.text
            assert second_page.json()["total_persisted_snapshots"] == 2
            assert second_page.json()["offset"] == 1
            seen_runs = {
                rendered["snapshots"][0]["run_id"],
                second_page.json()["snapshots"][0]["run_id"],
            }
            assert seen_runs == {first_run, second_run}

            for params in ({"limit": 0}, {"limit": 201}, {"offset": -1}):
                rejected = await harness.client.get(board_path, params=params)
                assert rejected.status_code == 422, (params, rejected.text)

            for method in ("POST", "PATCH", "DELETE"):
                response = await harness.client.request(method, board_path, json={})
                assert response.status_code == 405, (method, response.text)

    asyncio.run(scenario())


def test_local_control_project_board_keeps_project_scope_and_conceals_nonmembers() -> None:
    async def scenario() -> None:
        async with local_control_event_test_app() as harness:
            original_run = "ucr_board-original-42"
            assert (
                await submit_event(
                    harness,
                    event_document(
                        event_type="control.run.opened",
                        sequence=0,
                        run_id=original_run,
                    ),
                )
            ).status_code == 201

            # Create another project in the same tenant to prove the board does not turn a tenant
            # manager's read permission into a cross-project aggregate or leak a foreign checkpoint.
            async with harness.factory() as session:
                other_project = Project(
                    tenant_id=harness.tenant_id,
                    name="Other local-control project",
                    description="",
                    created_by=harness.users["owner"],
                )
                session.add(other_project)
                await session.flush()
                session.add(
                    UnifiedWorkRuntimeTask(
                        tenant_id=harness.tenant_id,
                        project_id=other_project.id,
                        runtime_task_id="urt_board-other-42",
                        work_item_id="uwi_board-other-42",
                        plan_id="uwp_board-other-42-v1",
                        plan_sha256=DIGEST,
                        work_package_id="wp_board-other-1",
                        document_sha256=DIGEST,
                        document={},
                        registered_by=harness.users["owner"],
                        **RUNTIME_TASK_NON_EXECUTING_STATES,
                    )
                )
                await session.commit()
                other_project_id = other_project.id

            other_run = "ucr_board-other-42"
            other_response = await harness.client.post(
                f"/api/v1/projects/{other_project_id}/control-events",
                json={
                    "event": event_document(
                        event_type="control.run.opened",
                        sequence=0,
                        run_id=other_run,
                        runtime_task_id="urt_board-other-42",
                    )
                },
            )
            assert other_response.status_code == 201, other_response.text

            original_board = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/control-events/board"
            )
            assert original_board.status_code == 200, original_board.text
            assert original_board.json()["total_persisted_snapshots"] == 1
            assert [snapshot["run_id"] for snapshot in original_board.json()["snapshots"]] == [
                original_run
            ]
            assert other_run not in json.dumps(original_board.json())

            harness.as_user("outsider")
            concealed = await harness.client.get(
                f"/api/v1/projects/{harness.project_id}/control-events/board"
            )
            assert concealed.status_code == 404
            assert concealed.json()["detail"] == "project_not_found"

    asyncio.run(scenario())
