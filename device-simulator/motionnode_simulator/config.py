"""Simulator configuration and redacted token handling."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

MAX_SAMPLES_PER_BATCH = 2000
DEFAULT_ENABLED_SENSORS = ("imu", "gnss", "pressure", "temperature")
VALID_SENSORS = frozenset({"imu", "gnss", "pressure", "temperature", "humidity"})


class ScenarioName(StrEnum):
    STATIONARY = "stationary"
    SLOW_ROTATION = "slow_rotation"
    VIBRATING_MACHINE = "vibrating_machine"
    SHOCK_TRANSIENT = "shock_transient"
    GNSS_MOVEMENT = "gnss_movement"


class FaultMode(StrEnum):
    NONE = "none"
    NETWORK_OUTAGE = "network_outage"
    DUPLICATE_BATCH = "duplicate_batch"
    MALFORMED_BATCH = "malformed_batch"
    DEVICE_FAULT = "device_fault"


def redact_token(token: str) -> str:
    """Return a log-safe representation of a per-device credential token."""
    if not token:
        return "<unset>"
    if "." in token:
        key_id = token.split(".", 1)[0]
        return f"{key_id}.***"
    return "***"


def parse_enabled_sensors(raw: str) -> tuple[str, ...]:
    """Parse a comma-separated list of sensor codes preserving order."""
    items = [part.strip().lower() for part in raw.split(",") if part.strip()]
    deduped: list[str] = []
    for item in items:
        if item not in VALID_SENSORS:
            valid = ", ".join(sorted(VALID_SENSORS))
            raise ValueError(f"Unknown sensor '{item}'. Valid sensors: {valid}.")
        if item not in deduped:
            deduped.append(item)
    if not deduped:
        raise ValueError("At least one enabled sensor must be specified.")
    return tuple(deduped)


@dataclass(frozen=True)
class SimulatorConfig:
    """Validated runtime configuration for a simulated MotionNode unit."""

    api_base_url: str
    device_serial: str
    device_token: str = field(repr=False)
    scenario: ScenarioName = ScenarioName.STATIONARY
    seed: int = 42
    imu_rate_hz: float = 200.0
    gnss_rate_hz: float = 1.0
    env_rate_hz: float = 1.0
    batch_interval_s: float = 1.0
    heartbeat_interval_s: float = 15.0
    fault_mode: FaultMode = FaultMode.NONE
    enabled_sensors: tuple[str, ...] = DEFAULT_ENABLED_SENSORS
    buffer_path: str = "./sim_queue.sqlite3"
    duration_s: float | None = None
    max_batches: int | None = None
    timeout_s: float = 10.0
    discover_config: bool = True
    firmware_version: str = "sim-0.1.0"
    include_utc: bool = True

    def __post_init__(self) -> None:
        if not self.api_base_url.strip():
            raise ValueError("api_base_url must not be empty.")
        if not self.device_serial.strip():
            raise ValueError("device_serial must not be empty.")
        if self.imu_rate_hz <= 0:
            raise ValueError("imu_rate_hz must be > 0.")
        if self.gnss_rate_hz < 0:
            raise ValueError("gnss_rate_hz must be >= 0.")
        if self.env_rate_hz < 0:
            raise ValueError("env_rate_hz must be >= 0.")
        if self.batch_interval_s <= 0:
            raise ValueError("batch_interval_s must be > 0.")
        if self.heartbeat_interval_s <= 0:
            raise ValueError("heartbeat_interval_s must be > 0.")
        if self.timeout_s <= 0:
            raise ValueError("timeout_s must be > 0.")
        if self.duration_s is not None and self.duration_s <= 0:
            raise ValueError("duration_s must be > 0.")
        if self.max_batches is not None and self.max_batches <= 0:
            raise ValueError("max_batches must be > 0.")

        invalid_sensors = [s for s in self.enabled_sensors if s not in VALID_SENSORS]
        if invalid_sensors:
            raise ValueError(f"Unsupported sensors in enabled_sensors: {invalid_sensors}.")
        if not self.enabled_sensors:
            raise ValueError("enabled_sensors must not be empty.")

        estimated_samples = self.estimated_samples_per_batch()
        if estimated_samples > MAX_SAMPLES_PER_BATCH:
            raise ValueError(
                f"Estimated samples per batch ({estimated_samples}) exceeds "
                f"API limit ({MAX_SAMPLES_PER_BATCH}). Lower rates or batch_interval_s."
            )

    def estimated_samples_per_batch(self) -> int:
        total = 0
        if "imu" in self.enabled_sensors:
            total += max(1, int(round(self.imu_rate_hz * self.batch_interval_s)))
        if "gnss" in self.enabled_sensors and self.gnss_rate_hz > 0:
            total += max(1, int(round(self.gnss_rate_hz * self.batch_interval_s)))
        if any(s in self.enabled_sensors for s in ("pressure", "temperature", "humidity")):
            if self.env_rate_hz > 0:
                total += max(1, int(round(self.env_rate_hz * self.batch_interval_s)))
        return total

    @property
    def redacted_token(self) -> str:
        return redact_token(self.device_token)

    def __repr__(self) -> str:
        return (
            f"SimulatorConfig(api_base_url={self.api_base_url!r}, "
            f"device_serial={self.device_serial!r}, "
            f"device_token={self.redacted_token!r}, "
            f"scenario={self.scenario.value!r}, "
            f"seed={self.seed!r}, "
            f"imu_rate_hz={self.imu_rate_hz!r}, "
            f"gnss_rate_hz={self.gnss_rate_hz!r}, "
            f"env_rate_hz={self.env_rate_hz!r}, "
            f"batch_interval_s={self.batch_interval_s!r}, "
            f"fault_mode={self.fault_mode.value!r}, "
            f"enabled_sensors={self.enabled_sensors!r})"
        )
