"""Seeded, physically coherent telemetry generators conforming to contract v1."""

from __future__ import annotations

import math
import random
from datetime import UTC, datetime, timedelta
from typing import Any

from .config import DEFAULT_ENABLED_SENSORS, ScenarioName
from .math3d import Quat, Vec3, quat_from_omega_dt, quat_multiply, quat_normalize, rotate_world_to_body

WORLD_GRAVITY_M_S2: Vec3 = (0.0, 0.0, 9.80665)
WORLD_MAG_UT: Vec3 = (38.0, -2.5, -15.0)  # Approximate field vector (uT)

# Reference coordinates: University of Peradeniya, Sri Lanka
REF_LAT_DEG = 7.2538
REF_LON_DEG = 80.5916
REF_ALT_M = 498.0
EARTH_RADIUS_M = 6_371_000.0


def _format_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _round6(value: float) -> float:
    return round(float(value), 6)


class ScenarioEngine:
    """Generates coherent, seeded IMU, GNSS, and environmental samples."""

    def __init__(
        self,
        *,
        seed: int = 42,
        scenario: ScenarioName = ScenarioName.STATIONARY,
        enabled_sensors: tuple[str, ...] = DEFAULT_ENABLED_SENSORS,
        imu_rate_hz: float = 200.0,
        gnss_rate_hz: float = 1.0,
        env_rate_hz: float = 1.0,
    ) -> None:
        self._rng = random.Random(seed)
        self.scenario = scenario
        self.enabled_sensors = enabled_sensors
        self.imu_rate_hz = imu_rate_hz
        self.gnss_rate_hz = gnss_rate_hz
        self.env_rate_hz = env_rate_hz

        self._seq: dict[str, int] = {"imu": 0, "gnss": 0, "environment": 0}
        self._next_us: dict[str, float] = {"imu": 0.0, "gnss": 0.0, "environment": 0.0}

        # Initial orientation (small deterministic tilt for stationaryrealism)
        if scenario == ScenarioName.STATIONARY:
            init_tilt = (0.015 * (self._rng.random() - 0.5), 0.015 * (self._rng.random() - 0.5), 0.0)
            self._quat: Quat = quat_from_omega_dt(init_tilt, 1.0)
        else:
            self._quat = (1.0, 0.0, 0.0, 0.0)

        self._gyro_bias: Vec3 = (
            self._rng.gauss(0.0, 0.002),
            self._rng.gauss(0.0, 0.002),
            self._rng.gauss(0.0, 0.002),
        )
        self._base_temp_c = 27.5 + self._rng.uniform(-1.0, 1.0)
        self._base_pressure_pa = 95_600.0 + self._rng.uniform(-150.0, 150.0)
        self._base_humidity_pct = 66.0 + self._rng.uniform(-4.0, 4.0)
        self._last_imu_step_us: float = 0.0

    def _next_timestamp_utc(self, base_utc: datetime | None, offset_us: int) -> str | None:
        if base_utc is None:
            return None
        return _format_utc(base_utc + timedelta(microseconds=offset_us))

    def _omega_and_linear_accel(self, t_s: float) -> tuple[Vec3, Vec3]:
        if self.scenario == ScenarioName.STATIONARY:
            return (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)

        if self.scenario == ScenarioName.SLOW_ROTATION:
            omega = (
                0.22 * math.sin(0.35 * t_s),
                0.18 * math.cos(0.27 * t_s),
                0.30,
            )
            return omega, (0.0, 0.0, 0.0)

        if self.scenario == ScenarioName.VIBRATING_MACHINE:
            f_hz = 12.0
            w = 2.0 * math.pi * f_hz
            lin_accel = (
                0.45 * math.sin(w * t_s),
                0.35 * math.cos(w * t_s),
                0.80 * math.sin(2.0 * w * t_s),
            )
            omega = (
                0.08 * math.cos(w * t_s),
                0.06 * math.sin(w * t_s),
                0.02 * math.sin(0.5 * w * t_s),
            )
            return omega, lin_accel

        if self.scenario == ScenarioName.SHOCK_TRANSIENT:
            # Repeating damped impulse every 5.0 seconds centered at t % 5 == 2.0
            phase = t_s % 5.0
            dt = phase - 2.0
            if 0.0 <= dt <= 0.35:
                envelope = math.exp(-14.0 * dt)
                osc = math.sin(2.0 * math.pi * 18.0 * dt)
                lin_accel = (4.5 * envelope * osc, 1.8 * envelope * osc, 11.0 * envelope * osc)
                omega = (0.35 * envelope * osc, -0.25 * envelope * osc, 0.1 * envelope * osc)
                return omega, lin_accel
            return (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)

        # GNSS_MOVEMENT: closed-loop circular path at ~3.0 m/s
        radius_m = 45.0
        angular_rate = 3.0 / radius_m
        omega = (0.0, 0.0, angular_rate)
        centripetal = radius_m * angular_rate * angular_rate
        lin_accel = (0.0, centripetal, 0.0)
        return omega, lin_accel

    def _make_imu_sample(self, mono_us: int, base_utc: datetime | None) -> dict[str, Any]:
        t_s = mono_us / 1_000_000.0
        dt_s = (mono_us - self._last_imu_step_us) / 1_000_000.0 if mono_us > self._last_imu_step_us else 0.0
        self._last_imu_step_us = float(mono_us)

        omega, lin_accel = self._omega_and_linear_accel(t_s)
        if dt_s > 0.0:
            dq = quat_from_omega_dt(omega, dt_s)
            self._quat = quat_normalize(quat_multiply(self._quat, dq))

        gravity_body = rotate_world_to_body(self._quat, WORLD_GRAVITY_M_S2)
        mag_body = rotate_world_to_body(self._quat, WORLD_MAG_UT)

        accel = [
            _round6(gravity_body[0] + lin_accel[0] + self._rng.gauss(0.0, 0.015)),
            _round6(gravity_body[1] + lin_accel[1] + self._rng.gauss(0.0, 0.015)),
            _round6(gravity_body[2] + lin_accel[2] + self._rng.gauss(0.0, 0.015)),
        ]
        gyro = [
            _round6(omega[0] + self._gyro_bias[0] + self._rng.gauss(0.0, 0.003)),
            _round6(omega[1] + self._gyro_bias[1] + self._rng.gauss(0.0, 0.003)),
            _round6(omega[2] + self._gyro_bias[2] + self._rng.gauss(0.0, 0.003)),
        ]
        mag = [
            _round6(mag_body[0] + self._rng.gauss(0.0, 0.25)),
            _round6(mag_body[1] + self._rng.gauss(0.0, 0.25)),
            _round6(mag_body[2] + self._rng.gauss(0.0, 0.25)),
        ]
        quat = [_round6(c) for c in self._quat]

        seq = self._seq["imu"]
        self._seq["imu"] = seq + 1
        return {
            "sequence": seq,
            "time_monotonic_us": mono_us,
            "time_utc": self._next_timestamp_utc(base_utc, mono_us),
            "accel_m_s2": accel,
            "gyro_rad_s": gyro,
            "mag_uT": mag,
            "quat_wxyz": quat,
        }

    def _make_gnss_sample(self, mono_us: int, base_utc: datetime | None) -> dict[str, Any]:
        t_s = mono_us / 1_000_000.0
        if self.scenario == ScenarioName.GNSS_MOVEMENT:
            radius_m = 45.0
            angular_rate = 3.0 / radius_m
            angle = angular_rate * t_s
            north_m = radius_m * math.sin(angle)
            east_m = radius_m * (1.0 - math.cos(angle))
            speed_m_s = 3.0 + self._rng.gauss(0.0, 0.08)
            alt_m = REF_ALT_M + 1.5 * math.sin(0.5 * angle)
        else:
            north_m = self._rng.gauss(0.0, 0.4)
            east_m = self._rng.gauss(0.0, 0.4)
            speed_m_s = max(0.0, abs(self._rng.gauss(0.0, 0.03)))
            alt_m = REF_ALT_M + self._rng.gauss(0.0, 0.25)

        lat_deg = REF_LAT_DEG + (north_m / EARTH_RADIUS_M) * (180.0 / math.pi)
        cos_lat = math.cos(math.radians(REF_LAT_DEG))
        lon_deg = REF_LON_DEG + (east_m / (EARTH_RADIUS_M * cos_lat)) * (180.0 / math.pi)

        seq = self._seq["gnss"]
        self._seq["gnss"] = seq + 1
        return {
            "sequence": seq,
            "time_monotonic_us": mono_us,
            "time_utc": self._next_timestamp_utc(base_utc, mono_us),
            "lat_deg": _round6(lat_deg),
            "lon_deg": _round6(lon_deg),
            "alt_m": round(alt_m, 2),
            "speed_m_s": round(max(0.0, speed_m_s), 3),
            "fix_quality": 3,
            "satellites": 10 + (seq % 3),
            "hdop": round(0.9 + abs(self._rng.gauss(0.0, 0.05)), 2),
        }

    def _make_env_sample(self, mono_us: int, base_utc: datetime | None) -> dict[str, Any]:
        t_s = mono_us / 1_000_000.0
        seq = self._seq["environment"]
        self._seq["environment"] = seq + 1

        sample: dict[str, Any] = {
            "sequence": seq,
            "time_monotonic_us": mono_us,
            "time_utc": self._next_timestamp_utc(base_utc, mono_us),
        }
        if "pressure" in self.enabled_sensors:
            pressure = self._base_pressure_pa + 18.0 * math.sin(0.02 * t_s) + self._rng.gauss(0.0, 3.0)
            sample["pressure_pa"] = round(min(200_000.0, max(10_000.0, pressure)), 2)
        if "temperature" in self.enabled_sensors:
            temp = self._base_temp_c + 0.4 * math.sin(0.01 * t_s) + self._rng.gauss(0.0, 0.05)
            sample["temperature_c"] = round(min(150.0, max(-80.0, temp)), 3)
        if "humidity" in self.enabled_sensors:
            hum = self._base_humidity_pct + 1.2 * math.cos(0.015 * t_s) + self._rng.gauss(0.0, 0.15)
            sample["relative_humidity_pct"] = round(min(100.0, max(0.0, hum)), 2)
        return sample

    def generate_window(
        self,
        *,
        window_end_us: int,
        session_start_utc: datetime | None,
    ) -> dict[str, list[dict[str, Any]]]:
        """Generate all samples due strictly before window_end_us."""
        imu_samples: list[dict[str, Any]] = []
        gnss_samples: list[dict[str, Any]] = []
        env_samples: list[dict[str, Any]] = []

        if "imu" in self.enabled_sensors and self.imu_rate_hz > 0:
            step_us = 1_000_000.0 / self.imu_rate_hz
            while self._next_us["imu"] < window_end_us - 1e-6:
                mono_us = int(round(self._next_us["imu"]))
                imu_samples.append(self._make_imu_sample(mono_us, session_start_utc))
                self._next_us["imu"] += step_us

        if "gnss" in self.enabled_sensors and self.gnss_rate_hz > 0:
            step_us = 1_000_000.0 / self.gnss_rate_hz
            while self._next_us["gnss"] < window_end_us - 1e-6:
                mono_us = int(round(self._next_us["gnss"]))
                gnss_samples.append(self._make_gnss_sample(mono_us, session_start_utc))
                self._next_us["gnss"] += step_us

        has_env = any(s in self.enabled_sensors for s in ("pressure", "temperature", "humidity"))
        if has_env and self.env_rate_hz > 0:
            step_us = 1_000_000.0 / self.env_rate_hz
            while self._next_us["environment"] < window_end_us - 1e-6:
                mono_us = int(round(self._next_us["environment"]))
                env_samples.append(self._make_env_sample(mono_us, session_start_utc))
                self._next_us["environment"] += step_us

        return {
            "imu": imu_samples,
            "gnss": gnss_samples,
            "environment": env_samples,
        }
