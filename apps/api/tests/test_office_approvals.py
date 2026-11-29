import asyncio
from datetime import timedelta
from hashlib import sha256
from uuid import UUID, uuid4

import pytest
from no7_api import approvals
from no7_api.models import AuditLog, OfficeApproval, ProjectMembership, TenantMembership
from sqlalchemy import func, select
from test_projects import project_test_app


def payload():
    return {
        "idempotency_key": str(uuid4()),
        "manifest": {
            "task_ref": "U12.office",
            "action": "staging.deploy",
            "environment": "staging",
            "host_ref": "vm100-office-staging",
            "base_sha": "a" * 40,
            "patch_sha256": "b" * 64,
            "evidence_sha256": "c" * 64,
            "rollback_sha256": "d" * 64,
            "paths": ["docs/guide.md"],
        },
    }


def with_required_artifacts(body):
    artifacts = {
        "patch": b"diff --git a/docs/guide.md b/docs/guide.md\n+safe change\n",
        "evidence": b"Focused tests passed.\n",
        "rollback": b"Revert the reviewed patch commit.\n",
    }
    for kind, content in artifacts.items():
        body["manifest"][kind + "_sha256"] = sha256(content).hexdigest()
    return body, artifacts


async def upload_required_artifacts(client, path, row, body, artifacts):
    for kind, content in artifacts.items():
        response = await client.put(
            f"{path}/{row['id']}/artifacts/{kind}",
            content=content,
            headers={
                "X-Artifact-SHA256": body["manifest"][kind + "_sha256"],
                "Content-Type": "application/octet-stream",
            },
        )
        assert response.status_code == 200, response.text


async def setup(client, factory, user_b, tenant_id):
    created = await client.post(
        "/api/v1/projects",
        json={
            "tenant_id": str(tenant_id),
            "name": "Office",
            "repository_url": "https://github.com/acme/office",
        },
    )
    project_id = created.json()["id"]
    async with factory() as session:
        session.add(TenantMembership(tenant_id=tenant_id, user_id=user_b.id, role="member"))
        await session.flush()
        session.add(
            ProjectMembership(
                tenant_id=tenant_id,
                project_id=UUID(project_id),
                user_id=user_b.id,
                role="developer",
            )
        )
        await session.commit()
    return f"/api/v1/projects/{project_id}/approvals"


def test_request_approve_queue_replay_and_persistence(tmp_path, monkeypatch):
    async def scenario():
        async with project_test_app() as (client, active, owner, dev, factory, tenant_id):
            path = await setup(client, factory, dev, tenant_id)
            active["id"] = dev.id
            body, artifacts = with_required_artifacts(payload())
            first = await client.post(path, json=body)
            assert first.status_code == 201, first.text
            row = first.json()
            replay = await client.post(path, json=body)
            assert replay.json()["id"] == row["id"]
            body["manifest"]["base_sha"] = "e" * 40
            assert (await client.post(path, json=body)).status_code == 409
            active["id"] = owner.id
            decision = {"fingerprint": row["fingerprint"], "decision": "approve"}
            monkeypatch.setattr(
                approvals,
                "get_settings",
                lambda: type("Settings", (), {"artifact_root": str(tmp_path)})(),
            )
            incomplete = await client.post(f"{path}/{row['id']}/decision", json=decision)
            assert incomplete.status_code == 409
            assert incomplete.json()["detail"] == "approval_artifacts_incomplete"
            await upload_required_artifacts(client, path, row, body, artifacts)
            approved = await client.post(f"{path}/{row['id']}/decision", json=decision)
            assert approved.status_code == 200, approved.text
            assert approved.json()["state"] == "queued"
            assert approved.json()["execution_enabled"] is False
            assert (
                await client.post(f"{path}/{row['id']}/decision", json=decision)
            ).status_code == 409
            # Fresh SQLAlchemy session reads the durable queue; no browser/process memory involved.
            async with factory() as session:
                assert await session.scalar(select(func.count()).select_from(OfficeApproval)) == 1
                stored = await session.get(OfficeApproval, UUID(row["id"]))
                assert stored.state == "queued" and stored.decided_by == owner.id
                actions = (await session.scalars(select(AuditLog.action))).all()
                assert actions.count("office.approval.queued") == 1
            assert (await client.get(path)).json()[0]["state"] == "queued"

    asyncio.run(scenario())


def test_artifact_upload_and_read_are_manifest_bound_and_project_scoped(tmp_path, monkeypatch):
    async def scenario():
        async with project_test_app() as (client, active, owner, dev, factory, tenant_id):
            path = await setup(client, factory, dev, tenant_id)
            content = b"diff --git a/docs/guide.md b/docs/guide.md\n+safe change\n"
            body = payload()
            body["manifest"]["patch_sha256"] = sha256(content).hexdigest()
            active["id"] = dev.id
            created = await client.post(path, json=body)
            assert created.status_code == 201, created.text
            row = created.json()
            monkeypatch.setattr(
                approvals,
                "get_settings",
                lambda: type("Settings", (), {"artifact_root": str(tmp_path)})(),
            )
            artifact_path = f"{path}/{row['id']}/artifacts/patch"
            headers = {
                "X-Artifact-SHA256": body["manifest"]["patch_sha256"],
                "Content-Type": "application/octet-stream",
            }
            mismatch = await client.put(artifact_path, content=b"tampered", headers=headers)
            assert mismatch.status_code == 422
            wrong_header = await client.put(
                artifact_path,
                content=content,
                headers={
                    "X-Artifact-SHA256": "0" * 64,
                    "Content-Type": "application/octet-stream",
                },
            )
            assert wrong_header.status_code == 409
            wrong_type = await client.put(
                artifact_path,
                content=content,
                headers={**headers, "Content-Type": "text/plain"},
            )
            assert wrong_type.status_code == 415
            stored = await client.put(artifact_path, content=content, headers=headers)
            assert stored.status_code == 200, stored.text
            assert stored.json()["immutable"] is True
            assert stored.json()["sha256"] == headers["X-Artifact-SHA256"]
            repeated = await client.put(artifact_path, content=content, headers=headers)
            assert repeated.status_code == 200

            loaded = await client.get(artifact_path)
            assert loaded.status_code == 200
            assert loaded.content == content
            assert loaded.headers["x-artifact-sha256"] == headers["X-Artifact-SHA256"]
            assert loaded.headers["x-content-type-options"] == "nosniff"
            assert (await client.get(f"{path}/{row['id']}/artifacts/evidence")).status_code == 404
            assert (await client.get(f"{path}/{uuid4()}/artifacts/patch")).status_code == 404
            async with factory() as session:
                actions = (await session.scalars(select(AuditLog.action))).all()
                assert actions.count("office.artifact.stored") == 2

    asyncio.run(scenario())


def test_artifact_storage_fails_closed_when_not_configured(tmp_path, monkeypatch):
    async def scenario():
        async with project_test_app() as (client, active, owner, dev, factory, tenant_id):
            path = await setup(client, factory, dev, tenant_id)
            content = b"patch"
            body = payload()
            body["manifest"]["patch_sha256"] = sha256(content).hexdigest()
            active["id"] = dev.id
            row = (await client.post(path, json=body)).json()
            monkeypatch.setattr(
                approvals, "get_settings", lambda: type("Settings", (), {"artifact_root": None})()
            )
            response = await client.put(
                f"{path}/{row['id']}/artifacts/patch",
                content=content,
                headers={
                    "X-Artifact-SHA256": body["manifest"]["patch_sha256"],
                    "Content-Type": "application/octet-stream",
                },
            )
            assert response.status_code == 503
            assert response.json()["detail"] == "artifact_storage_not_configured"

    asyncio.run(scenario())


def test_approval_refuses_a_corrupted_manifest_artifact(tmp_path, monkeypatch):
    async def scenario():
        async with project_test_app() as (client, active, owner, dev, factory, tenant_id):
            path = await setup(client, factory, dev, tenant_id)
            body, artifacts = with_required_artifacts(payload())
            active["id"] = dev.id
            row = (await client.post(path, json=body)).json()
            monkeypatch.setattr(
                approvals,
                "get_settings",
                lambda: type("Settings", (), {"artifact_root": str(tmp_path)})(),
            )
            await upload_required_artifacts(client, path, row, body, artifacts)
            project_id = path.split("/")[4]
            stored_patch = (
                tmp_path / project_id / row["id"] / "patch" / body["manifest"]["patch_sha256"]
            )
            stored_patch.write_bytes(b"changed after upload")

            active["id"] = owner.id
            response = await client.post(
                f"{path}/{row['id']}/decision",
                json={"fingerprint": row["fingerprint"], "decision": "approve"},
            )
            assert response.status_code == 409
            assert response.json()["detail"] == "approval_artifact_invalid"
            async with factory() as session:
                stored = await session.get(OfficeApproval, UUID(row["id"]))
                assert stored.state == "pending"

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "mode",
    [
        "self",
        "revoked_requester",
        "expired",
        "fingerprint",
        "outsider",
        "archived",
        "revoked_approver",
        "rejected",
    ],
)
def test_approval_failure_boundaries(mode, monkeypatch):
    async def scenario():
        async with project_test_app() as (client, active, owner, dev, factory, tenant_id):
            path = await setup(client, factory, dev, tenant_id)
            active["id"] = dev.id
            row = (await client.post(path, json=payload())).json()
            active["id"] = owner.id
            decision = {"fingerprint": row["fingerprint"], "decision": "approve"}
            expected = 403
            if mode == "self":
                # Even an owner cannot approve their own request.
                active["id"] = owner.id
                row = (await client.post(path, json=payload())).json()
                decision["fingerprint"] = row["fingerprint"]
            elif mode == "revoked_requester":
                async with factory() as session:
                    member = await session.scalar(
                        select(ProjectMembership).where(ProjectMembership.user_id == dev.id)
                    )
                    member.is_active = False
                    await session.commit()
                expected = 409
            elif mode == "expired":
                now = approvals.clock() + timedelta(minutes=16)
                monkeypatch.setattr(approvals, "clock", lambda: now)
                expected = 410
            elif mode == "fingerprint":
                decision["fingerprint"] = "0" * 64
                expected = 409
            elif mode == "outsider":
                path = f"/api/v1/projects/{uuid4()}/approvals"
                expected = 404
            elif mode == "archived":
                project_path = path.removesuffix("/approvals")
                assert (
                    await client.patch(project_path + "/status", json={"status": "archived"})
                ).status_code == 200
                expected = 409
            elif mode == "revoked_approver":
                async with factory() as session:
                    member = await session.scalar(
                        select(ProjectMembership).where(ProjectMembership.user_id == owner.id)
                    )
                    member.is_active = False
                    await session.commit()
                expected = 404
            elif mode == "rejected":
                decision["decision"] = "reject"
                response = await client.post(f"{path}/{row['id']}/decision", json=decision)
                assert response.json()["state"] == "rejected"
                decision["decision"] = "approve"
                expected = 409
            response = await client.post(f"{path}/{row['id']}/decision", json=decision)
            assert response.status_code == expected, response.text
            async with factory() as session:
                assert (
                    await session.scalar(
                        select(func.count())
                        .select_from(OfficeApproval)
                        .where(OfficeApproval.state == "queued")
                    )
                    == 0
                )

    asyncio.run(scenario())


def test_cancel_queue_and_cross_project_read_isolation(tmp_path, monkeypatch):
    async def scenario():
        async with project_test_app() as (client, active, owner, dev, factory, tenant_id):
            path = await setup(client, factory, dev, tenant_id)
            active["id"] = dev.id
            body, artifacts = with_required_artifacts(payload())
            row = (await client.post(path, json=body)).json()
            active["id"] = owner.id
            monkeypatch.setattr(
                approvals,
                "get_settings",
                lambda: type("Settings", (), {"artifact_root": str(tmp_path)})(),
            )
            await upload_required_artifacts(client, path, row, body, artifacts)
            await client.post(
                f"{path}/{row['id']}/decision",
                json={"decision": "approve", "fingerprint": row["fingerprint"]},
            )
            response = await client.post(f"{path}/{row['id']}/cancel")
            assert response.json()["state"] == "cancelled"
            assert (await client.post(f"{path}/{row['id']}/cancel")).status_code == 409
            assert (await client.get(f"/api/v1/projects/{uuid4()}/approvals")).status_code == 404

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "change",
    [
        {"action": "trading.live"},
        {"environment": "production"},
        {"paths": ["../.env"]},
        {"paths": [".env"]},
        {"command": "whoami"},
        {"paths": ["docs\\x"]},
    ],
)
def test_manifest_rejects_commands_live_and_secret_paths(change):
    body = payload()["manifest"] | change
    with pytest.raises(ValueError):
        approvals.ApprovalManifest.model_validate(body)


def test_approval_migration_survives_reopen_and_refuses_nonempty_downgrade(tmp_path):
    import importlib.util
    from pathlib import Path

    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine, text

    path = (
        Path(__file__).resolve().parents[3]
        / "infra/migrations/versions/20261128_07_office_approvals.py"
    )
    spec = importlib.util.spec_from_file_location("office_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    url = "sqlite:///" + str(tmp_path / "office.db")
    engine = create_engine(url)
    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
        connection.execute(
            text(
                "INSERT INTO office_approvals "
                "(id,tenant_id,project_id,requested_by,idempotency_key,manifest,fingerprint,state,"
                "created_at,expires_at) VALUES "
                "('1','2','3','4','5','{}','hash','queued',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"
            )
        )
    engine.dispose()
    reopened = create_engine(url)
    with reopened.begin() as connection:
        assert connection.execute(text("SELECT state FROM office_approvals")).scalar() == "queued"
        with Operations.context(MigrationContext.configure(connection)):
            with pytest.raises(RuntimeError, match="archive approval records"):
                migration.downgrade()
            assert connection.execute(text("SELECT COUNT(*) FROM office_approvals")).scalar() == 1
            connection.execute(text("DELETE FROM office_approvals"))
            migration.downgrade()
    reopened.dispose()
