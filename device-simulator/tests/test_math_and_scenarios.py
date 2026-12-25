"""Tests for quaternion math, seeded reproducibility, and physical invariants."""

from __future__ import annotations

import math
from datetime import UTC, datetime

import pytest

from motionnode_simulator.config import ScenarioName
from motionnode_simulator.math3d import (
    quat_from_omega_dt,
    quat_normalize,
    rotate_world_to_body,
)
from motionnode_simulator.scenarios import WORLD_GRAVITY_M_S2, ScenarioEngine


def _quat_norm(q: list[float] | tuple[float, float, float, float]) -> float:
    return math.sqrt(sum(c * c for c in q))


@pytest.mark.parametrize("scenario", list(ScenarioName))
def test_seeded_determinism_across_all_scenarios(scenario: ScenarioName) -> None:
    t0 = datetime(2026, 12, 25, 12, 0, 0, tzinfo=UTC)
    eng_a = ScenarioEngine(seed=1234, scenario=scenario, imu_rate_hz=50.0, gnss_rate_hz=1.0, env_rate_hz=1.0)
    eng_b = ScenarioEngine(seed=1234, scenario=scenario, imu_rate_hz=50.0, gnss_rate_hz=1.0, env_rate_hz=1.0)
    eng_c = ScenarioEngine(seed=9999, scenario=scenario, imu_rate_hz=50.0, gnss_rate_hz=1.0, env_rate_hz=1.0)

    out_a = eng_a.generate_window(window_end_us=2_000_000, session_start_utc=t0)
    out_b = eng_b.generate_window(window_end_us=2_000_000, session_start_utc=t0)
    out_c = eng_c.generate_window(window_end_us=2_000_000, session_start_utc=t0)

    assert out_a == out_b
    assert out_a["imu"] != out_c["imu"]


def test_stationary_gravity_and_quaternion_norm() -> None:
    eng = ScenarioEngine(seed=42, scenario=ScenarioName.STATIONARY, imu_rate_hz=100.0)
    window = eng.generate_window(window_end_us=1_000_000, session_start_utc=None)
    assert len(window["imu"]) == 100
    for sample in window["imu"]:
        q = sample["quat_wxyz"]
        assert 0.999 <= _quat_norm(q) <= 1.001
        accel_norm = math.sqrt(sum(c * c for c in sample["accel_m_s2"]))
        assert 9.5 <= accel_norm <= 10.1


def test_slow_rotation_gravity_projection_matches_quaternion() -> None:
    eng = ScenarioEngine(seed=7, scenario=ScenarioName.SLOW_ROTATION, imu_rate_hz=100.0)
    window = eng.generate_window(window_end_us=3_000_000, session_start_utc=None)
    last = window["imu"][-1]
    q = tuple(last["quat_wxyz"])
    assert len(q) == 4
    expected_g = rotate_world_to_body(quat_normalize((q[0], q[1], q[2], q[3])), WORLD_GRAVITY_M_S2)
    actual_a = last["accel_m_s2"]
    for exp, act in zip(expected_g, actual_a, strict=True):
        assert abs(exp - act) < 0.25


def test_disabled_sensors_omitted_and_physical_ranges() -> None:
    eng_imu_only = ScenarioEngine(seed=1, enabled_sensors=("imu",), imu_rate_hz=20.0)
    w_imu = eng_imu_only.generate_window(window_end_us=1_000_000, session_start_utc=None)
    assert len(w_imu["imu"]) == 20
    assert w_imu["gnss"] == []
    assert w_imu["environment"] == []

    eng_default = ScenarioEngine(seed=1, imu_rate_hz=20.0, gnss_rate_hz=1.0, env_rate_hz=1.0)
    w_def = eng_default.generate_window(window_end_us=1_000_000, session_start_utc=None)
    env_sample = w_def["environment"][0]
    assert 10_000.0 <= env_sample["pressure_pa"] <= 200_000.0
    assert -80.0 <= env_sample["temperature_c"] <= 150.0
    assert "relative_humidity_pct" not in env_sample

    gnss_sample = w_def["gnss"][0]
    assert -90.0 <= gnss_sample["lat_deg"] <= 90.0
    assert -180.0 <= gnss_sample["lon_deg"] <= 180.0


def test_quat_from_omega_dt_unit_length() -> None:
    q = quat_from_omega_dt((0.2, -0.4, 0.7), 0.05)
    assert 0.999999 <= _quat_norm(q) <= 1.000001
