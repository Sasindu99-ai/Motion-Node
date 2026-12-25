"""Tests for telemetry contract v1 conformance, limits, and token redaction."""

from __future__ import annotations

import math
from typing import Any

import pytest

from motionnode_simulator.config import (
    MAX_SAMPLES_PER_BATCH,
    FaultMode,
    ScenarioName,
    SimulatorConfig,
    parse_enabled_sensors,
    redact_token,
)
from motionnode_simulator.scenarios import ScenarioEngine

FORBIDDEN_WIFI_KEYS = {"wifi_password", "wifi_ssid", "ssid", "psk", "passphrase", "wifi_credentials"}


def _contains_forbidden_key(obj: Any) -> bool:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in FORBIDDEN_WIFI_KEYS:
                return True
            if _contains_forbidden_key(v):
                return True
    elif isinstance(obj, list):
        return any(_contains_forbidden_key(item) for item in obj)
    return False


def test_token_redaction_in_config_repr() -> None:
    secret = "SuperSecretDeviceValue1234567890"
    cfg = SimulatorConfig(
        api_base_url="http://localhost:8000",
        device_serial="MN-SIM-0001",
        device_token=f"mnk_abcd1234efgh5678.{secret}",
        scenario=ScenarioName.STATIONARY,
        fault_mode=FaultMode.NONE,
    )
    rendered = repr(cfg)
    assert secret not in rendered
    assert "mnk_abcd1234efgh5678.***" in rendered
    assert redact_token("") == "<unset>"
    assert redact_token("opaque") == "***"


def test_config_rejects_oversized_batch_and_bad_sensors() -> None:
    with pytest.raises(ValueError, match="exceeds"):
        SimulatorConfig(
            api_base_url="http://localhost:8000",
            device_serial="MN-SIM-0001",
            device_token="mnk_test.secret",
            imu_rate_hz=float(MAX_SAMPLES_PER_BATCH + 100),
            batch_interval_s=1.0,
        )

    with pytest.raises(ValueError, match="Unknown sensor"):
        parse_enabled_sensors("imu,lidar")


def test_contract_v1_monotonic_sequences_finite_values_and_no_wifi_keys() -> None:
    eng = ScenarioEngine(
        seed=42,
        scenario=ScenarioName.GNSS_MOVEMENT,
        enabled_sensors=("imu", "gnss", "pressure", "temperature", "humidity"),
        imu_rate_hz=200.0,
        gnss_rate_hz=2.0,
        env_rate_hz=2.0,
    )
    samples = eng.generate_window(window_end_us=2_000_000, session_start_utc=None)
    assert not _contains_forbidden_key(samples)

    for stream_name, expected_count in (("imu", 400), ("gnss", 4), ("environment", 4)):
        items = samples[stream_name]
        assert len(items) == expected_count
        seqs = [int(item["sequence"]) for item in items]
        assert seqs == list(range(expected_count))
        for item in items:
            assert item["time_monotonic_us"] >= 0
            assert item["time_utc"] is None
            for val in item.values():
                if isinstance(val, float):
                    assert math.isfinite(val)
                elif isinstance(val, list):
                    assert all(math.isfinite(float(x)) for x in val)
