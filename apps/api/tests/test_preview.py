import asyncio
import importlib.util
import runpy
import sys
from pathlib import Path

from httpx import ASGITransport, AsyncClient


def test_preview_cli_uses_explicit_state_directory_on_loopback(tmp_path, monkeypatch):
    script = Path(__file__).resolve().parents[3] / "tools/preview/server.py"
    state = tmp_path / "managed-preview"
    monkeypatch.setenv("NO7_PREVIEW_PORT", "18082")
    monkeypatch.setattr(sys, "argv", [str(script), "--state-dir", str(state)])

    def run(app, *, host, port, access_log):
        assert (host, port, access_log) == ("127.0.0.1", 18082, False)

        async def initialize():
            async with app.router.lifespan_context(app):
                assert (state / "preview.sqlite").is_file()

        asyncio.run(initialize())

    monkeypatch.setattr("uvicorn.run", run)
    monkeypatch.setattr("os.umask", lambda _: 0o077)
    runpy.run_path(str(script), run_name="__main__")


def test_preview_requires_test_token_and_persists_canonical_tasks(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "preview", Path(__file__).resolve().parents[3] / "tools/preview/server.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    async def scenario():
        app = module.create_preview(tmp_path)
        async with app.router.lifespan_context(app):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
                url = f"/api/v1/projects/{module.PROJECT_ID}/tasks"
                assert (await c.get(url)).status_code == 401
                headers = {"Authorization": f"Bearer {app.state.token}"}
                created = await c.post(url, json={"title": " Preview task "}, headers=headers)
                assert created.status_code == 201
                task = created.json()
                target = f"{url}/{task['id']}"
                changed = await c.patch(
                    target, json={"title": "Updated", "version": 1}, headers=headers
                )
                assert changed.status_code == 200
                assert (
                    await c.patch(target, json={"title": "Stale", "version": 1}, headers=headers)
                ).status_code == 409
                assert (await c.get(url, headers=headers)).json()[0]["title"] == "Updated"
                assert (await c.get("/api/v1/status")).json()["environment"] == "synthetic-preview"
                assert (await c.get("/api/v1/platform/tenants", headers=headers)).status_code == 403
                assert (
                    await c.get("/preview", headers={"Host": "evil.invalid"})
                ).status_code == 403
                assert (await c.get("/preview")).headers["cache-control"] == "no-store"

        restarted = module.create_preview(tmp_path)
        assert restarted.state.token != app.state.token
        async with restarted.router.lifespan_context(restarted):
            async with AsyncClient(
                transport=ASGITransport(app=restarted), base_url="http://test"
            ) as c:
                assert (await c.get(url, headers=headers)).status_code == 401
                fresh = {"Authorization": f"Bearer {restarted.state.token}"}
                assert (await c.get(target, headers=fresh)).json()["title"] == "Updated"

    asyncio.run(scenario())


def test_unified_preview_serves_dashboard_deep_link_without_api_fallback(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "preview", Path(__file__).resolve().parents[3] / "tools/preview/server.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    async def scenario():
        dist = tmp_path / "dist"
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_text('<script src="/assets/dashboard.js"></script>')
        (dist / "assets/dashboard.js").write_text("console.log('dashboard')")
        app = module.create_preview(tmp_path / "data", dashboard_dist=dist)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
            for path in ("/", "/dashboard"):
                assert (await c.get(path)).text == (dist / "index.html").read_text()
            assert (await c.get("/assets/dashboard.js")).status_code == 200
            assert 'href="/dashboard"' in (await c.get("/preview")).text
            for path in ("/api/v1/unknown", "/ws/", "/events/", "/office", "/testing/live"):
                assert (await c.get(path)).status_code == 404
            assert (
                await c.get("/dashboard", headers={"Host": "outside.invalid"})
            ).status_code == 403

    asyncio.run(scenario())
