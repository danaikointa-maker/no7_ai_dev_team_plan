from __future__ import annotations

import importlib.util
from pathlib import Path
from uuid import UUID

import httpx
import pytest

path = Path(__file__).resolve().parents[3] / "scripts/office_task_expirer.py"
repo_root = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("no7_office_task_expirer", path)
assert spec is not None and spec.loader is not None
expirer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(expirer)

PROJECT_ID = UUID("325a8441-e575-4fb6-97e2-daa7cc60f0c2")


def client_for(handler, *, calls: list[httpx.Request] | None = None) -> httpx.Client:
    def record(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        return handler(request)

    return httpx.Client(transport=httpx.MockTransport(record))


def test_expiry_client_posts_once_to_exact_project_endpoint() -> None:
    calls: list[httpx.Request] = []
    client = client_for(
        lambda _request: httpx.Response(200, json={"expired_count": 100, "has_more": True}),
        calls=calls,
    )
    with client:
        result = expirer.expire_batch(
            client, origin="https://office.example", project_id=PROJECT_ID
        )

    assert result == {"expired_count": 100, "has_more": True}
    assert len(calls) == 1
    assert calls[0].method == "POST"
    assert calls[0].url.path.endswith(f"/projects/{PROJECT_ID}/office-tasks/expire")


@pytest.mark.parametrize(
    "origin",
    [
        "http://office.example",
        "https://user:pass@office.example",
        "https://office.example/path",
        "https://office.example?token=secret",
        "https://office.example#fragment",
        "https://office.example:0",
    ],
)
def test_origin_rejects_plain_http_and_embedded_credentials_or_paths(origin: str) -> None:
    with pytest.raises(expirer.ExpiryStopped):
        expirer.validated_origin(origin)


def test_loopback_http_requires_explicit_development_flag() -> None:
    assert (
        expirer.validated_origin("http://127.0.0.1:8000", allow_loopback_http=True)
        == "http://127.0.0.1:8000"
    )
    with pytest.raises(expirer.ExpiryStopped, match="https_required"):
        expirer.validated_origin("http://192.168.1.10:8000", allow_loopback_http=True)


@pytest.mark.parametrize(
    "payload",
    [
        {"expired_count": True, "has_more": False},
        {"expired_count": 101, "has_more": False},
        {"expired_count": -1, "has_more": False},
        {"expired_count": 0, "has_more": 1},
        [],
    ],
)
def test_expirer_refuses_invalid_batch_responses(payload) -> None:
    client = client_for(lambda _request: httpx.Response(200, json=payload))
    with client, pytest.raises(expirer.ExpiryStopped):
        expirer.expire_batch(client, origin="https://office.example", project_id=PROJECT_ID)


def test_expirer_does_not_retry_ambiguous_timeout() -> None:
    calls = 0

    def timeout(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("ambiguous after server commit")

    client = client_for(timeout)
    with client, pytest.raises(expirer.ExpiryStopped, match="transport_or_response_failure"):
        expirer.expire_batch(client, origin="https://office.example", project_id=PROJECT_ID)
    assert calls == 1


def test_expirer_rejects_non_success_status_without_retry() -> None:
    calls: list[httpx.Request] = []
    client = client_for(lambda _request: httpx.Response(401), calls=calls)
    with client, pytest.raises(expirer.ExpiryStopped, match="expiry_sweep_refused"):
        expirer.expire_batch(client, origin="https://office.example", project_id=PROJECT_ID)
    assert len(calls) == 1


def test_systemd_service_is_one_shot_and_hardened() -> None:
    unit = (repo_root / "infra/systemd/no7-office-task-expirer@.service").read_text(
        encoding="utf-8"
    )
    assert "Type=oneshot" in unit
    assert "DynamicUser=yes" in unit
    assert "EnvironmentFile=/etc/no7/office-task-expirer/%i.env" in unit
    assert "ProtectSystem=strict" in unit
    assert "ProtectHome=yes" in unit
    assert "NoNewPrivileges=yes" in unit
    assert "CapabilityBoundingSet=" in unit
    assert "office_task_expirer.py --project-id %i" in unit
    assert "ExecStartPre=" not in unit
    assert "ExecStop=" not in unit


def test_systemd_timer_is_per_project_and_has_a_fixed_bounded_cadence() -> None:
    unit = (repo_root / "infra/systemd/no7-office-task-expirer@.timer").read_text(encoding="utf-8")
    assert "OnBootSec=1min" in unit
    assert "OnUnitActiveSec=1min" in unit
    assert "AccuracySec=15s" in unit
    assert "RandomizedDelaySec=10s" in unit
    assert "Unit=no7-office-task-expirer@%i.service" in unit
    assert "Persistent=true" not in unit


def test_systemd_runbook_covers_secret_permissions_activation_and_rollback() -> None:
    runbook = (repo_root / "docs/OPERATOR_RUNBOOK.md").read_text(encoding="utf-8")
    assert "/etc/no7/office-task-expirer/<project-uuid>.env" in runbook
    assert "mode `0600`" in runbook
    assert "systemctl enable --now no7-office-task-expirer@" in runbook
    assert "stop and disable the" in runbook
    assert "revoke its" in runbook
    assert "not installed on VM100" in runbook
