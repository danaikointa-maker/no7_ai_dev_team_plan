"""Minimal Prometheus-style metrics for this service.

Deliberately dependency-free and deliberately small: two counters and one histogram whose label
values come from fixed sets, so a scrape cannot be turned into an unbounded series (no paths, no
client addresses, no user ids, no tokens). This is not a substitute for log shipping; it is the
first signal that answers "is anything failing, and is it slower than yesterday?" without opening
the logs.
"""

import threading
from collections import defaultdict

STATUS_CLASSES = ("1xx", "2xx", "3xx", "4xx", "5xx", "other")

# A fixed bucket ladder: the series count is bounded by
# len(STATUS_CLASSES) x (len(DURATION_BUCKETS) + 1), which is why the histogram carries the
# status class and nothing else.
DURATION_BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
DURATION_METRIC = "no7_http_request_duration_seconds"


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
    """Thread-safe counters and one bounded histogram; labels are constants of this module."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._requests: dict[str, int] = defaultdict(int)
        self._auth_failures: dict[str, int] = defaultdict(int)
        self._duration_buckets: dict[str, list[int]] = {}
        self._duration_sums: dict[str, float] = defaultdict(float)
        self._duration_counts: dict[str, int] = defaultdict(int)
        self._gauges: dict[str, dict[str, str]] = defaultdict(dict)
        self._gauge_values: dict[str, float] = {}

    def record_request(self, status_code: int, duration_seconds: float | None = None) -> None:
        """Count one response, and time it when the caller measured it.

        `duration_seconds` is optional so a caller that only has the status still counts: the
        histogram then has no sample for that request, which is better than a made-up duration.
        """
        name = status_class(status_code)
        with self._lock:
            self._requests[name] += 1
            if duration_seconds is None:
                return
            observed = 0.0 if duration_seconds < 0 else float(duration_seconds)
            buckets = self._duration_buckets.setdefault(name, [0] * len(DURATION_BUCKETS))
            for index, bound in enumerate(DURATION_BUCKETS):
                if observed <= bound:
                    buckets[index] += 1
            self._duration_sums[name] += observed
            self._duration_counts[name] += 1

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
            self._duration_buckets.clear()
            self._duration_sums.clear()
            self._duration_counts.clear()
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
            buckets = {name: list(counts) for name, counts in self._duration_buckets.items()}
            sums = dict(self._duration_sums)
            counts = dict(self._duration_counts)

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

        if buckets:
            lines += [
                f"# HELP {DURATION_METRIC} Request handling time in seconds, by status class.",
                f"# TYPE {DURATION_METRIC} histogram",
            ]
            for name in [value for value in STATUS_CLASSES if value in buckets] + sorted(
                value for value in buckets if value not in STATUS_CLASSES
            ):
                for bound, count in zip(DURATION_BUCKETS, buckets[name], strict=True):
                    lines.append(
                        f'{DURATION_METRIC}_bucket{{class="{name}",le="{bound:g}"}} {count}'
                    )
                # Cumulative by construction, so the +Inf bucket is the request count.
                lines.append(f'{DURATION_METRIC}_bucket{{class="{name}",le="+Inf"}} {counts[name]}')
                lines.append(f'{DURATION_METRIC}_sum{{class="{name}"}} {sums[name]:g}')
                lines.append(f'{DURATION_METRIC}_count{{class="{name}"}} {counts[name]}')

        for name in sorted(gauges):
            lines.append(f"# TYPE {name} gauge")
            for series in gauges[name]:
                lines.append(f"{name}{{{series}}} {values[f'{name}{series}']:g}")
        return "\n".join(lines) + "\n"


metrics = MetricsRegistry()
