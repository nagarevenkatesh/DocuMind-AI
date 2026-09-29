"""High-resolution timing utilities and statistical percentile aggregations."""

from contextlib import contextmanager
import math
import time
from typing import Dict, Generator, List, Optional


class LatencyTimer:
    """High-resolution stopwatch measuring elapsed execution time in milliseconds."""

    def __init__(self) -> None:
        self._start: Optional[float] = None
        self._end: Optional[float] = None
        self._total_start: Optional[float] = None
        self._total_end: Optional[float] = None
        self._stage_timings: Dict[str, float] = {}

    def start(self) -> "LatencyTimer":
        """Start the timer."""
        self._start = time.perf_counter()
        self._end = None
        return self

    def stop(self) -> float:
        """Stop the timer and return elapsed time in milliseconds."""
        if self._start is None:
            return 0.0
        self._end = time.perf_counter()
        return (self._end - self._start) * 1000.0

    def start_total(self) -> "LatencyTimer":
        """Start total end-to-end timer."""
        self._total_start = time.perf_counter()
        self._total_end = None
        return self

    def stop_total(self) -> float:
        """Stop total end-to-end timer and store elapsed time in milliseconds."""
        if self._total_start is None:
            return 0.0
        self._total_end = time.perf_counter()
        elapsed = (self._total_end - self._total_start) * 1000.0
        self._stage_timings["end_to_end_ms"] = elapsed
        return elapsed

    @contextmanager
    def stage(self, stage_name: str) -> Generator[None, None, None]:
        """Context manager to measure the execution time of a specific named stage."""
        start_time = time.perf_counter()
        try:
            yield
        finally:
            end_time = time.perf_counter()
            self._stage_timings[stage_name] = (end_time - start_time) * 1000.0

    def get_timings(self) -> Dict[str, float]:
        """Return all recorded stage and total timings in milliseconds."""
        timings = dict(self._stage_timings)
        if "end_to_end_ms" not in timings and self._total_start is not None:
            end = self._total_end if self._total_end is not None else time.perf_counter()
            timings["end_to_end_ms"] = (end - self._total_start) * 1000.0
        return timings

    @property
    def elapsed_ms(self) -> float:
        """Get elapsed milliseconds (stopped or ongoing)."""
        if self._start is None:
            return 0.0
        end = self._end if self._end is not None else time.perf_counter()
        return (end - self._start) * 1000.0

    def __enter__(self) -> "LatencyTimer":
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.stop()


def calculate_percentile(values: List[float], percentile: float) -> float:
    """
    Calculate the p-th percentile (e.g. 50.0 for median, 95.0 for P95) of a list of floats.
    Uses nearest-rank / linear interpolation method.
    """
    if not values:
        return 0.0
    sorted_values = sorted(values)
    k = (len(sorted_values) - 1) * (percentile / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return float(sorted_values[int(k)])
    d0 = sorted_values[int(f)] * (c - k)
    d1 = sorted_values[int(c)] * (k - f)
    return float(d0 + d1)


def compute_latency_statistics(timings: List[float]) -> Dict[str, float]:
    """
    Compute comprehensive latency metrics (mean, median, min, max, p95) from a sample of timings in ms.
    """
    if not timings:
        return {
            "mean": 0.0,
            "median": 0.0,
            "min": 0.0,
            "max": 0.0,
            "p95": 0.0,
            "sample_count": 0.0,
        }

    valid_timings = [t for t in timings if t >= 0.0]
    if not valid_timings:
        return {
            "mean": 0.0,
            "median": 0.0,
            "min": 0.0,
            "max": 0.0,
            "p95": 0.0,
            "sample_count": 0.0,
        }

    mean_val = sum(valid_timings) / len(valid_timings)
    median_val = calculate_percentile(valid_timings, 50.0)
    p95_val = calculate_percentile(valid_timings, 95.0)
    min_val = min(valid_timings)
    max_val = max(valid_timings)

    return {
        "mean": round(float(mean_val), 2),
        "median": round(float(median_val), 2),
        "min": round(float(min_val), 2),
        "max": round(float(max_val), 2),
        "p95": round(float(p95_val), 2),
        "sample_count": float(len(valid_timings)),
    }
