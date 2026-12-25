# Plan 003 Summary — Recording Sessions, Idempotent Telemetry Batch Ingestion & Session Query APIs

**Status:** Executed (pending `pytest` with live PostgreSQL & manual PR)  
**Date:** 2026-12-25  
**Branches:**
- `Motion-Node-API` (`backend/`): `feature/telemetry-ingestion`
- `Motion-Node` (root): `dev` (telemetry contract, SRS, Master Plan, Plan 003 archival)

## Changes Implemented

### `Motion-Node-API` (`feature/telemetry-ingestion`)
- Wired `apps.telemetry` into `INSTALLED_APPS`, `/api/v1/`, and `/api/device/v1/`; added `TELEMETRY_MAX_BATCH_BYTES=524288`, `TELEMETRY_MAX_SAMPLES_PER_BATCH=2000`, and `DEVICE_TELEMETRY_THROTTLE_RATE=600/min` to `config/settings/base.py` and `.env.example`.
- Added models & generated migration `apps/telemetry/migrations/0001_initial.py`:
  - `RecordingSession` (UUID PK, device FK, lifecycle state, UTC + monotonic start/stop timestamps, atomic sample counters, `effective_imu_rate_hz`, soft-archive fields).
  - `TelemetryBatch` (`UniqueConstraint(device, batch_id)`, `raw_payload` JSONB, `accepted_sequences` JSONB).
  - `QuarantinedBatch` (size-bounded diagnostic records for rejected batches, never storing forbidden Wi-Fi keys).
  - `ImuSample`, `GnssFix`, `EnvironmentalSample` (per-stream `(session, sequence)` uniqueness + `(session, time_monotonic_us)` indexes).
- Added services (`apps/telemetry/services/`):
  - `authorization.py` (`scope_sessions_for_user`, `can_edit_session_notes`, `can_archive_session`, `can_view_quarantined_batches`).
  - `sessions.py` (`start_or_reconcile_device_session`, `stop_device_session`, `update_session_metadata`, `archive_session`, `unarchive_session` with `AuditLog` entries).
  - `ingestion.py` (payload byte cap, Wi-Fi key rejection, serial/session ownership checks, `schema_version` & unit/range/capability validation, quarantine on failure, transactional `select_for_update()` + `bulk_create`, exact retry idempotency, conflict `409`, and partial sequence-overlap deduplication).
- Added explicit serializers, DRF CBV views (`/api/device/v1/sessions/`, `/stop/`, `/telemetry/batches/`, `/api/v1/devices/{id}/sessions/`, `/quarantined-batches/`, `/api/v1/sessions/{id}/`, `/readings/`, `/archive/`, `/unarchive/`), regenerated `schema.yml`, and `tests/test_telemetry_ingestion.py`.

## Verification Results
- **`Motion-Node-API` (`backend/`):**
  - `uv run ruff format --check .` — passed (69 files)
  - `uv run ruff check .` — passed
  - `uv run mypy .` — passed (0 issues across 67 source files)
  - `uv run python manage.py spectacular --file schema.yml --fail-on-warn` — passed (0 warnings)
  - `uv run python manage.py makemigrations --check --dry-run` — passed (no changes detected)
  - `uv run python manage.py check --deploy --fail-level WARNING` (`config.settings.prod`) — passed (0 issues)
  - `uv run pytest` was **not** run locally because PostgreSQL (`127.0.0.1:5432`) is not running (Docker Desktop stopped); CI runs `pytest` against `postgres:17-alpine`.
- **`Motion-Node` (root):**
  - `docker compose config -q` — passed
  - Tracked-secret check (`git ls-files`) — no forbidden `.env` or key files tracked.
