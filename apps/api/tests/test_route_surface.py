"""The API surface is pinned: adding, removing or unprotecting a route must be deliberate.

Every route in the OpenAPI schema is listed here with its method. A change shows up as a failing
test instead of a surprise in production, and this file is the one place to update for a route.
"""

import pytest
from no7_api import main
from no7_api.settings import Settings

# Pinned surface: (method, path). Sorted for a stable diff.
EXPECTED_SURFACE = [
    ("DELETE", "/api/v1/projects/{project_id}/members/{member_id}"),
    ("DELETE", "/api/v1/tenants/{tenant_id}/members/{member_id}"),
    ("GET", "/api/v1/integrations/kanbo/projects/{project_id}/events"),
    ("GET", "/api/v1/integrations/kanbo/projects/{project_id}/projection"),
    ("GET", "/api/v1/me"),
    ("GET", "/api/v1/platform/audit"),
    ("GET", "/api/v1/platform/tenants"),
    ("GET", "/api/v1/projects"),
    ("GET", "/api/v1/projects/{project_id}"),
    ("GET", "/api/v1/projects/{project_id}/audit"),
    ("GET", "/api/v1/projects/{project_id}/control-events/board"),
    ("GET", "/api/v1/projects/{project_id}/control-events/runs/{run_id}/replay"),
    ("GET", "/api/v1/projects/{project_id}/control-events/runs/{run_id}/snapshot"),
    ("GET", "/api/v1/projects/{project_id}/members"),
    ("GET", "/api/v1/projects/{project_id}/tasks"),
    ("GET", "/api/v1/projects/{project_id}/tasks/{task_id}"),
    ("GET", "/api/v1/projects/{project_id}/unified-work/planner-reviews/{plan_id}"),
    ("GET", "/api/v1/projects/{project_id}/unified-work/records"),
    ("GET", "/api/v1/projects/{project_id}/unified-work/records/{record_id}"),
    ("GET", "/api/v1/projects/{project_id}/unified-work/risky-action-approvals"),
    (
        "GET",
        "/api/v1/projects/{project_id}/unified-work/risky-action-approvals/{approval_id}",
    ),
    ("GET", "/api/v1/projects/{project_id}/unified-work/runtime-tasks"),
    (
        "GET",
        "/api/v1/projects/{project_id}/unified-work/runtime-tasks/{runtime_task_record_id}",
    ),
    ("GET", "/api/v1/status"),
    ("GET", "/api/v1/tenants"),
    ("GET", "/api/v1/tenants/{tenant_id}"),
    ("GET", "/api/v1/tenants/{tenant_id}/audit"),
    ("GET", "/api/v1/tenants/{tenant_id}/members"),
    ("GET", "/api/v1/tenants/{tenant_id}/projects"),
    ("GET", "/health/live"),
    ("GET", "/health/ready"),
    ("PATCH", "/api/v1/projects/{project_id}"),
    ("PATCH", "/api/v1/projects/{project_id}/members/{member_id}"),
    ("PATCH", "/api/v1/projects/{project_id}/status"),
    ("PATCH", "/api/v1/projects/{project_id}/tasks/{task_id}"),
    ("PATCH", "/api/v1/tenants/{tenant_id}"),
    ("PATCH", "/api/v1/tenants/{tenant_id}/members/{member_id}"),
    ("PATCH", "/api/v1/tenants/{tenant_id}/status"),
    ("POST", "/api/v1/integrations/events"),
    ("POST", "/api/v1/integrations/kanbo/links"),
    ("POST", "/api/v1/projects"),
    ("POST", "/api/v1/projects/{project_id}/control-events"),
    ("POST", "/api/v1/projects/{project_id}/members"),
    ("POST", "/api/v1/projects/{project_id}/tasks"),
    ("POST", "/api/v1/projects/{project_id}/unified-work/local-advice"),
    ("POST", "/api/v1/projects/{project_id}/unified-work/records"),
    ("POST", "/api/v1/projects/{project_id}/unified-work/risky-action-approvals"),
    (
        "POST",
        "/api/v1/projects/{project_id}/unified-work/risky-action-approvals/{approval_id}/decision",
    ),
    ("POST", "/api/v1/projects/{project_id}/unified-work/runtime-tasks"),
    ("POST", "/api/v1/tenants"),
    ("POST", "/api/v1/tenants/{tenant_id}/members"),
    ("POST", "/api/v1/tenants/{tenant_id}/transfer-owner"),
]

# These are the only endpoints that may answer without a credential.
PUBLIC_PATHS = {"/health/live", "/health/ready", "/api/v1/status"}


def openapi() -> dict:
    return main.app.openapi()


def test_the_route_surface_is_exactly_the_pinned_one() -> None:
    schema = openapi()
    surface = sorted(
        (method.upper(), path)
        for path, operations in schema["paths"].items()
        for method in operations
    )
    assert surface == EXPECTED_SURFACE


def test_only_health_and_status_are_public() -> None:
    schema = openapi()
    public = {
        path
        for path, operations in schema["paths"].items()
        for operation in operations.values()
        if not operation.get("security")
    }
    assert public == PUBLIC_PATHS


def test_machine_ingest_is_documented_as_a_signed_service_boundary() -> None:
    operation = openapi()["paths"]["/api/v1/integrations/events"]["post"]
    assert operation["security"] == [{"KanboHmacSignature": []}]
    scheme = openapi()["components"]["securitySchemes"]["KanboHmacSignature"]
    assert scheme["type"] == "apiKey"
    assert scheme["in"] == "header"
    assert scheme["name"] == "x-no7-signature"


@pytest.mark.parametrize("path", ["/metrics", "/docs", "/openapi.json"])
def test_internal_and_operational_endpoints_stay_out_of_the_schema(path: str) -> None:
    assert path not in openapi()["paths"]


def test_docs_and_metrics_follow_the_same_production_defaults() -> None:
    assert main.docs_enabled(Settings(environment="development")) is True
    assert main.docs_enabled(Settings(environment="production")) is False
    assert main.docs_enabled(Settings(environment="production", expose_docs=True)) is True

    assert main.metrics_enabled(Settings(environment="development")) is True
    assert main.metrics_enabled(Settings(environment="production")) is False
    assert main.metrics_enabled(Settings(environment="production", metrics_enabled=True)) is True

    # A casing/whitespace variation must not be mistaken for a non-production environment.
    assert main.metrics_enabled(Settings(environment=" Production ")) is False
