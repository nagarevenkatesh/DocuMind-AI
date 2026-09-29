"""Unit tests for high-resolution latency timing and percentile calculations."""

import time
import pytest
from app.evaluation.latency import (
    LatencyTimer,
    calculate_percentile,
    compute_latency_statistics,
)


def test_latency_timer_stage_measurement():
    """Verify LatencyTimer accurately measures stage latencies."""
    timer = LatencyTimer()
    timer.start_total()

    with timer.stage("retrieval_ms"):
        time.sleep(0.02)  # 20ms

    with timer.stage("generation_ms"):
        time.sleep(0.01)  # 10ms

    timer.stop_total()
    timings = timer.get_timings()

    assert "retrieval_ms" in timings
    assert "generation_ms" in timings
    assert "end_to_end_ms" in timings
    assert timings["retrieval_ms"] >= 15.0
    assert timings["generation_ms"] >= 8.0
    assert timings["end_to_end_ms"] >= timings["retrieval_ms"] + timings["generation_ms"]


def test_calculate_percentile():
    """Verify linear interpolation percentile calculation."""
    values = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0]

    p50 = calculate_percentile(values, 50)
    p90 = calculate_percentile(values, 90)
    p95 = calculate_percentile(values, 95)

    assert p50 == 55.0
    assert p90 == 91.0
    assert p95 == 95.5

    # Edge cases
    assert calculate_percentile([], 95) == 0.0
    assert calculate_percentile([42.0], 95) == 42.0


def test_compute_latency_statistics():
    """Verify aggregated statistical summary (mean, median, min, max, p95)."""
    values = [10.0, 20.0, 30.0, 40.0, 50.0]
    stats = compute_latency_statistics(values)

    assert stats["mean"] == 30.0
    assert stats["median"] == 30.0
    assert stats["min"] == 10.0
    assert stats["max"] == 50.0
    assert stats["p95"] >= 45.0
    assert stats["sample_count"] == 5.0
