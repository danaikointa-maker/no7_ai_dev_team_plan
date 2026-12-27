"""Signed synthetic tokens through the task API, with disposable SQLite only."""

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from no7_api import auth, main
from no7_api.auth import get_current_user
from no7_api.models import AuditLog, CentralTask
from no7_api.rate_limit import FailureLimiter
from no7_api.settings import Settings
from sqlalchemy import func, select
from test_projects import project_test_app


def test_signed_identity_must_be_provisioned_and_authorized_for_task_writes(monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    settings = Settings(
        oidc_issuer="https://issuer.example.test",
        oidc_audience="no7-api",
        oidc_jwks_url="https://issuer.example.test/keys",
    )
    monkeypatch.setattr(auth, "get_settings", lambda: settings)
    monkeypatch.setattr(auth, "AUTH_FAILURE_LIMITER", FailureLimiter())
    monkeypatch.setattr(
        auth,
        "_jwks_client",
        lambda _url: SimpleNamespace(
            get_signing_key_from_jwt=lambda _token: SimpleNamespace(key=key.public_key())
        ),
    )

    def token(subject, audience="no7-api"):
        now = datetime.now(UTC)
        return jwt.encode(
            {
                "sub": subject,
                "iss": settings.oidc_issuer,
                "aud": audience,
                "iat": now,
                "exp": now + timedelta(minutes=5),
            },
            key,
            algorithm="RS256",
        )

    async def scenario():
        async with project_test_app() as (client, _, user_a, _, factory, tenant_id):
            main.app.dependency_overrides.pop(get_current_user)
            headers = {"Authorization": f"Bearer {token('issuer|a')}"}
            project = await client.post(
                "/api/v1/projects",
                json={"tenant_id": str(tenant_id), "name": "Synthetic integration"},
                headers=headers,
            )
            assert project.status_code == 201
            url = f"/api/v1/projects/{project.json()['id']}/tasks"
            created = await client.post(url, json={"title": "Synthetic task"}, headers=headers)
            assert created.status_code == 201
            assert created.json()["created_by"] == str(user_a.id)
            target = f"{url}/{created.json()['id']}"
            outsider = {"Authorization": f"Bearer {token('issuer|b')}"}
            assert (await client.get(target, headers=outsider)).status_code == 404
            assert (
                await client.patch(target, json={"title": "Denied", "version": 1}, headers=outsider)
            ).status_code == 404
            unknown = {"Authorization": f"Bearer {token('issuer|unknown')}"}
            assert (await client.get(target, headers=unknown)).status_code == 403
            wrong_audience = {"Authorization": f"Bearer {token('issuer|a', 'other-api')}"}
            assert (await client.get(target, headers=wrong_audience)).status_code == 401
            assert (await client.get(target)).status_code == 401
            async with factory() as session:
                task = (await session.scalars(select(CentralTask))).one()
                assert (task.title, task.version, task.created_by) == (
                    "Synthetic task",
                    1,
                    user_a.id,
                )
                audit = (
                    await session.scalars(select(AuditLog).where(AuditLog.action == "task.created"))
                ).one()
                assert audit.actor_user_id == user_a.id
                assert audit.resource_id == created.json()["id"]
                assert (
                    await session.scalar(
                        select(func.count())
                        .select_from(AuditLog)
                        .where(AuditLog.action == "task.updated")
                    )
                    == 0
                )

    asyncio.run(scenario())
