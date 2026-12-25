"""Tests for SQLite offline queue persistence and SimulatorRunner fault-injection modes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from motionnode_simulator.client import ApiResult, DeviceApiClient
from motionnode_simulator.config import FaultMode, ScenarioName, SimulatorConfig
from motionnode_simulator.queue import LocalBatchQueue
from motionnode_simulator.runner import SimulatorRunner


class FakeTransport:
    """In-memory mock for Motion-Node-API /api/device/v1/* endpoints."""

    def __init__(self, *, fail_auth: bool = False) -> None:
        self.fail_auth = fail_auth
        self.seen_batches: dict[str, dict[str, Any]] = {}
        self.upload_calls: list[dict[str, Any]] = []
        self.heartbeats: list[dict[str, Any]] = []
        self.started_sessions: list[dict[str, Any]] = []
        self.stopped_sessions: list[dict[str, Any]] = []

    def request(
        self,
        *,
        method: str,
        url: str,
        headers: dict[str, str],
        json_body: dict[str, Any] | None,
        timeout_s: float,
    ) -> ApiResult:
        assert headers.get("Authorization", "").startswith("Device ")
        if self.fail_auth:
            return ApiResult(status_code=401, error="Unauthorized")

        if method == "GET" and url.endswith("/api/device/v1/config/"):
            return ApiResult(
                status_code=200,
                body={
                    "device_serial": "MN-SIM-0001",
                    "device_model": "MN-PROTO-A",
                    "heartbeat_interval_seconds": 15,
                    "sensors": [
                        {"sensor_code": "imu", "is_enabled": True},
                        {"sensor_code": "gnss", "is_enabled": True},
                        {"sensor_code": "pressure", "is_enabled": True},
                        {"sensor_code": "temperature", "is_enabled": True},
                    ],
                },
            )

        if method == "POST" and url.endswith("/api/device/v1/heartbeat/"):
            assert json_body is not None
            self.heartbeats.append(json_body)
            return ApiResult(status_code=200, body={"is_online": True})

        if method == "POST" and url.endswith("/api/device/v1/sessions/"):
            assert json_body is not None
            self.started_sessions.append(json_body)
            return ApiResult(status_code=201, body={"id": json_body["session_id"], "state": "open"})

        if method == "POST" and url.endswith("/stop/"):
            assert json_body is not None
            self.stopped_sessions.append(json_body)
            state = "fault_closed" if json_body.get("fault_closed") else "closed"
            return ApiResult(status_code=200, body={"state": state})

        if method == "POST" and url.endswith("/api/device/v1/telemetry/batches/"):
            assert json_body is not None
            self.upload_calls.append(json_body)
            if json_body.get("schema_version") != 1:
                return ApiResult(status_code=400, error="Unsupported schema_version")
            batch_id = str(json_body["batch_id"])
            is_dup = batch_id in self.seen_batches
            self.seen_batches[batch_id] = json_body
            return ApiResult(
                status_code=200 if is_dup else 201,
                body={"batch_id": batch_id, "duplicate": is_dup},
            )

        return ApiResult(status_code=404, error="Not found")


def _make_config(fault_mode: FaultMode = FaultMode.NONE, max_batches: int = 5) -> SimulatorConfig:
    return SimulatorConfig(
        api_base_url="http://localhost:8000",
        device_serial="MN-SIM-0001",
        device_token="mnk_testkey12345678.secretvalue",
        scenario=ScenarioName.STATIONARY,
        seed=42,
        imu_rate_hz=20.0,
        gnss_rate_hz=1.0,
        env_rate_hz=1.0,
        batch_interval_s=1.0,
        heartbeat_interval_s=15.0,
        fault_mode=fault_mode,
        buffer_path=":memory:",
        max_batches=max_batches,
    )


def test_sqlite_queue_persists_across_reopen_and_rejects(tmp_path: Path) -> None:
    db_file = tmp_path / "queue.sqlite3"
    q1 = LocalBatchQueue(db_file)
    q1.enqueue({"batch_id": "b-1", "session_id": "s-1", "batch_sequence": 0, "schema_version": 1})
    q1.enqueue({"batch_id": "b-2", "session_id": "s-1", "batch_sequence": 1, "schema_version": 99})
    assert q1.pending_count() == 2
    q1.close()

    q2 = LocalBatchQueue(db_file)
    assert q2.pending_count() == 2
    assert q2.ack("b-1") is True
    assert q2.mark_rejected("b-2", "Unsupported schema") is True
    assert q2.pending_count() == 0
    assert q2.rejected_count() == 1
    q2.close()


def test_runner_network_outage_buffers_and_drains_all_batches() -> None:
    transport = FakeTransport()
    client = DeviceApiClient(base_url="http://localhost:8000", device_token="mnk_k.s", transport=transport)
    queue = LocalBatchQueue(":memory:")
    runner = SimulatorRunner(
        config=_make_config(FaultMode.NETWORK_OUTAGE, max_batches=6),
        client=client,
        queue=queue,
        sleep_fn=lambda _s: None,
    )
    summary = runner.run()
    assert summary.batches_generated == 6
    assert summary.batches_acked == 6
    assert summary.pending_remaining == 0
    assert len(transport.seen_batches) == 6
    assert transport.stopped_sessions[0]["fault_closed"] is False
    queue.close()


def test_runner_duplicate_batch_and_malformed_batch_and_device_fault() -> None:
    # Duplicate batch replay
    t_dup = FakeTransport()
    q_dup = LocalBatchQueue(":memory:")
    s_dup = SimulatorRunner(
        config=_make_config(FaultMode.DUPLICATE_BATCH, max_batches=4),
        client=DeviceApiClient(base_url="http://localhost:8000", device_token="mnk_k.s", transport=t_dup),
        queue=q_dup,
        sleep_fn=lambda _s: None,
    ).run()
    assert s_dup.batches_acked == 4
    assert s_dup.batches_duplicated == 1
    assert len(t_dup.seen_batches) == 4
    q_dup.close()

    # Malformed batch rejected into dead-letter table without blocking subsequent valid batches
    t_bad = FakeTransport()
    q_bad = LocalBatchQueue(":memory:")
    s_bad = SimulatorRunner(
        config=_make_config(FaultMode.MALFORMED_BATCH, max_batches=4),
        client=DeviceApiClient(base_url="http://localhost:8000", device_token="mnk_k.s", transport=t_bad),
        queue=q_bad,
        sleep_fn=lambda _s: None,
    ).run()
    assert s_bad.batches_rejected == 1
    assert s_bad.batches_acked == 4
    assert s_bad.pending_remaining == 0
    assert q_bad.rejected_count() == 1
    q_bad.close()

    # Device fault reports sensor_faults and closes session with fault_closed=True
    t_fault = FakeTransport()
    q_fault = LocalBatchQueue(":memory:")
    SimulatorRunner(
        config=_make_config(FaultMode.DEVICE_FAULT, max_batches=5),
        client=DeviceApiClient(base_url="http://localhost:8000", device_token="mnk_k.s", transport=t_fault),
        queue=q_fault,
        sleep_fn=lambda _s: None,
    ).run()
    assert any(
        hb["acquisition_state"] == "fault" and "IMU_TIMEOUT" in hb["sensor_faults"]
        for hb in t_fault.heartbeats
    )
    assert t_fault.stopped_sessions[0]["fault_closed"] is True
    q_fault.close()


def test_runner_halts_on_auth_failure() -> None:
    transport = FakeTransport(fail_auth=True)
    queue = LocalBatchQueue(":memory:")
    summary = SimulatorRunner(
        config=_make_config(FaultMode.NONE, max_batches=3),
        client=DeviceApiClient(
            base_url="http://localhost:8000", device_token="mnk_bad.tok", transport=transport
        ),
        queue=queue,
        sleep_fn=lambda _s: None,
    ).run()
    assert summary.auth_failed is True
    assert summary.batches_generated == 0
    queue.close()
