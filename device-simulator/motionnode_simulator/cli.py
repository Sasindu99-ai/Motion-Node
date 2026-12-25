"""Command-line entry point for the MotionNode device simulator."""

from __future__ import annotations

import argparse
import logging
import os
import signal
import threading
from collections.abc import Sequence

from .client import DeviceApiClient
from .config import (
    DEFAULT_ENABLED_SENSORS,
    FaultMode,
    ScenarioName,
    SimulatorConfig,
    parse_enabled_sensors,
)
from .queue import LocalBatchQueue
from .runner import SimulatorRunner


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    return float(raw) if raw is not None and raw.strip() != "" else default


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    return int(raw) if raw is not None and raw.strip() != "" else default


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="motionnode-sim",
        description="MotionNode contract-compliant device simulator (v1).",
    )
    parser.add_argument(
        "--api-base-url",
        default=os.environ.get("SIM_API_BASE_URL", "http://localhost:8000"),
    )
    parser.add_argument(
        "--serial",
        default=os.environ.get("SIM_DEVICE_SERIAL", "MN-SIM-0001"),
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("SIM_DEVICE_TOKEN", ""),
        help="Per-device token (prefer SIM_DEVICE_TOKEN env var).",
    )
    parser.add_argument(
        "--scenario",
        choices=[s.value for s in ScenarioName],
        default=os.environ.get("SIM_SCENARIO", ScenarioName.STATIONARY.value),
    )
    parser.add_argument("--seed", type=int, default=_env_int("SIM_SEED", 42))
    parser.add_argument("--imu-rate-hz", type=float, default=_env_float("SIM_IMU_RATE_HZ", 200.0))
    parser.add_argument("--gnss-rate-hz", type=float, default=_env_float("SIM_GNSS_RATE_HZ", 1.0))
    parser.add_argument("--env-rate-hz", type=float, default=_env_float("SIM_ENV_RATE_HZ", 1.0))
    parser.add_argument("--batch-interval-s", type=float, default=_env_float("SIM_BATCH_INTERVAL_S", 1.0))
    parser.add_argument(
        "--heartbeat-interval-s", type=float, default=_env_float("SIM_HEARTBEAT_INTERVAL_S", 15.0)
    )
    parser.add_argument(
        "--fault-mode",
        choices=[m.value for m in FaultMode],
        default=os.environ.get("SIM_FAULT_MODE", FaultMode.NONE.value),
    )
    parser.add_argument(
        "--enabled-sensors",
        default=os.environ.get("SIM_ENABLED_SENSORS", ",".join(DEFAULT_ENABLED_SENSORS)),
    )
    parser.add_argument(
        "--buffer-path",
        default=os.environ.get("SIM_BUFFER_PATH", "./sim_queue.sqlite3"),
    )
    parser.add_argument("--duration-s", type=float, default=None)
    parser.add_argument("--max-batches", type=int, default=None)
    parser.add_argument("--no-config-discovery", action="store_true")
    parser.add_argument("--no-utc", action="store_true")
    return parser


def config_from_args(args: argparse.Namespace) -> SimulatorConfig:
    if not str(args.token).strip():
        raise ValueError("Device token is required via --token or SIM_DEVICE_TOKEN.")
    return SimulatorConfig(
        api_base_url=str(args.api_base_url),
        device_serial=str(args.serial),
        device_token=str(args.token),
        scenario=ScenarioName(str(args.scenario)),
        seed=int(args.seed),
        imu_rate_hz=float(args.imu_rate_hz),
        gnss_rate_hz=float(args.gnss_rate_hz),
        env_rate_hz=float(args.env_rate_hz),
        batch_interval_s=float(args.batch_interval_s),
        heartbeat_interval_s=float(args.heartbeat_interval_s),
        fault_mode=FaultMode(str(args.fault_mode)),
        enabled_sensors=parse_enabled_sensors(str(args.enabled_sensors)),
        buffer_path=str(args.buffer_path),
        duration_s=args.duration_s,
        max_batches=args.max_batches,
        discover_config=not bool(args.no_config_discovery),
        include_utc=not bool(args.no_utc),
    )


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logger = logging.getLogger("motionnode_simulator")
    args = build_parser().parse_args(argv)
    config = config_from_args(args)

    stop_event = threading.Event()

    def _handle_stop(signum: int, _frame: object) -> None:
        logger.info("Received signal %s; stopping simulation cleanly.", signum)
        stop_event.set()

    signal.signal(signal.SIGINT, _handle_stop)
    signal.signal(signal.SIGTERM, _handle_stop)

    logger.info("Starting simulator with %r", config)
    queue = LocalBatchQueue(config.buffer_path)
    try:
        client = DeviceApiClient(
            base_url=config.api_base_url,
            device_token=config.device_token,
            timeout_s=config.timeout_s,
        )
        runner = SimulatorRunner(
            config=config,
            client=client,
            queue=queue,
            stop_event=stop_event,
        )
        summary = runner.run()
        logger.info(
            "Simulation finished: session=%s generated=%d acked=%d duplicated=%d "
            "rejected=%d pending=%d heartbeats=%d auth_failed=%s",
            summary.session_id,
            summary.batches_generated,
            summary.batches_acked,
            summary.batches_duplicated,
            summary.batches_rejected,
            summary.pending_remaining,
            summary.heartbeats_sent,
            summary.auth_failed,
        )
        return 1 if summary.auth_failed else 0
    finally:
        queue.close()


if __name__ == "__main__":
    raise SystemExit(main())
