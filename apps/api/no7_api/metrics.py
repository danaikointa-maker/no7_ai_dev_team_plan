"""Minimal Prometheus-style counters for this service.

Deliberately dependency-free and deliberately small: a few counters whose label values come from
fixed sets, so a scrape cannot be turned into an unbounded series (no paths, no client addresses, no
user ids, no tokens). This is not a substitute for log shipping; it is the first signal that answers
"is anything failing right now?" without opening the logs.
"""

import threading
from collections import defaultdict

STATUS_CLASSES = ("1xx", "2xx", "3xx", "4xx", "5xx", "other")


def status_class(status_code: int) -> str:
    """Coarse class only: a per-status or per-route label would multiply the series."""
    bucket = f"{status_code // 100}xx"
    return bucket if bucket in STATUS_CLASSES else "other"


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _render_labels(labels: dict[str, str]) -> str:
    if not labels:
        return ""
    return ",".join(f'{key}="{_escape(value)}"' for key, value in sorted(labels.items()))


class MetricsRegistry:
    """Thread-safe counters. Values only ever come from constants in this codebase."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._requests: dict[str, int] = defaultdict(int)
        self._auth_failures: dict[str, int] = defaultdict(int)
        self._gauges: dict[str, dict[str, str]] = defaultdict(dict)
        self._gauge_values: dict[str, float] = {}

    def record_request(self, status_code: int) -> None:
        with self._lock:
            self._requests[status_class(status_code)] += 1

    def record_auth_failure(self, code: str) -> None:
        with self._lock:
            self._auth_failures[code] += 1

    def set_gauge(self, name: str, labels: dict[str, str], value: float) -> None:
        with self._lock:
            series = _render_labels(labels)
            self._gauges[name][series] = series
            self._gauge_values[f"{name}{series}"] = value

    def reset(self) -> None:
        with self._lock:
            self._requests.clear()
            self._auth_failures.clear()
            self._gauges.clear()
            self._gauge_values.clear()

    def snapshot(self) -> dict[str, dict[str, int]]:
        with self._lock:
            return {
                "requests": dict(self._requests),
                "auth_failures": dict(self._auth_failures),
            }

    def render(self) -> str:
        """Prometheus text exposition, sorted so a diff between two scrapes stays small."""
        with self._lock:
            requests = dict(self._requests)
            failures = dict(self._auth_failures)
            gauges = {name: sorted(series) for name, series in self._gauges.items()}
            values = dict(self._gauge_values)

        lines = [
            "# HELP no7_http_requests_total Requests handled, by response status class.",
            "# TYPE no7_http_requests_total counter",
        ]
        ordered = [name for name in STATUS_CLASSES if name in requests]
        ordered += sorted(name for name in requests if name not in STATUS_CLASSES)
        lines += [f'no7_http_requests_total{{class="{name}"}} {requests[name]}' for name in ordered]

        lines += [
            "# HELP no7_auth_failures_total Authn/authz refusals by reason code.",
            "# TYPE no7_auth_failures_total counter",
        ]
        lines += [
            f'no7_auth_failures_total{{code="{_escape(code)}"}} {failures[code]}'
            for code in sorted(failures)
        ]

        for name in sorted(gauges):
            lines.append(f"# TYPE {name} gauge")
            for series in gauges[name]:
                lines.append(f"{name}{{{series}}} {values[f'{name}{series}']:g}")
        return "\n".join(lines) + "\n"


metrics = MetricsRegistry()
