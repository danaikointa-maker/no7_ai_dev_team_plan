import asyncio
import importlib.util
import runpy
import sys
from pathlib import Path
from time import time

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import ASGITransport, AsyncClient


def test_preview_cli_uses_explicit_state_directory_on_loopback(tmp_path, monkeypatch):
    script = Path(__file__).resolve().parents[3] / "tools/preview/server.py"
    state = tmp_path / "managed-preview"
    monkeypatch.setenv("NO7_PREVIEW_PORT", "18082")
    monkeypatch.setattr(sys, "argv", [str(script), "--state-dir", str(state)])

    def run(app, *, host, port, access_log, proxy_headers):
        assert (host, port, access_log, proxy_headers) == ("127.0.0.1", 18082, False, False)

        async def initialize():
            async with app.router.lifespan_context(app):
                assert (state / "preview.sqlite").is_file()

        asyncio.run(initialize())

    monkeypatch.setattr("uvicorn.run", run)
    monkeypatch.setattr("os.umask", lambda _: 0o077)
    runpy.run_path(str(script), run_name="__main__")


def test_officer_preview_requires_verified_access_assertion_for_every_route(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "preview", Path(__file__).resolve().parents[3] / "tools/preview/server.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    issuer = "https://preview-test.cloudflareaccess.com"
    audience = "a" * 64
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
    jwk.update(kid="preview-test", alg="RS256", use="sig")

    def fetch(client):
        assert client.uri == issuer + "/cdn-cgi/access/certs"
        return {"keys": [jwk]}

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", fetch)
    claims = {"iss": issuer, "aud": [audience], "exp": int(time()) + 300}

    def sign(values=None, signing_key=key):
        return jwt.encode(
            claims | (values or {}), signing_key, algorithm="RS256", headers={"kid": "preview-test"}
        )

    async def scenario():
        dist = tmp_path / "dist"
        (dist / "assets").mkdir(parents=True)
        (dist / "index.html").write_text('<script src="/assets/dashboard.js"></script>')
        (dist / "assets/dashboard.js").write_text("console.log('dashboard')")
        app = module.create_preview(
            tmp_path / "data", dashboard_dist=dist, access=module.PreviewAccess(issuer, audience)
        )
        base = "http://officer.youridea168.com"
        auth = {"Cf-Access-Jwt-Assertion": sign()}
        async with app.router.lifespan_context(app):
            async with AsyncClient(transport=ASGITransport(app=app), base_url=base) as c:
                for path in (
                    "/",
                    "/preview",
                    "/dashboard",
                    "/assets/dashboard.js",
                    "/api/v1/status",
                ):
                    assert (await c.get(path)).status_code == 403
                    result = await c.get(path, headers=auth)
                    assert result.status_code == 200
                    assert result.headers["cache-control"] == "no-store"
                for path in ("/projects", "/board", "/office", "/agents", "/chat", "/settings"):
                    assert (await c.get(path, headers=auth)).status_code == 404
                for token in (
                    "not-a-jwt",
                    jwt.encode(
                        {"iss": issuer, "aud": [audience]},
                        key,
                        algorithm="RS256",
                        headers={"kid": "preview-test"},
                    ),
                    sign({"iss": "https://wrong.cloudflareaccess.com"}),
                    sign({"aud": ["wrong"]}),
                    sign({"exp": int(time()) - 60}),
                    sign(signing_key=other_key),
                    jwt.encode(
                        claims, "x" * 32, algorithm="HS256", headers={"kid": "preview-test"}
                    ),
                ):
                    assert (
                        await c.get("/preview", headers={"Cf-Access-Jwt-Assertion": token})
                    ).status_code == 403
                assert (
                    await c.get("/preview", headers={"X-Forwarded-Host": "localhost"})
                ).status_code == 403
                assert (
                    await c.get("/preview", headers=auth | {"Origin": "https://other.invalid"})
                ).status_code == 403
                assert (
                    await c.get("/preview", headers=auth | {"Host": "other.invalid"})
                ).status_code == 403
                assert (
                    await c.get("/preview", headers={"Host": "127.0.0.1:8082"})
                ).status_code == 200
                assert (
                    await c.get("/preview", headers=auth | {"Host": "127.0.0.1:8082"})
                ).status_code == 403
                assert (await c.get("/preview", headers=list(auth.items()) * 2)).status_code == 403
                assert (await c.get("/api/v1/me", headers=auth)).status_code == 401
                assert (
                    await c.get(
                        "/api/v1/me", headers=auth | {"Authorization": f"Bearer {app.state.token}"}
                    )
                ).status_code == 200
            async with AsyncClient(
                transport=ASGITransport(app=app, client=("192.0.2.1", 1234)), base_url=base
            ) as c:
                assert (
                    await c.get("/preview", headers=auth | {"X-Forwarded-For": "127.0.0.1"})
                ).status_code == 403

            def offline(client):
                raise jwt.PyJWKClientConnectionError("JWKS unavailable")

            monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", offline)
            cold = module.create_preview(
                tmp_path / "cold", access=module.PreviewAccess(issuer, audience)
            )
            async with AsyncClient(transport=ASGITransport(app=cold), base_url=base) as c:
                assert (await c.get("/preview", headers=auth)).status_code == 403

    asyncio.run(scenario())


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
