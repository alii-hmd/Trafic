from __future__ import annotations

import pytest

from src.evaluation.metrics import EpisodeMetrics, halted_waiting_increment


def test_rates_integrate_over_the_step() -> None:
    metrics = EpisodeMetrics(step_length_s=2.0)
    metrics.add_step(
        time_s=2.0,
        waiting_increment_s=1.5,
        co2_rate_mg_s=100.0,
        fuel_rate_mg_s=4.0,
        co_rate_mg_s=2.0,
        nox_rate_mg_s=1.0,
        halting_vehicles=3,
        vehicles_present=5,
    )
    summary = metrics.summary()

    assert summary["co2_total_mg"] == pytest.approx(200.0)
    assert summary["fuel_total_mg"] == pytest.approx(8.0)
    assert summary["co_total_mg"] == pytest.approx(4.0)
    assert summary["nox_total_mg"] == pytest.approx(2.0)
    assert summary["waiting_total_s"] == pytest.approx(1.5)
    assert summary["simulated_s"] == pytest.approx(2.0)
    assert summary["mean_halting_vehicles"] == pytest.approx(3.0)


def test_costs_cannot_be_negative() -> None:
    metrics = EpisodeMetrics(step_length_s=1.0)
    with pytest.raises(ValueError):
        metrics.add_step(1.0, -1.0, 0.0, 0.0)
    with pytest.raises(ValueError):
        metrics.add_step(1.0, 0.0, -1.0, 0.0)


def test_waiting_increment_counts_halted_vehicles_only() -> None:
    speeds = {"a": 0.0, "b": 0.1, "c": 0.2, "d": 5.0}
    increment, halted = halted_waiting_increment(speeds, step_length_s=1.0)

    assert halted == 2
    assert increment == pytest.approx(2.0)


def test_waiting_increment_scales_with_step_length() -> None:
    increment, halted = halted_waiting_increment({"a": 0.0}, step_length_s=2.5)

    assert halted == 1
    assert increment == pytest.approx(2.5)


def test_waiting_increment_rejects_negative_speed() -> None:
    with pytest.raises(ValueError):
        halted_waiting_increment({"a": -1.0}, step_length_s=1.0)


def test_arrivals_departures_and_unfinished() -> None:
    metrics = EpisodeMetrics(step_length_s=1.0)
    metrics.observe_vehicles(["a", "b"])
    metrics.observe_vehicles(["b", "c"])
    assert metrics.arrived_vehicles == 3
    assert metrics.departed_vehicles == 1
    assert metrics.unfinished_vehicles == 2

    metrics.observe_vehicles([])
    assert metrics.departed_vehicles == 3
    assert metrics.unfinished_vehicles == 0


def test_summary_means_use_arrivals_as_denominator() -> None:
    metrics = EpisodeMetrics(step_length_s=1.0)
    metrics.observe_vehicles(["a", "b"])
    metrics.add_step(1.0, waiting_increment_s=4.0, co2_rate_mg_s=0.0, fuel_rate_mg_s=0.0)
    summary = metrics.summary()

    assert summary["arrived_vehicles"] == 2
    assert summary["mean_waiting_s_per_arrival"] == pytest.approx(2.0)
