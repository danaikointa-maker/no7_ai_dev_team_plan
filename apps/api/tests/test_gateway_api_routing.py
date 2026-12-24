"""Offline namespace regression; this does not replace Caddy/browser acceptance."""

from __future__ import annotations

import copy
import importlib.util
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location(
    "gateway_api_routing_runtime", ROOT / "scripts" / "runtime_config.py"
)
assert SPEC is not None and SPEC.loader is not None
runtime = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = runtime
SPEC.loader.exec_module(runtime)


class GatewayApiRoutingTests(unittest.TestCase):
    def test_namespaces_and_acceptance_bindings_keep_service_boundaries(self) -> None:
        config = runtime.load_runtime_config(ROOT / "config" / "runtime.example.json")
        cases = {
            "/api/v1": "api",
            "/api/v1/": "api",
            "/api/v1/status": "api",
            "/api/v1/projects": "api",
            "/api": "kanbo",
            "/api/": "kanbo",
            "/api/auth/me": "kanbo",
            "/api/tasks": "kanbo",
            "/api/ai/plan": "kanbo",
            "/api/internal/code-runner/claim": "kanbo",
            "/api/v10/status": "kanbo",
            "/api/v1other": "kanbo",
            "/office": "lamplark",
            "/office/_next/static/app.js": "lamplark",
            "/office-other": "kanbo",
            "/": "kanbo",
            "/api-other": "kanbo",
            "/ws": "denied",
            "/ws/run": "denied",
        }
        for environment, profile in config.environments.items():
            with self.subTest(environment=environment):
                rendered = runtime.render_caddy(config, environment)
                matchers = dict(re.findall(r"^    @(\w+) path (.+)$", rendered, re.MULTILINE))
                self.assertEqual(matchers["api"], "/api/v1 /api/v1/*")
                self.assertEqual(matchers["kanbo_api"], "/api /api/*")
                handles = re.findall(
                    r"^    handle(?: @(\w+))? \{\n(.*?)^    \}",
                    rendered,
                    re.MULTILINE | re.DOTALL,
                )
                self.assertEqual(
                    [name for name, _ in handles],
                    ["api", "kanbo_api", "websocket", "office", ""],
                )
                upstreams = {
                    f"http://127.0.0.1:{profile['services'][name]['port']}": name
                    for name in ("api", "kanbo", "lamplark")
                }
                for path, expected in cases.items():
                    with self.subTest(path=path):
                        for name, body in handles:
                            patterns = matchers[name].split() if name else ["/*"]
                            if not any(
                                path.startswith(pattern[:-1])
                                if pattern.endswith("*")
                                else path == pattern
                                for pattern in patterns
                            ):
                                continue
                            proxy = re.search(r"reverse_proxy (\S+)", body)
                            actual = upstreams[proxy[1]] if proxy else "denied"
                            self.assertEqual(actual, expected)
                            if path == "/api" or path.startswith("/api/"):
                                self.assertIn('Cache-Control "no-store, private, max-age=0"', body)
                            if expected == "denied":
                                self.assertIn(
                                    'respond "WebSocket service is not configured." 404', body
                                )
                            break
                        else:
                            self.fail(f"no route for {path}")
                self.assertNotIn("handle_path", rendered)
                self.assertNotIn("rewrite ", rendered)
                self.assertIn("bind 127.0.0.1", rendered)
                self.assertIn("admin off", rendered)
                self.assertFalse(profile["external_access_enabled"])
                manifest = runtime.unified_gateway_acceptance_route_manifest(config, environment)
                self.assertEqual(
                    manifest["api_namespace_policy"],
                    {"no7": "/api/v1", "kanbo_fallback": "/api", "preserve_prefix": True},
                )
                binding = runtime.unified_gateway_acceptance_binding(config, environment)
                preparation = {
                    "preparation_state": "blocked_pending_owner_and_host_evidence",
                    "runtime_binding": binding,
                }
                self.assertEqual(
                    runtime.validate_unified_gateway_preparation_runtime_binding(
                        config, environment, preparation
                    ),
                    binding,
                )
                legacy_manifest = copy.deepcopy(manifest)
                del legacy_manifest["api_namespace_policy"]
                legacy_preparation = copy.deepcopy(preparation)
                legacy_preparation["runtime_binding"]["route_manifest_sha256"] = (
                    runtime._canonical_sha256(legacy_manifest)
                )
                with self.assertRaisesRegex(runtime.RuntimeConfigError, "route_manifest_sha256"):
                    runtime.validate_unified_gateway_preparation_runtime_binding(
                        config, environment, legacy_preparation
                    )


if __name__ == "__main__":
    unittest.main()
