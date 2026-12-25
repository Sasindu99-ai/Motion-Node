"""Deterministic simulation runner orchestrating session, batches, heartbeats, and fault modes."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from .client import DeviceApiClient, classify_upload_result
from .config import VALID_SENSORS, FaultMode, SimulatorConfig
from .queue import LocalBatchQueue
from .scenarios import ScenarioEngine

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _format_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


@dataclass(frozen=True)
class RunSummary:
    session_id: str
    batches_generated: int
    batches_acked: int
    batches_duplicated: int
    batches_rejected: int
    pending_remaining: int
    heartbeats_sent: int
    auth_failed: bool


class SimulatorRunner:
    """Runs a simulated MotionNode recording session against DeviceApiClient."""

    def __init__(
        self,
        *,
        config: SimulatorConfig,
        client: DeviceApiClient,
        queue: LocalBatchQueue,
        sleep_fn: Callable[[float], None] = time.sleep,
        utc_now_fn: Callable[[], datetime] = _utc_now,
        stop_event: threading.Event | None = None,
        session_id: str | None = None,
    ) -> None:
        self.config = config
        self.client = client
        self.queue = queue
        self._sleep = sleep_fn
        self._utc_now = utc_now_fn
        self._stop_event = stop_event if stop_event is not None else threading.Event()
        self.session_id = session_id if session_id is not None else str(uuid.uuid4())

        self._enabled_sensors = config.enabled_sensors
        self._heartbeat_interval_s = config.heartbeat_interval_s
        self._acquisition_state = "idle"
        self._sync_state = "idle"
        self._last_sync_error = ""
        self._last_upload_utc: str | None = None
        self._sensor_faults: list[str] = []
        self._battery_pct = 92.0
        self._battery_mv = 4080
        self._supply_source = "battery"
        self._rssi_dbm = -58

        self._batches_generated = 0
        self._batches_acked = 0
        self._batches_duplicated = 0
        self._batches_rejected = 0
        self._heartbeats_sent = 0
        self._auth_failed = False

    def _discover_server_config(self) -> None:
        if not self.config.discover_config:
            return
        result = self.client.get_config()
        if result.status_code in (401, 403):
            self._auth_failed = True
            logger.error(
                "Device authentication rejected during config discovery (HTTP %s).", result.status_code
            )
            return
        if result.status_code != 200 or not isinstance(result.body, dict):
            return

        interval = result.body.get("heartbeat_interval_seconds")
        if isinstance(interval, int | float) and interval > 0:
            self._heartbeat_interval_s = float(interval)

        sensors_raw = result.body.get("sensors")
        if isinstance(sensors_raw, list):
            codes: list[str] = []
            for entry in sensors_raw:
                if isinstance(entry, dict) and entry.get("is_enabled", True):
                    code = str(entry.get("sensor_code", "")).strip().lower()
                    if code in VALID_SENSORS and code not in codes:
                        codes.append(code)
            if codes:
                self._enabled_sensors = tuple(codes)

    def _send_heartbeat(self) -> None:
        pending = self.queue.pending_count()
        payload: dict[str, Any] = {
            "device_serial": self.config.device_serial,
            "firmware_version": self.config.firmware_version,
            "acquisition_state": self._acquisition_state,
            "active_session_id": self.session_id if self._acquisition_state == "recording" else None,
            "sync_state": self._sync_state,
            "queued_batches": pending,
            "oldest_queued_at": self.queue.oldest_pending_utc(),
            "last_upload_at": self._last_upload_utc,
            "last_sync_error": self._last_sync_error,
            "rssi_dbm": self._rssi_dbm,
            "battery_mv": self._battery_mv,
            "battery_pct": round(self._battery_pct, 1),
            "supply_source": self._supply_source,
            "sensor_faults": list(self._sensor_faults),
        }
        res = self.client.send_heartbeat(payload)
        if res.status_code in (401, 403):
            self._auth_failed = True
            return
        if res.status_code == 200:
            self._heartbeats_sent += 1

    def _build_batch_payload(
        self,
        *,
        batch_sequence: int,
        samples: dict[str, list[dict[str, Any]]],
        created_utc: datetime | None,
    ) -> dict[str, Any]:
        imu_items = samples.get("imu", [])
        first_seq = imu_items[0]["sequence"] if imu_items else None
        last_seq = imu_items[-1]["sequence"] if imu_items else None
        return {
            "schema_version": 1,
            "device_serial": self.config.device_serial,
            "session_id": self.session_id,
            "batch_id": str(uuid.uuid4()),
            "batch_sequence": batch_sequence,
            "first_sample_sequence": first_seq,
            "last_sample_sequence": last_seq,
            "created_at_device_utc": _format_utc(created_utc) if created_utc is not None else None,
            "samples": samples,
        }

    def _drain_queue(self, *, suppress_network: bool = False) -> None:
        if suppress_network:
            self._sync_state = "backlog" if self.queue.pending_count() > 0 else "idle"
            return

        while not self._auth_failed:
            pending_items = self.queue.peek_pending(limit=1)
            if not pending_items:
                self._sync_state = "idle"
                break
            item = pending_items[0]
            self._sync_state = "uploading"
            self.queue.record_attempt(item.batch_id)
            result = self.client.upload_batch(item.payload)
            outcome = classify_upload_result(result, item.batch_id)

            if outcome == "acked":
                self.queue.ack(item.batch_id)
                self._batches_acked += 1
                self._last_upload_utc = _format_utc(self._utc_now())
                self._last_sync_error = ""
                if isinstance(result.body, dict) and result.body.get("duplicate") is True:
                    self._batches_duplicated += 1
            elif outcome == "retry":
                self._last_sync_error = result.error or f"Transient error (HTTP {result.status_code})"
                self._sync_state = "backlog"
                break
            elif outcome == "reject":
                reason = result.error or f"Rejected (HTTP {result.status_code})"
                self.queue.mark_rejected(item.batch_id, reason)
                self._batches_rejected += 1
                self._last_sync_error = reason
                self._sync_state = "error"
            else:
                self._auth_failed = True
                self._last_sync_error = f"Auth failed (HTTP {result.status_code})"
                self._sync_state = "error"
                break

    def _max_batches(self) -> int | None:
        if self.config.max_batches is not None:
            return self.config.max_batches
        if self.config.duration_s is not None:
            return max(1, int(round(self.config.duration_s / self.config.batch_interval_s)))
        return None

    def run(self) -> RunSummary:
        self._discover_server_config()
        if self._auth_failed:
            return RunSummary(
                session_id=self.session_id,
                batches_generated=0,
                batches_acked=0,
                batches_duplicated=0,
                batches_rejected=0,
                pending_remaining=self.queue.pending_count(),
                heartbeats_sent=0,
                auth_failed=True,
            )

        session_start_utc = self._utc_now() if self.config.include_utc else None
        engine = ScenarioEngine(
            seed=self.config.seed,
            scenario=self.config.scenario,
            enabled_sensors=self._enabled_sensors,
            imu_rate_hz=self.config.imu_rate_hz,
            gnss_rate_hz=self.config.gnss_rate_hz,
            env_rate_hz=self.config.env_rate_hz,
        )

        self._acquisition_state = "recording"
        self.client.start_session(
            {
                "session_id": self.session_id,
                "device_serial": self.config.device_serial,
                "started_at_utc": _format_utc(session_start_utc) if session_start_utc is not None else None,
                "started_monotonic_us": 0,
                "title": f"Simulated {self.config.scenario.value} run (seed={self.config.seed})",
                "firmware_version": self.config.firmware_version,
                "metadata": {"simulated": True, "scenario": self.config.scenario.value},
            }
        )
        self._send_heartbeat()

        batch_interval_us = int(round(self.config.batch_interval_s * 1_000_000.0))
        max_batches = self._max_batches()
        batch_seq = 0
        elapsed_s = 0.0
        next_heartbeat_s = self._heartbeat_interval_s
        last_valid_payload: dict[str, Any] | None = None
        injected_malformed = False
        fault_triggered = False

        while not self._stop_event.is_set() and not self._auth_failed:
            if max_batches is not None and batch_seq >= max_batches:
                break

            window_end_us = (batch_seq + 1) * batch_interval_us
            samples = engine.generate_window(
                window_end_us=window_end_us,
                session_start_utc=session_start_utc,
            )
            created_utc = self._utc_now() if self.config.include_utc else None
            payload = self._build_batch_payload(
                batch_sequence=batch_seq,
                samples=samples,
                created_utc=created_utc,
            )

            # Inject malformed batch once in malformed_batch mode
            if (
                self.config.fault_mode == FaultMode.MALFORMED_BATCH
                and batch_seq == 1
                and not injected_malformed
            ):
                bad_payload = {
                    **payload,
                    "batch_id": str(uuid.uuid4()),
                    "schema_version": 99,
                }
                self.queue.enqueue(bad_payload)
                self._batches_generated += 1
                injected_malformed = True

            self.queue.enqueue(payload)
            self._batches_generated += 1
            last_valid_payload = payload

            suppress_network = self.config.fault_mode == FaultMode.NETWORK_OUTAGE and 1 <= batch_seq <= 3
            self._drain_queue(suppress_network=suppress_network)

            # Replay exact previously-acked batch once in duplicate_batch mode
            if (
                self.config.fault_mode == FaultMode.DUPLICATE_BATCH
                and batch_seq == 1
                and last_valid_payload is not None
                and not self._auth_failed
            ):
                dup_res = self.client.upload_batch(last_valid_payload)
                if classify_upload_result(dup_res, str(last_valid_payload["batch_id"])) == "acked":
                    if isinstance(dup_res.body, dict) and dup_res.body.get("duplicate") is True:
                        self._batches_duplicated += 1

            # Trigger simulated hardware fault once in device_fault mode
            if self.config.fault_mode == FaultMode.DEVICE_FAULT and batch_seq == 1 and not fault_triggered:
                self._acquisition_state = "fault"
                self._sensor_faults = ["IMU_TIMEOUT"]
                self._battery_pct = 12.0
                self._battery_mv = 3450
                fault_triggered = True
                self._send_heartbeat()
                break

            batch_seq += 1
            elapsed_s += self.config.batch_interval_s
            self._battery_pct = max(5.0, self._battery_pct - 0.01)

            if elapsed_s >= next_heartbeat_s:
                self._send_heartbeat()
                next_heartbeat_s += self._heartbeat_interval_s

            if max_batches is None or batch_seq < max_batches:
                self._sleep(self.config.batch_interval_s)

        if not self._auth_failed:
            self._drain_queue(suppress_network=False)
            stop_utc = self._utc_now() if self.config.include_utc else None
            self.client.stop_session(
                self.session_id,
                {
                    "device_serial": self.config.device_serial,
                    "stopped_at_utc": _format_utc(stop_utc) if stop_utc is not None else None,
                    "stopped_monotonic_us": batch_seq * batch_interval_us,
                    "fault_closed": fault_triggered,
                },
            )
            if not fault_triggered:
                self._acquisition_state = "idle"
            self._send_heartbeat()

        return RunSummary(
            session_id=self.session_id,
            batches_generated=self._batches_generated,
            batches_acked=self._batches_acked,
            batches_duplicated=self._batches_duplicated,
            batches_rejected=self._batches_rejected,
            pending_remaining=self.queue.pending_count(),
            heartbeats_sent=self._heartbeats_sent,
            auth_failed=self._auth_failed,
        )
