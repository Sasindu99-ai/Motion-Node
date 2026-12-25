# Plan 004 — Docker Device Simulator (Contract-Compliant)

**Status:** Executed
**Repos:** `Motion-Node` (`feature/device-simulator`)

## 1. Objective

Build the contract-compliant Python and Docker device simulator (`device-simulator/` in `Motion-Node`) matching `docs/device/telemetry-contract.md` (v1) and `Motion-Node-API`'s `/api/device/v1/*` endpoints so end-to-end device onboarding, live dashboard charting (Plan 005), session browsing/archiving (Plan 006), and resilience testing can run reproducibly without physical ESP32 hardware.

## 2. Scope

**In scope (`Motion-Node` — `feature/device-simulator`)**
- Python 3.12 package in `device-simulator/` managed with `uv` (`pyproject.toml` + `uv.lock`), zero third-party runtime dependencies (stdlib-only runtime; `ruff`, `mypy`, `pytest`, `pytest-cov` in `dev` dependency group).
- Physically coherent, seeded (`--seed` / `SIM_SEED`) telemetry generators (`scenarios.py` + `math3d.py`):
  - `stationary`: unit quaternion with small tilt/noise, body-frame gravity & magnetic vectors rotated consistently by $\mathbf{q}^{-1}$, near-zero gyro with small bias/noise, bounded GNSS jitter around reference coordinates, smooth pressure/temperature drift.
  - `slow_rotation`: continuous angular velocity integrated via quaternion exponential map with mathematically consistent body-frame gravity & magnetometer projections.
  - `vibrating_machine`: harmonic machine vibration superimposed on gravity and subtle angular oscillation.
  - `shock_transient`: stationary baseline with a bounded damped acceleration/gyro impulse event.
  - `gnss_movement`: smooth closed-loop trajectory at realistic ground speed with heading-coupled yaw rate.
- Explicit sensor capability handling (`FR-04`):
  - Auto-discovers enabled sensors and `heartbeat_interval_seconds` from `GET /api/device/v1/config/` when online, with CLI/env override (`SIM_ENABLED_SENSORS`, defaulting to `imu,gnss,pressure,temperature` so provisional `humidity` is omitted unless enabled on the registered device).
  - Independent per-stream rates (`imu_rate_hz`, `gnss_rate_hz`, `env_rate_hz`) and configurable `batch_interval_s`.
- SQLite-backed local persistent batch queue (`queue.py`):
  - Buffers unacknowledged batches across simulated network outages or container restarts (`:memory:` or file path).
  - Removes a batch **only** upon valid `200`/`201` server acknowledgement matching `batch_id` (Contract Rule 6).
  - Quarantines permanently rejected batches (`400`/`409`/`413`) into a local `rejected` state with diagnostic error text so one bad batch does not permanently block subsequent uploads, while retrying transient failures (connection errors, timeouts, `429`, `5xx`).
- Device API client & runner (`client.py`, `runner.py`, `cli.py`):
  - Authenticates via `Authorization: Device <key_id>.<secret>` with strict token redaction in `repr()` and logs (`20-security-and-public-repos.md`).
  - Executes lifecycle: optional `/config/` fetch -> `/sessions/` start -> periodic `/heartbeat/` + `/telemetry/batches/` -> `/sessions/{id}/stop/` + queue drain on bounded duration (`--duration-s` / `--max-batches`) or `SIGINT`/`SIGTERM`.
  - Composable fault-injection modes (`--fault-mode`): `none`, `network_outage`, `duplicate_batch`, `malformed_batch`, `device_fault`.
- Containerization, workspace Compose & CI:
  - `device-simulator/Dockerfile` (`python:3.12-slim`, non-root user) and `device-simulator/.env.example`.
  - Optional `simulator` service in root `compose.yaml` under `profiles: ["simulator"]` with named queue volume.
  - Narrow overly broad `*credentials*` / `*secret*` patterns in root `Motion-Node/.gitignore` so Python source/test files are never ignored.
  - Add `sim-install`, `sim-test`, `sim-run` targets to root `Makefile` (and include simulator checks in `make verify`).
  - Extend `Motion-Node/.github/workflows/ci.yml` with a `simulator-checks` job (`ruff format --check`, `ruff check`, `mypy`, `pytest`).
  - Update `docs/development/local-setup.md` with step-by-step simulator usage.

**Out of scope** (later plans)
- Frontend live charts and device pages (Plan 005).
- ESP-IDF C firmware and QEMU targets (Plan 008+).
- Deploying the simulator in production (simulator remains strictly dev/test-only).

## 3. Issues & Branches

| No. | Issue title | Repo | Parent | Priority | Size | Branch |
|---|---|---|---|---|---|---|
| 8. | Contract-compliant Python & Docker device simulator with seeded scenarios, offline buffer, retry/duplicate replay, and CI tests | `Motion-Node` | — | Major | L | `feature/device-simulator` |

## 4. SRS Traceability

| Requirement | Satisfied by |
|---|---|
| FR-11 / FR-12 (device token auth & periodic heartbeat diagnostics) | `DeviceApiClient` (`Authorization: Device ...`) + heartbeat payload with independent acquisition/sync/queue states |
| FR-14..FR-17 (session lifecycle & batched v1 telemetry payloads) | `SimulatorRunner` session start/stop + v1 batch builder |
| FR-20 / NFR-07 (local buffering & decoupled sampling/retry on outage) | `LocalBatchQueue` (SQLite) + `network_outage` replay without sample loss |
| FR-27 / NFR-10 (contract-compliant synthetic IMU, GNSS, env simulator in Docker) | `scenarios.py`, `Dockerfile`, `compose.yaml` `simulator` profile |
| FR-32 (new — seeded reproducibility, persistent queue, fault modes, token redaction) | Seeded `random.Random`, SQLite queue, `--fault-mode`, redacted config/logging |
| NFR-06 (safe upload retries & duplicate replay) | `duplicate_batch` & `network_outage` modes + ack-gated queue deletion |
| NFR-08 (expose sensor/upload/disconnect diagnostics) | `device_fault` & `malformed_batch` reporting `sensor_faults` and `last_sync_error` |

## 5. Decisions

Recommended defaults below — confirm or adjust before execution.

| ID | Decision | Recommended default | Why |
|---|---|---|---|
| D-01 | Runtime dependencies | **Pure Python 3.12 standard library** (`math`, `random`, `sqlite3`, `urllib.request`, `uuid`, `json`, `argparse`); `uv` manages `ruff`, `mypy`, `pytest` in `dev` | Zero unnecessary runtime packages (`AGENTS.md`), fast ~45 MB `python:3.12-slim` image, and deterministic injectable transport for offline unit tests. |
| D-02 | Local offline queue store | **Stdlib `sqlite3` queue** (`:memory:` in unit tests, file on named Docker volume in Compose) | ACID-safe across simulated power loss/container restarts without external brokers; tracks `queued_batches`, `oldest_queued_at`, and permanently rejected (`400`/`409`/`413`) dead-letter rows. |
| D-03 | Transient vs permanent error handling | Retry on network error, timeout, `429`, `5xx`; move batch to local `rejected` table (recording `last_sync_error`) on `400`, `409`, `413`; halt upload loop on `401`/`403` auth failure | Mirrors desired ESP32 firmware behavior: transient outages retry idempotently, permanent payload errors do not wedge the queue forever, and revoked credentials stop hammering the server. |
| D-04 | Compose activation | **`profiles: ["simulator"]`** in root `compose.yaml` | Keeps `docker compose up -d db` zero-config before a device token exists, while enabling one-command `docker compose --profile simulator up --build` once registered. |
| D-05 | Default sampling & batch cadence | `imu=200 Hz`, `gnss=1 Hz`, `env=1 Hz`, `batch_interval=1.0 s` (~202 samples/batch, well under the 2,000-sample cap), `heartbeat_interval=15 s` | Directly exercises the preliminary 200 Hz IMU target (`NFR-12`) and 1–2s dashboard latency target (`NFR-16`). |
| D-06 | Sensor discovery | Fetch `GET /api/device/v1/config/` on startup when reachable; fall back to `SIM_ENABLED_SENSORS` (default `imu,gnss,pressure,temperature`) | Automatically matches whatever sensors were enabled on the registered `Device` in `Motion-Node-API` without sending unsupported streams. |

## 6. Preconditions

- Plan 003 merged to `Motion-Node-API` `dev` (`/api/device/v1/{config,heartbeat,sessions,telemetry/batches}/` specification frozen — confirmed).
- Remote branch `origin/feature/device-simulator` exists in `Motion-Node` from latest `dev` (`510fcac` — confirmed).

## 7. Implementation Steps (`Motion-Node` — `feature/device-simulator`)

1. **Gitignore & workspace preparation:**
   - Check out `feature/device-simulator` in `Motion-Node` root.
   - Narrow `*credentials*` / `*secret*` in root `.gitignore` to `*credentials*.json`, `*secret*.json`, `credentials.txt`, `credentials.yml`, `credentials.yaml`.

2. **Initialize `device-simulator/` Python 3.12 project (`uv`):**
   - `pyproject.toml` (`requires-python = ">=3.12"`, `dependencies = []`, `[project.scripts] motionnode-sim = "motionnode_simulator.cli:main"`, `dev` group: `ruff`, `mypy`, `pytest`, `pytest-cov`; `[tool.ruff]` `line-length = 110`, `[tool.mypy]` `strict = true`).
   - `.python-version` (`3.12`), `.env.example`, `README.md`, `Dockerfile`.

3. **Core simulator modules (`device-simulator/motionnode_simulator/`):**
   - `config.py`: `ScenarioName` (`stationary`, `slow_rotation`, `vibrating_machine`, `shock_transient`, `gnss_movement`), `FaultMode` (`none`, `network_outage`, `duplicate_batch`, `malformed_batch`, `device_fault`), `SimulatorConfig` dataclass validating rates, batch size (`<= 2000` samples/batch), API base URL, serial, and custom `__repr__` redacting `device_token`.
   - `math3d.py`: pure-Python 3D vector & quaternion `(w, x, y, z)` helpers (`quat_normalize`, `quat_multiply`, `quat_from_omega_dt`, `quat_conjugate`, `rotate_world_to_body`).
   - `scenarios.py`: `ScenarioEngine(seed, scenario, enabled_sensors, imu_rate_hz, gnss_rate_hz, env_rate_hz)` generating next time window `[t_start_us, t_end_us)` with monotonic per-stream sequences (`0, 1, 2, ...`), `time_monotonic_us`, optional `time_utc`, and physically consistent vectors matching `docs/device/telemetry-contract.md` v1.
   - `queue.py`: `LocalBatchQueue(db_path)` (SQLite) with `enqueue(batch_dict)`, `peek_pending(limit)`, `ack(batch_id)`, `mark_rejected(batch_id, reason)`, `pending_count()`, `rejected_count()`, `oldest_pending_utc()`.
   - `client.py`: `Transport` protocol + `UrllibTransport` + structured `ApiResult` (`status_code`, `body`, `is_network_error`) + `DeviceApiClient` (`get_config`, `send_heartbeat`, `start_session`, `stop_session`, `upload_batch`) ensuring `Authorization: Device <token>` is sent and never logged.
   - `runner.py`: `SimulatorRunner` orchestrating deterministic ticks (supports injectable clock/sleeper so tests run 60 simulated seconds in <50 ms without real `time.sleep`!), session start/stop, heartbeat reporting, queue flushing, and all 5 `--fault-mode` behaviors.
   - `cli.py`: `argparse` + environment variable defaults (`SIM_API_BASE_URL`, `SIM_DEVICE_SERIAL`, `SIM_DEVICE_TOKEN`, `SIM_SCENARIO`, `SIM_SEED`, `SIM_IMU_RATE_HZ`, `SIM_GNSS_RATE_HZ`, `SIM_ENV_RATE_HZ`, `SIM_BATCH_INTERVAL_S`, `SIM_DURATION_S`, `SIM_MAX_BATCHES`, `SIM_FAULT_MODE`, `SIM_BUFFER_PATH`, `SIM_ENABLED_SENSORS`).

4. **Unit & contract tests (`device-simulator/tests/`):**
   - `test_math_and_scenarios.py`:
     - Seeded determinism: two `ScenarioEngine` instances with `seed=42` emit identical IMU, GNSS, and environmental payloads across all 5 scenarios; different seeds differ.
     - Physical invariants: quaternion norm within `[0.999, 1.001]`, stationary gravity norm `~9.81 m/s^2`, slow-rotation body gravity projection matches rotated world `[0, 0, g]`, pressure in `[10_000, 200_000] Pa`, lat/lon within valid bounds, finite floats everywhere.
   - `test_contract_conformance.py`:
     - Generated v1 batch envelope & sample keys/types/ranges match `docs/device/telemetry-contract.md` and `Motion-Node-API`'s `TelemetryBatchUploadSerializer` constraints (strictly increasing per-stream sequences, `time_monotonic_us >= 0`, omitted disabled sensors, no forbidden Wi-Fi keys, token redaction in `SimulatorConfig` repr/str).
   - `test_queue_and_runner_faults.py`:
     - SQLite queue persistence across close/reopen (`tmp_path / "queue.db"`), ack removal, and permanent-rejection dead-letter handling.
     - `network_outage`: batches queue locally while transport fails, `heartbeat` reports `sync_state="backlog"` and accurate `queued_batches`, then reconnect drains 100% of batches in order with zero lost or unacknowledged batches.
     - `duplicate_batch`: sends identical `batch_id` twice, handles `200` (`duplicate: true`) cleanly, advances sequence without duplicating samples.
     - `malformed_batch`: server `400` moves bad batch to `rejected`, sets `last_sync_error`, and subsequent valid batches still upload and ack cleanly.
     - `device_fault`: reports `acquisition_state="fault"`, `sensor_faults`, and closes session with `fault_closed=True`.

5. **Compose, Makefile, CI & Docs (`Motion-Node`):**
   - Update `compose.yaml` with `simulator` service (`profiles: ["simulator"]`, `motionnode_sim_queue` volume) and `.env.example` with safe `SIM_*` placeholders.
   - Update `Makefile` (`sim-install`, `sim-test`, `sim-run`, `verify`).
   - Update `.github/workflows/ci.yml` to run `ruff format --check .`, `ruff check .`, `mypy .`, and `pytest -v` in `device-simulator/` alongside Compose & secret-hygiene checks.
   - Update `docs/development/local-setup.md` with simulator quick-start commands (both `uv run motionnode-sim` and `docker compose --profile simulator up`).

## 8. Quality Gate (must be observed green)

- In `device-simulator/`:
  - `uv run ruff format --check .`
  - `uv run ruff check .`
  - `uv run mypy .`
  - `uv run pytest -v` *(must run and pass locally!)*
- In `Motion-Node` root:
  - `cp .env.example .env && docker compose config -q && docker compose --profile simulator config -q` (then remove temp `.env`)
  - Tracked-secret check (`git ls-files`)
