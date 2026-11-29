"""Lease/revalidation boundaries for the metadata-only Office worker."""

import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from no7_api import approvals
from no7_api.models import (
    AuditLog,
    OfficeApproval,
    Project,
    ProjectMembership,
    TenantMembership,
    User,
)
from no7_api.office_review import checkpoint_review, claim_review
from sqlalchemy import select
from test_office_approvals import (
    payload,
    setup,
    upload_required_artifacts,
    with_required_artifacts,
)
from test_office_tasks import task_request
from test_projects import project_test_app


@asynccontextmanager
async def review_app(tmp_path, monkeypatch):
    async with project_test_app() as (client, active, owner, developer, factory, tenant_id):
        path = await setup(client, factory, developer, tenant_id)
        project_id = UUID(path.split("/")[4])
        async with factory() as session:
            reviewer = User(oidc_subject=str(uuid4()), email=f"{uuid4()}@example.test")
            session.add(reviewer)
            await session.flush()
            session.add(TenantMembership(tenant_id=tenant_id, user_id=reviewer.id, role="member"))
            await session.flush()
            session.add(
                ProjectMembership(
                    tenant_id=tenant_id, project_id=project_id, user_id=reviewer.id, role="reviewer"
                )
            )
            await session.commit()
        active["id"] = developer.id
        body, artifacts = with_required_artifacts(payload())
        body["manifest"]["paths"] = ["docs/a.md", "docs/b.md"]
        row = (await client.post(path, json=body)).json()
        monkeypatch.setattr(
            approvals,
            "get_settings",
            lambda: type("Settings", (), {"artifact_root": str(tmp_path)})(),
        )
        await upload_required_artifacts(client, path, row, body, artifacts)
        active["id"] = owner.id
        assert (
            await client.post(
                f"{path}/{row['id']}/decision",
                json={"decision": "approve", "fingerprint": row["fingerprint"]},
            )
        ).status_code == 200
        yield client, active, owner, developer, reviewer, factory, path, row, project_id


def args(row, project_id, reviewer):
    return dict(
        project_id=project_id,
        approval_id=UUID(row["id"]),
        worker_id=reviewer.id,
        fingerprint=row["fingerprint"],
    )


def test_review_api_is_bounded_readonly_and_no_replay(tmp_path, monkeypatch):
    async def scenario():
        async with review_app(tmp_path, monkeypatch) as (
            client,
            active,
            _,
            _,
            reviewer,
            factory,
            path,
            row,
            _,
        ):
            active["id"] = reviewer.id
            result = await client.post(
                f"{path}/{row['id']}/review", json={"fingerprint": row["fingerprint"]}
            )
            assert result.status_code == 200, result.text
            candidates = await client.get(path, params={"review_candidates": "true"})
            assert candidates.status_code == 200 and candidates.json() == []
            history = await client.get(path)
            assert len(history.json()) == 1 and history.json()[0]["review_state"] == "completed"

            assert result.json() == dict(
                kind="manifest_consistency_only",
                paths_checked=2,
                paths_total=2,
                artifact_content_verified=False,
                execution_enabled=False,
                complete=True,
            )
            assert (
                await client.post(
                    f"{path}/{row['id']}/review", json={"fingerprint": row["fingerprint"]}
                )
            ).status_code == 409
            async with factory() as session:
                stored = await session.get(OfficeApproval, UUID(row["id"]))
                assert stored.state == "queued" and stored.review_state == "completed"
                actions = (await session.scalars(select(AuditLog.action))).all()
                assert actions.count("office.review.completed") == 1

    asyncio.run(scenario())


@pytest.mark.parametrize("review_decision", ["accepted", "changes_requested"])
def test_review_required_task_waits_for_linked_acceptance_before_unblocking(
    tmp_path, monkeypatch, review_decision
):
    async def scenario():
        async with review_app(tmp_path, monkeypatch) as (
            client,
            active,
            owner,
            developer,
            reviewer,
            _factory,
            path,
            _unlinked_row,
            project_id,
        ):
            task_url = f"/api/v1/projects/{project_id}/office-tasks"
            task_body = task_request(str(project_id))
            task_body["human_review_required"] = True
            active["id"] = developer.id
            task = await client.post(
                task_url,
                json=task_body,
                headers={"Idempotency-Key": "review-gated-task-0001"},
            )
            assert task.status_code == 201, task.text
            child = await client.post(
                task_url,
                json=task_request(str(project_id), depends_on=[task.json()["id"]]),
                headers={"Idempotency-Key": "review-gated-child-0001"},
            )
            assert child.json()["state"] == "blocked"

            approval_body, artifacts = with_required_artifacts(payload())
            approval_body["manifest"]["office_task_id"] = task.json()["id"]
            approval_body["manifest"]["task_ref"] = task.json()["id"]
            linked_approval = await client.post(path, json=approval_body)
            assert linked_approval.status_code == 201, linked_approval.text
            approval = linked_approval.json()
            duplicate_body = dict(approval_body)
            duplicate_body["idempotency_key"] = str(uuid4())
            duplicate = await client.post(path, json=duplicate_body)
            assert duplicate.status_code == 409
            assert duplicate.json()["detail"] == "office_review_task_approval_exists"
            await upload_required_artifacts(client, path, approval, approval_body, artifacts)
            active["id"] = owner.id
            queued = await client.post(
                f"{path}/{approval['id']}/decision",
                json={"fingerprint": approval["fingerprint"], "decision": "approve"},
            )
            assert queued.status_code == 200, queued.text

            worker_credential = await client.post(
                task_url + "/worker-credentials", json={"name": "review-gate-worker"}
            )
            headers = {"X-No7-Office-Worker": worker_credential.json()["token"]}
            lease = await client.post(task_url + "/claim", json={}, headers=headers)
            report = await client.post(
                f"{task_url}/{task.json()['id']}/complete",
                json={"lease_generation": lease.json()["lease_generation"]},
                headers=headers,
            )
            assert report.status_code == 200, report.text
            assert report.json()["state"] == "review"
            assert report.json()["completed_at"] is None
            assert (await client.get(task_url + "?state=blocked")).json()[0]["id"] == child.json()[
                "id"
            ]

            active["id"] = reviewer.id
            metadata = await client.post(
                f"{path}/{approval['id']}/review",
                json={"fingerprint": approval["fingerprint"]},
            )
            assert metadata.status_code == 200, metadata.text
            decision = await client.post(
                f"{path}/{approval['id']}/review-decision",
                json={
                    "fingerprint": approval["fingerprint"],
                    "decision": review_decision,
                    "inspected_artifacts": True,
                },
            )
            assert decision.status_code == 200, decision.text
            if review_decision == "accepted":
                completed = await client.get(task_url, params={"state": "completed"})
                assert [row["id"] for row in completed.json()] == [task.json()["id"]]
                queued_child = await client.get(task_url, params={"state": "queued"})
                assert [row["id"] for row in queued_child.json()] == [child.json()["id"]]
                async with _factory() as session:
                    actions = (await session.scalars(select(AuditLog.action))).all()
                    assert "office.task_review_accepted" in actions
                    assert "office.task_unblocked" in actions
            else:
                still_review = await client.get(task_url, params={"state": "review"})
                assert [row["id"] for row in still_review.json()] == [task.json()["id"]]
                blocked_child = await client.get(task_url, params={"state": "blocked"})
                assert [row["id"] for row in blocked_child.json()] == [child.json()["id"]]

    asyncio.run(scenario())


def test_approval_cannot_link_unreviewed_or_mismatched_office_tasks(tmp_path, monkeypatch):
    async def scenario():
        async with review_app(tmp_path, monkeypatch) as (
            client,
            active,
            _owner,
            developer,
            _reviewer,
            _factory,
            path,
            _row,
            project_id,
        ):
            task_url = f"/api/v1/projects/{project_id}/office-tasks"
            active["id"] = developer.id
            ordinary = await client.post(
                task_url,
                json=task_request(str(project_id)),
                headers={"Idempotency-Key": "ordinary-office-task-0001"},
            )
            assert ordinary.status_code == 201
            body = payload()
            body["manifest"]["office_task_id"] = ordinary.json()["id"]
            body["manifest"]["task_ref"] = ordinary.json()["id"]
            unreviewed = await client.post(path, json=body)
            assert unreviewed.status_code == 409
            assert unreviewed.json()["detail"] == "office_review_task_link_invalid"

            gated_contract = task_request(str(project_id))
            gated_contract["human_review_required"] = True
            gated = await client.post(
                task_url,
                json=gated_contract,
                headers={"Idempotency-Key": "gated-office-task-00001"},
            )
            assert gated.status_code == 201
            body["manifest"]["office_task_id"] = gated.json()["id"]
            body["manifest"]["task_ref"] = "different-task-reference"
            mismatch = await client.post(path, json=body)
            assert mismatch.status_code == 409
            assert mismatch.json()["detail"] == "office_review_task_link_invalid"

    asyncio.run(scenario())


@pytest.mark.parametrize(
    ("decision", "expected_state"),
    [("accepted", "queued"), ("changes_requested", "changes_requested")],
)
def test_independent_reviewer_decision_is_audited_immutable_and_non_executable(
    tmp_path, monkeypatch, decision, expected_state
):
    async def scenario():
        async with review_app(tmp_path, monkeypatch) as (
            client,
            active,
            _,
            _,
            reviewer,
            factory,
            path,
            row,
            _,
        ):
            active["id"] = reviewer.id
            metadata = await client.post(
                f"{path}/{row['id']}/review", json={"fingerprint": row["fingerprint"]}
            )
            assert metadata.status_code == 200
            decision_path = f"{path}/{row['id']}/review-decision"
            decision_body = {
                "fingerprint": row["fingerprint"],
                "decision": decision,
                "inspected_artifacts": True,
            }
            accepted = await client.post(decision_path, json=decision_body)
            assert accepted.status_code == 200, accepted.text
            body = accepted.json()
            assert body["state"] == expected_state
            assert body["review_decision"] == decision
            assert body["review_decided_by"] == str(reviewer.id)
            assert body["execution_enabled"] is False
            replay = await client.post(decision_path, json=decision_body)
            assert replay.status_code == 409
            assert replay.json()["detail"] == (
                "review_approval_unavailable"
                if decision == "changes_requested"
                else "approval_review_already_decided"
            )
            async with factory() as session:
                stored = await session.get(OfficeApproval, UUID(row["id"]))
                assert stored.state == expected_state
                assert stored.review_decision == decision
                assert stored.review_decided_by == reviewer.id
                actions = (await session.scalars(select(AuditLog.action))).all()
                assert actions.count("office.approval." + decision) == 1

    asyncio.run(scenario())


def test_independent_review_decision_requires_metadata_and_verified_artifacts(
    tmp_path, monkeypatch
):
    async def scenario():
        async with review_app(tmp_path, monkeypatch) as (
            client,
            active,
            _,
            _,
            reviewer,
            _,
            path,
            row,
            _,
        ):
            active["id"] = reviewer.id
            decision_path = f"{path}/{row['id']}/review-decision"
            body = {
                "fingerprint": row["fingerprint"],
                "decision": "changes_requested",
                "inspected_artifacts": True,
            }
            no_metadata = await client.post(decision_path, json=body)
            assert no_metadata.status_code == 409
            assert no_metadata.json()["detail"] == "approval_metadata_review_required"

            assert (
                await client.post(
                    f"{path}/{row['id']}/review", json={"fingerprint": row["fingerprint"]}
                )
            ).status_code == 200
            # Alter stored bytes; the reviewer decision must fail closed on digest mismatch.
            from no7_api.approvals import artifact_store

            store = artifact_store()
            project_id = UUID(path.split("/")[4])
            digest = row["manifest"]["manifest"]["patch_sha256"]
            patch_path = store.root / str(project_id) / row["id"] / "patch" / digest
            patch_path.write_bytes(b"tampered after upload")
            mismatch = await client.post(decision_path, json=body)
            assert mismatch.status_code == 409
            assert mismatch.json()["detail"] == "approval_artifact_invalid"

    asyncio.run(scenario())


def test_restart_resume_lease_fencing_and_checkpoint_order(tmp_path, monkeypatch):
    async def scenario():
        async with review_app(tmp_path, monkeypatch) as (
            _,
            _,
            _,
            _,
            reviewer,
            factory,
            _,
            row,
            project_id,
        ):
            values = args(row, project_id, reviewer)
            async with factory() as session:
                first = await claim_review(session, **values)
                await checkpoint_review(session, first, expected_cursor=0)
            async with factory() as session:
                with pytest.raises(HTTPException, match="review_checkpoint_conflict"):
                    await checkpoint_review(session, first, expected_cursor=0)
            async with factory() as session:
                with pytest.raises(HTTPException, match="review_already_leased"):
                    await claim_review(session, **values)
            later = approvals.clock() + timedelta(seconds=31)
            monkeypatch.setattr(approvals, "clock", lambda: later)
            async with factory() as session:
                second = await claim_review(session, **values)
                assert second.generation > first.generation and second.fence != first.fence
            async with factory() as session:
                with pytest.raises(HTTPException, match="review_lease_lost"):
                    await checkpoint_review(session, first, expected_cursor=1)
            async with factory() as session:
                result = await checkpoint_review(session, second, expected_cursor=1)
                assert result["complete"] and result["paths_checked"] == 2

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "mode",
    [
        "worker",
        "requester",
        "approver",
        "cancelled",
        "expired",
        "repository",
        "manifest",
        "other_project",
        "wrong_fingerprint",
    ],
)
def test_authority_and_scope_rechecked_at_checkpoint(mode, monkeypatch, tmp_path):
    async def scenario():
        async with review_app(tmp_path, monkeypatch) as (
            _,
            _,
            owner,
            developer,
            reviewer,
            factory,
            _,
            row,
            project_id,
        ):
            async with factory() as session:
                lease = await claim_review(session, **args(row, project_id, reviewer))
            async with factory() as session:
                stored = await session.get(OfficeApproval, UUID(row["id"]))
                if mode in {"worker", "requester", "approver"}:
                    actor = {"worker": reviewer, "requester": developer, "approver": owner}[mode]
                    membership = await session.scalar(
                        select(ProjectMembership).where(ProjectMembership.user_id == actor.id)
                    )
                    membership.is_active = False
                elif mode == "cancelled":
                    stored.state = "cancelled"
                elif mode == "repository":
                    project = await session.get(Project, project_id)
                    project.repository_url = "https://github.com/acme/changed"
                elif mode == "manifest":
                    scope = dict(stored.manifest)
                    scope["manifest"] = dict(scope["manifest"], base_sha="f" * 40)
                    stored.manifest = scope
                elif mode == "expired":
                    later = approvals.clock() + timedelta(minutes=16)
                    monkeypatch.setattr(approvals, "clock", lambda: later)
                await session.commit()
            if mode in {"other_project", "wrong_fingerprint"}:
                from dataclasses import replace

                lease = replace(
                    lease,
                    **(
                        {"project_id": uuid4()}
                        if mode == "other_project"
                        else {"fingerprint": "0" * 64}
                    ),
                )
            async with factory() as session:
                with pytest.raises(HTTPException):
                    await checkpoint_review(session, lease, expected_cursor=0)
            async with factory() as session:
                stored = await session.get(OfficeApproval, UUID(row["id"]))
                assert stored.review_cursor == 0 and stored.review_report is None

    asyncio.run(scenario())


def test_attempt_cap_and_role_separation(tmp_path, monkeypatch):
    async def scenario():
        async with review_app(tmp_path, monkeypatch) as (
            _,
            _,
            owner,
            _,
            reviewer,
            factory,
            _,
            row,
            project_id,
        ):
            async with factory() as session:
                with pytest.raises(HTTPException):
                    await claim_review(session, **args(row, project_id, owner))
            now = approvals.clock()
            monkeypatch.setattr(approvals, "clock", lambda: now)
            for _ in range(2):
                async with factory() as session:
                    await claim_review(session, **args(row, project_id, reviewer))
                now += timedelta(seconds=31)
            async with factory() as session:
                with pytest.raises(HTTPException, match="review_attempts_exhausted"):
                    await claim_review(session, **args(row, project_id, reviewer))
            async with factory() as session:
                stored = await session.get(OfficeApproval, UUID(row["id"]))
                assert stored.review_state == "exhausted" and stored.review_attempts == 2

    asyncio.run(scenario())


def test_review_migration_persists_checkpoint_and_guards_rollback(tmp_path):
    import importlib.util
    from pathlib import Path

    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine, text

    def load(name):
        path = Path(__file__).resolve().parents[3] / "infra/migrations/versions" / name
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    first = load("20261128_07_office_approvals.py")
    second = load("20261128_08_office_review.py")
    url = "sqlite:///" + str(tmp_path / "review.db")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE users (id CHAR(32) PRIMARY KEY)"))
        connection.execute(
            text("CREATE TABLE projects (tenant_id CHAR(32), id CHAR(32), UNIQUE(tenant_id, id))")
        )
        with Operations.context(MigrationContext.configure(connection)):
            first.upgrade()
            connection.execute(
                text(
                    "INSERT INTO office_approvals "
                    "(id,tenant_id,project_id,requested_by,idempotency_key,manifest,fingerprint,state,"
                    "created_at,expires_at) VALUES "
                    "('1','2','3','4','5','{}','hash','queued',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"
                )
            )
            second.upgrade()
            assert (
                connection.execute(text("SELECT review_state FROM office_approvals")).scalar()
                == "idle"
            )
            connection.execute(
                text(
                    "UPDATE office_approvals SET review_state='running', "
                    "review_attempts=1, review_cursor=1, review_generation=1"
                )
            )
    engine.dispose()
    reopened = create_engine(url)
    with reopened.begin() as connection:
        assert connection.execute(text("SELECT review_cursor FROM office_approvals")).scalar() == 1
        with Operations.context(MigrationContext.configure(connection)):
            with pytest.raises(RuntimeError, match="archive review records"):
                second.downgrade()
            assert (
                connection.execute(text("SELECT review_attempts FROM office_approvals")).scalar()
                == 1
            )
            connection.execute(text("DELETE FROM office_approvals"))  # disposable test data only
            second.downgrade()
            first.downgrade()
    reopened.dispose()


@pytest.mark.parametrize("mode", ["owner", "developer", "forged_worker", "pending"])
def test_review_endpoint_rejects_elevation_and_unapproved_jobs(mode, tmp_path, monkeypatch):
    async def scenario():
        async with review_app(tmp_path, monkeypatch) as (
            client,
            active,
            owner,
            developer,
            reviewer,
            factory,
            path,
            row,
            _,
        ):
            active["id"] = reviewer.id
            body = {"fingerprint": row["fingerprint"]}
            expected = 403
            if mode == "owner":
                active["id"] = owner.id
            elif mode == "developer":
                active["id"] = developer.id
            elif mode == "forged_worker":
                body["worker_id"] = str(owner.id)
                expected = 422
            else:
                active["id"] = developer.id
                row = (await client.post(path, json=payload())).json()
                active["id"] = reviewer.id
                body = {"fingerprint": row["fingerprint"]}
                expected = 409
            response = await client.post(f"{path}/{row['id']}/review", json=body)
            assert response.status_code == expected, response.text
            async with factory() as session:
                stored = await session.get(OfficeApproval, UUID(row["id"]))
                assert stored.review_attempts == 0

    asyncio.run(scenario())
