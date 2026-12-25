# Plan 004 Summary — Docker Device Simulator (Contract-Compliant)

**Status:** Executed (all local simulator & workspace checks passed; pending manual commit/PR)  
**Date:** 2026-12-25  
**Branch:** `Motion-Node` — `feature/device-simulator`

## Changes Implemented
- Tightened `Motion-Node/.gitignore` so `*credentials*` / `*secret*` only ignore secret data files (`*credentials*.json`, `*secret*.json`, `credentials.{txt,yml,yaml}`), never Python modules or tests.
- Created `device-simulator/` Python 3.12 package (`pyproject.toml`, `uv.lock`, `.python-version`, `.env.example`, `Dockerfile`, `README.md`) with **zero third-party runtime dependencies** and `motionnode-sim` CLI entry point:
  - `config.py`: validated `SimulatorConfig`, `ScenarioName`, `FaultMode`, sensor parsing, batch-size guard (`<= 2000`), and redacted token representation (`<key_id>.***`).
  - `math3d.py`: pure-Python 3D vector & quaternion math helpers.
  - `scenarios.py`: seeded `ScenarioEngine` for `stationary`, `slow_rotation`, `vibrating_machine`, `shock_transient`, and `gnss_movement` with mathematically consistent body-frame gravity/magnetometer projections, optional UTC timestamps, and omitted disabled sensors.
  - `queue.py`: ACID SQLite offline batch queue (`pending_batches` + `rejected_batches`) deleting batches only after matching `200`/`201` server acknowledgement.
  - `client.py`: `Transport` protocol, stdlib `UrllibTransport`, `DeviceApiClient`, and retry/reject/auth classification (`200`/`201`, `400`/`409`/`413`, `401`/`403`, `429`/`5xx`/network).
  - `runner.py` & `cli.py`: deterministic `SimulatorRunner` with server config discovery, periodic heartbeats, session start/stop, all 5 fault modes, and `SIGINT`/`SIGTERM` cleanup.
- Added unit & contract tests (`tests/test_math_and_scenarios.py`, `tests/test_contract_conformance.py`, `tests/test_queue_and_runner_faults.py`).
- Updated `compose.yaml` (`simulator` service under `profiles: ["simulator"]`), `.env.example`, `Makefile` (`sim-install`, `sim-test`, `sim-run`, `verify`), `.github/workflows/ci.yml` (`simulator-checks` job + simulator Compose profile validation), `docs/development/local-setup.md`, `docs/SRS.md` (`FR-32`), and `plans/MASTER_PLAN.md` (Issue `8.`).

## Verification Results
- **`device-simulator/`:**
  - `uv run ruff format --check .` — passed (12 files)
  - `uv run ruff check .` — passed
  - `uv run mypy .` — passed (0 issues across 11 source files)
  - `uv run pytest -v` — **16 passed in 0.90s**
- **`Motion-Node` root:**
  - Compose validation (`docker compose config -q` and `docker compose --profile simulator config -q`) & tracked-secret check run below.
  - Docker image build (`docker compose --profile simulator build`) was not run if Docker Desktop daemon is stopped; verify when Docker Desktop is available.
