"""Explicit synthetic rehearsal, never imported by the production application.

Run from repository root with PYTHONPATH=apps/api .venv-linux311/bin/python
tools/preview/server.py. No environment settings, real DB or IdP are used.
"""

import os
import secrets
import tempfile
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from no7_api.auth import bearer_scheme, get_current_user
from no7_api.central_tasks import router as task_router
from no7_api.database import get_db_session
from no7_api.models import Base, Project, ProjectMembership, Tenant, TenantMembership, User
from no7_api.platform import router as platform_router
from no7_api.projects import router as project_router
from no7_api.request_context import RequestContextMiddleware
from sqlalchemy import event
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

PROJECT_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")
ROOT = Path(__file__).resolve().parents[2]


def create_preview(directory: Path) -> FastAPI:
    """Create only a private, isolated preview; token exists in process memory."""
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    engine = create_async_engine(f"sqlite+aiosqlite:///{directory / 'preview.sqlite'}")
    factory = async_sessionmaker(engine, expire_on_commit=False)
    user_id = uuid.UUID("22222222-2222-4222-8222-222222222222")
    tenant_id = uuid.UUID("33333333-3333-4333-8333-333333333333")
    token = secrets.token_urlsafe(32)

    @event.listens_for(engine.sync_engine, "connect")
    def foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    @asynccontextmanager
    async def lifespan(_app):
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
            async with factory() as session:
                if await session.get(User, user_id) is None:
                    session.add(
                        User(
                            id=user_id,
                            oidc_subject="synthetic-preview",
                            email="preview@example.invalid",
                        )
                    )
                    await session.flush()
                    session.add(Tenant(id=tenant_id, name="SYNTHETIC PREVIEW", created_by=user_id))
                    await session.flush()
                    session.add(
                        TenantMembership(tenant_id=tenant_id, user_id=user_id, role="owner")
                    )
                    session.add(
                        Project(
                            id=PROJECT_ID,
                            tenant_id=tenant_id,
                            name="SYNTHETIC — First Working Preview",
                            created_by=user_id,
                        )
                    )
                    await session.flush()
                    session.add(
                        ProjectMembership(
                            tenant_id=tenant_id,
                            project_id=PROJECT_ID,
                            user_id=user_id,
                            role="owner",
                        )
                    )
                    await session.commit()
            yield
        finally:
            await engine.dispose()

    app = FastAPI(title="No7 SYNTHETIC preview — NOT shared login", lifespan=lifespan)
    app.state.token = token
    app.add_middleware(RequestContextMiddleware)

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        # Host check also prevents DNS-rebinding against this synthetic credential endpoint.
        if request.url.hostname not in {"127.0.0.1", "localhost", "test"}:
            return HTMLResponse("Loopback preview only", status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    async def db():
        async with factory() as session:
            yield session

    async def synthetic_user(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    ):
        # Deliberately NOT OIDC or a production authentication mode.
        if credentials is None or not secrets.compare_digest(credentials.credentials, token):
            raise HTTPException(401, "synthetic_preview_token_required")
        async with factory() as session:
            return await session.get(User, user_id)

    app.dependency_overrides[get_db_session] = db
    app.dependency_overrides[get_current_user] = synthetic_user
    app.include_router(project_router)
    app.include_router(task_router)
    app.include_router(platform_router)

    @app.get("/api/v1/me")
    async def me(user: Annotated[User, Depends(get_current_user)]):
        return {"email": user.email, "global_role": user.global_role, "is_active": user.is_active}

    @app.get("/api/v1/status")
    async def status():
        return {
            "service": "No7 SYNTHETIC PREVIEW — NOT shared login",
            "version": "M0",
            "environment": "synthetic-preview",
            "identity_provider": "not_configured",
            "agent_execution": "disabled",
            "production_deployment": "disabled",
        }

    @app.get("/health/live")
    async def live():
        return {"status": "alive"}

    @app.get("/health/ready")
    async def ready():
        return {
            "status": "not_ready",
            "dependencies": {"database": "synthetic_sqlite", "oidc": "not_configured"},
        }

    @app.get("/preview", response_class=HTMLResponse)
    async def instructions():
        return (
            '<meta charset="utf-8"><title>No7 Synthetic Preview</title>'
            "<h1>No7 — SYNTHETIC PREVIEW เท่านั้น</h1>"
            "<p>ไม่ใช่ shared login/Keycloak ไม่เชื่อมฐานจริง ไม่มี worker</p>"
            "<p>คัดลอก credential ทดสอบด้านล่าง เปิด Dashboard วางใน Bearer token "
            "แล้วกด ใช้ token นี้ จากนั้นเลือก project สำหรับ Central tasks</p>"
            f'<textarea aria-label="Synthetic preview credential" readonly>{token}</textarea>'
            "<p>token เปลี่ยนเมื่อ restart; browser refresh ล้าง token ใน dashboard "
            'ข้อมูล SQLite ยังคงอยู่ใน instance นี้</p><a href="/">เปิด Dashboard</a>'
        )

    dist = ROOT / "apps/dashboard/dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="dashboard")
    return app


if __name__ == "__main__":
    os.umask(0o077)
    directory = Path(tempfile.mkdtemp(prefix="no7-m0-preview-"))
    print(f"Private synthetic data directory: {directory}", flush=True)
    uvicorn.run(create_preview(directory), host="127.0.0.1", port=8765, access_log=False)
