"""Small, bounded-cardinality Prometheus metrics for HTTP request counts and latency."""
from collections import defaultdict
from threading import Lock

_BUCKETS = (0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)
_lock = Lock()
_request_counts: dict[tuple[str, str, int], int] = defaultdict(int)
_latency_counts: dict[tuple[str, str], int] = defaultdict(int)
_latency_sums: dict[tuple[str, str], float] = defaultdict(float)
_latency_buckets: dict[tuple[str, str, float], int] = defaultdict(int)


def record_http_request(method: str, route: str, status_code: int, duration_seconds: float) -> None:
    key = (method, route, status_code)
    latency_key = (method, route)
    with _lock:
        _request_counts[key] += 1
        _latency_counts[latency_key] += 1
        _latency_sums[latency_key] += duration_seconds
        for bound in _BUCKETS:
            if duration_seconds <= bound:
                _latency_buckets[(method, route, bound)] += 1


def _label(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "")


def render_prometheus_metrics() -> str:
    with _lock:
        requests = dict(_request_counts)
        counts = dict(_latency_counts)
        sums = dict(_latency_sums)
        buckets = dict(_latency_buckets)
    lines = [
        "# HELP documind_http_requests_total Total HTTP requests handled by this process.",
        "# TYPE documind_http_requests_total counter",
    ]
    for (method, route, status), value in sorted(requests.items()):
        lines.append(f'documind_http_requests_total{{method="{_label(method)}",route="{_label(route)}",status="{status}"}} {value}')
    lines.extend([
        "# HELP documind_http_request_duration_seconds HTTP request duration in seconds.",
        "# TYPE documind_http_request_duration_seconds histogram",
    ])
    for (method, route), count in sorted(counts.items()):
        for bound in _BUCKETS:
            value = buckets.get((method, route, bound), 0)
            lines.append(f'documind_http_request_duration_seconds_bucket{{method="{_label(method)}",route="{_label(route)}",le="{bound}"}} {value}')
        lines.append(f'documind_http_request_duration_seconds_bucket{{method="{_label(method)}",route="{_label(route)}",le="+Inf"}} {count}')
        lines.append(f'documind_http_request_duration_seconds_sum{{method="{_label(method)}",route="{_label(route)}"}} {sums[(method, route)]:.6f}')
        lines.append(f'documind_http_request_duration_seconds_count{{method="{_label(method)}",route="{_label(route)}"}} {count}')
    return "\n".join(lines) + "\n"
