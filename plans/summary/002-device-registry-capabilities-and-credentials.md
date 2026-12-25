# Plan 002 Summary — Device Registry, Sensor Capabilities, Access Grants & Per-Device Credentials

**Status:** Executed (pending `pytest` with live PostgreSQL & manual PR)  
**Date:** 2026-12-25  
**Branches:**
- `Motion-Node-API` (`backend/`): `feature/device-registry-and-auth`
- `Motion-Node` (root): `dev` (SRS, Master Plan, Plan 002 archival)

## Changes Implemented (`Motion-Node-API`)
- Added `apps.devices` (`INSTALLED_APPS`, `/api/v1/` and `/api/device/v1/` URLs, `DEVICE_ONLINE_TIMEOUT_SECONDS=45`, `DEVICE_HEARTBEAT_INTERVAL_SECONDS=15`, `device_heartbeat` throttle).
- Created models & migrations (`0001_initial.py`, `0002_seed_canonical_sensor_types.py`):
  - `SensorType` (seeded `imu`, `gnss`, `pressure`, `temperature`, provisional `humidity`), `DeviceModel`, `DeviceModelSensor`.
  - `Device`, `DeviceSensor` (validated against `DeviceModel` capabilities), `DeviceStatus` (independent `is_online`, `acquisition_state`, `sync_state`, power/RSSI/fault diagnostics).
  - `DeviceCredential` (indexed `key_id` + SHA-256 `secret_hash`, partial unique active constraint) and `DeviceAccess` (staff user XOR clearance `Group` with optional `expires_at`).
- Added `DeviceTokenAuthentication` (`Authorization: Device <key_id>.<secret>`) strictly isolated from human `SessionAuthentication`, plus `IsDevicePrincipal`.
- Added services (`credentials.py`, `authorization.py`, `registry.py`, `heartbeat.py`), serializers (including Wi-Fi key rejection), CBV views, regenerated `schema.yml`, and `tests/test_devices_and_credentials.py`.

## Verification Results
- `uv run ruff format --check .` — passed (52 files)
- `uv run ruff check .` — passed
- `uv run mypy .` — passed (52 source files)
- `uv run python manage.py spectacular --file schema.yml --fail-on-warn` — passed
- `uv run python manage.py makemigrations --check --dry-run` — passed (no changes detected)
- `uv run python manage.py check --deploy --fail-level WARNING` — passed (0 issues)
- `uv run pytest` was not run locally because Docker Desktop / PostgreSQL was not running; CI runs `pytest` against `postgres:17-alpine`.
