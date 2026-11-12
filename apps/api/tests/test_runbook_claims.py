"""The runbook quotes numbers and lists — keep them equal to the constants they describe.

An operator reads `docs/OPERATOR_RUNBOOK.md` during an incident, when there is no time to check
the source. If the page says four probes but the script runs five, or still promises the old limiter
numbers, the page is worse than silent. These tests compare its quotes with the code.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

from no7_api.auth import MAX_BEARER_TOKEN_LENGTH
from no7_api.main import SECURITY_HEADERS
from no7_api.metrics import DURATION_BUCKETS, STATUS_CLASSES
from no7_api.rate_limit import DEFAULT_MAX_FAILURES, DEFAULT_WINDOW_SECONDS
from no7_api.request_limits import MAX_REQUEST_BODY_BYTES

REPO_ROOT = Path(__file__).resolve().parents[3]
README_PATH = REPO_ROOT / "README.md"
RUNBOOK_PATH = REPO_ROOT / "docs" / "OPERATOR_RUNBOOK.md"
SMOKE_CHECK_PATH = REPO_ROOT / "scripts" / "smoke_check.py"
CODE = re.compile(r"`([a-z][a-z0-9]*(?:_[a-z0-9]+)*)`")
PATH_IN_BACKTICKS = re.compile(r"`(/[\w{}/.-]+)`")


def smoke_check():
    spec = importlib.util.spec_from_file_location("no7_smoke_check_runbook", SMOKE_CHECK_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def runbook() -> str:
    return RUNBOOK_PATH.read_text(encoding="utf-8")


def probes_paragraph() -> str:
    return runbook().split("`--check-fail-closed`", 1)[1].split("\n\n", 1)[0]


FIXED_PROBE_UUID = "00000000-0000-4000-8000-000000000000"


def documented_route(path: str) -> str:
    """Compare routes, not probe strings: the query and the fixed UUID are probe details."""
    return path.split("?", 1)[0].replace(FIXED_PROBE_UUID, "{tenant_id}")


def test_the_documented_probes_are_the_ones_the_smoke_check_runs() -> None:
    paragraph = probes_paragraph()
    documented = set(PATH_IN_BACKTICKS.findall(paragraph))
    probe_paths = {documented_route(path) for _, path, _ in smoke_check().FAIL_CLOSED_PROBES}

    assert documented, "the runbook no longer lists the probe routes"
    assert documented == probe_paths, (
        f"runbook lists {sorted(documented)} but the smoke check probes {sorted(probe_paths)}"
    )
    count = len(probe_paths)
    assert re.search(rf"probes (four|five|{count}) ", paragraph), f"say that {count} probes run"


def test_the_documented_refusal_codes_are_codes_the_check_accepts() -> None:
    paragraph = probes_paragraph()
    suffixes = ("_required", "_configured", "_token", "_failures", "_provisioned")
    documented = {code for code in CODE.findall(paragraph) if code.endswith(suffixes)}

    unknown = sorted(documented - smoke_check().REFUSAL_CODES)
    assert documented, "the runbook no longer names any refusal code"
    assert not unknown, f"the runbook names codes the check does not accept: {unknown}"


def test_the_documented_limiter_numbers_are_the_code_defaults() -> None:
    text = runbook()
    quoted = f"{DEFAULT_MAX_FAILURES} failures / {int(DEFAULT_WINDOW_SECONDS)} s"

    assert quoted in text, f"the runbook should quote '{quoted}'"


def test_the_documented_size_limits_are_the_code_defaults() -> None:
    text = runbook()
    body_kib = MAX_REQUEST_BODY_BYTES // 1024
    token_kib = MAX_BEARER_TOKEN_LENGTH // 1024

    assert f"{body_kib} KiB" in text, f"the runbook should quote a {body_kib} KiB body cap"
    assert f"{token_kib} KiB" in text, f"the runbook should quote a {token_kib} KiB token cap"


def test_the_runbook_names_every_security_header_the_api_sets() -> None:
    text = runbook()

    expected = [f"{name}: {value}" for name, value in SECURITY_HEADERS.items()]
    missing = [pair for pair in expected if pair not in text]
    assert not missing, f"headers missing from the runbook: {missing}"


def test_the_runbook_quotes_the_real_duration_buckets() -> None:
    text = runbook()

    for bound in DURATION_BUCKETS:
        label = f"{bound:g} s" if bound >= 1 else f"{bound * 1000:g} ms"
        assert f"`{label}`" in text, f"the runbook does not quote the {label} bucket"
    # The counts in the page are derived from the ladder, so a new bucket has to be documented.
    assert "six classes × twelve lines" in text
    assert len(STATUS_CLASSES) == 6
    assert len(DURATION_BUCKETS) + 1 == 12


def test_the_runbook_describes_the_metric_probe_it_actually_runs() -> None:
    """The page must not promise a weaker check than the script performs."""
    text = runbook()
    module = smoke_check()

    assert "one `GET /health/live` before" in text
    assert "histogram_samples=0" in text
    assert "not timing requests" in text
    # The detail keys the page quotes are produced by the script, not invented by the page.
    assert module.LATENCY_METRIC == "no7_http_request_duration_seconds"
    body = "".join(f"# TYPE {name} histogram\n" for name in module.EXPECTED_METRIC_NAMES)
    checks = module.check_metrics("http://api.test", fetch_text_url=lambda url: (200, body))
    assert "histogram_samples=0" in checks[0]["detail"]
    assert "not timing requests" in checks[0]["detail"]


def test_the_readme_names_the_metrics_the_runbook_documents() -> None:
    text = README_PATH.read_text(encoding="utf-8")

    missing = [name for name in smoke_check().EXPECTED_METRIC_NAMES if name not in text]
    assert not missing, f"metrics missing from the README: {missing}"


def test_the_metrics_the_runbook_lists_are_the_ones_scraped() -> None:
    text = runbook()

    missing = [name for name in smoke_check().EXPECTED_METRIC_NAMES if name not in text]
    assert not missing, f"metrics missing from the runbook: {missing}"
    for label in ('class="', 'code="', 'backend="'):
        assert label in text, f"the runbook does not show the {label[:-1]} label"
