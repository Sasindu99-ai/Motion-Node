# Plan 003 — Recording Sessions, Idempotent Telemetry Batch Ingestion & Session Query APIs

**Status:** Executed
**Repos:** `Motion-Node-API` (`backend/`), plus contract/SRS/planning docs in `Motion-Node`

## 1. Objective

Implement the core telemetry data pipeline in `Motion-Node-API` (`apps.telemetry`) conforming to `docs/device/telemetry-contract.md` (v1):
- `RecordingSession` lifecycle (device-initiated start/stop or automatic creation on out-of-order offline batch upload, plus authorized human viewing, metadata editing, and auditable soft-archive/unarchive).
- Transactional, idempotent, bulk-inserted v1 telemetry batch ingestion (`POST /api/device/v1/telemetry/batches/`) preserving **both** the raw JSONB batch payload (`TelemetryBatch.raw_payload`) and normalized typed time-series rows (`ImuSample`, `GnssFix`, `EnvironmentalSample`).
- Quarantine/rejection diagnostics (`QuarantinedBatch`) whenever a device submits an unknown `schema_version` or malformed payload, without silently discarding data or storing forbidden Wi-Fi fields.
- Server-authorized human endpoints for listing device sessions (with measured effective IMU sample rate), querying typed readings by sequence or time window (supporting both live polling and historical browsing), and bulk archiving/restoring sessions.

## 2. Scope

**In scope (`Motion-Node-API` — `feature/telemetry-ingestion`)**
- New Django app `apps.telemetry` wired into `INSTALLED_APPS`.
- Domain models & indexes:
  - `RecordingSession` (UUID primary key supporting device-generated session UUIDs; `device` FK; `state` in `open` | `closed` | `fault_closed`; `started_at_utc`, `stopped_at_utc`, `started_monotonic_us`, `stopped_monotonic_us`; atomic counters `batch_count`, `imu_sample_count`, `gnss_sample_count`, `environment_sample_count`, `first_monotonic_us`, `last_monotonic_us`; `archived_at` + `archived_by` soft-archive fields).
  - `TelemetryBatch` (`UniqueConstraint(device, batch_id)` for retry idempotency; `session` FK; `schema_version`; `batch_sequence`; `created_at_device_utc`; `accepted_sequences` JSONB; `raw_payload` JSONB).
  - `QuarantinedBatch` (diagnostic record persisted outside the rolled-back ingestion transaction when an authenticated device sends an unknown `schema_version` or invalid batch payload, bounded in size and stripped/rejected if forbidden Wi-Fi keys appear).
  - `ImuSample` (`device`, `session`, `batch`, `sequence`, `time_monotonic_us`, nullable `time_utc`, typed `accel_{x,y,z}_m_s2`, `gyro_{x,y,z}_rad_s`, nullable `mag_{x,y,z}_ut`, nullable `quat_{w,x,y,z}`; `UniqueConstraint(session, sequence)`; composite `(session, time_monotonic_us)` index).
  - `GnssFix` (`device`, `session`, `batch`, `sequence`, `time_monotonic_us`, nullable `time_utc`, nullable `lat_deg`, `lon_deg`, `alt_m`, `speed_m_s`, `fix_quality`, `satellites`, `hdop`; `UniqueConstraint(session, sequence)`; composite `(session, time_monotonic_us)` index).
  - `EnvironmentalSample` (`device`, `session`, `batch`, `sequence`, `time_monotonic_us`, nullable `time_utc`, nullable `pressure_pa`, `temperature_c`, `relative_humidity_pct`; `UniqueConstraint(session, sequence)`; composite `(session, time_monotonic_us)` index).
- Validation & trust boundaries:
  - Enforce request body size limit (`TELEMETRY_MAX_BATCH_BYTES = 524288`) and total sample count limit (`TELEMETRY_MAX_SAMPLES_PER_BATCH = 2000`).
  - Verify `device_serial == principal.device.serial_number` (`403`) and `session.device_id == principal.device.id` (`403` on cross-device session collision).
  - Verify submitted sensor streams/fields match the device's enabled `DeviceSensor` capabilities (`imu`, `gnss`, `pressure`, `temperature`, `humidity`).
  - Validate finite floats (`NaN`/`Inf` rejected), physical unit/range sanity (e.g. `pressure_pa` in Pa `10_000..200_000`, `lat_deg` `-90..90`, `lon_deg` `-180..180`, `relative_humidity_pct` `0..100`, quaternion norm `0.9..1.1`), and reject forbidden Wi-Fi keys.
  - Detect conflicting reuse of an existing `batch_id` with a different `session_id` or `batch_sequence` (`409 Conflict`), while returning `200 OK` (`duplicate: true`) with the cached acknowledgement on genuine retries.
  - Deduplicate overlapping per-stream sample sequences across distinct batches (`deduplicated` count in acknowledgement) without double-counting session sample totals.
- Endpoints:
  - Device API (`/api/device/v1/`, `DeviceTokenAuthentication` ONLY):
    - `POST /api/device/v1/sessions/` (start or reconcile session UUID)
    - `POST /api/device/v1/sessions/{session_id}/stop/` (close session)
    - `POST /api/device/v1/telemetry/batches/` (ingest batch, throttled via `device_telemetry`)
  - Human API (`/api/v1/`, `SessionAuthentication` ONLY):
    - `GET /api/v1/devices/{device_id}/sessions/` (list authorized device sessions, `?state=`, `?include_archived=`)
    - `GET, PATCH /api/v1/sessions/{session_id}/` (session detail including computed `effective_imu_rate_hz`; `PATCH` `title`/`notes` for owner, `operator`/`manager` staff grant, or superadmin)
    - `GET /api/v1/sessions/{session_id}/readings/` (`?stream=imu|gnss|environment`, `?since_sequence=`, `?start_monotonic_us=`, `?end_monotonic_us=`, `?limit=`, `?downsample_stride=`)
    - `POST /api/v1/sessions/{session_id}/archive/` and `POST /api/v1/sessions/{session_id}/unarchive/` (owner, `manager` staff grant, or superadmin; recorded in `AuditLog`)
    - `GET /api/v1/devices/{device_id}/quarantined-batches/` (owner, `manager` staff grant, or superadmin diagnostic inspection)
- Regenerated `backend/schema.yml` and comprehensive unit/API/transaction/idempotency tests (`tests/test_telemetry_ingestion.py`).

**Out of scope** (later plans)
- Docker Python device simulator container/CLI (Plan 004).
- Frontend device & live session charts UI (Plan 005).
- Session CSV/report export and permanent hard-purge policy (Plan 006).
- TimescaleDB / table partitioning (deferred per `SRS §5.2` until measured data volume justifies it).

## 3. Issues & Branches

| No. | Issue title | Repo | Parent | Priority | Size | Branch |
|---|---|---|---|---|---|---|
| 7. | Recording sessions, idempotent telemetry batch ingestion, typed sample storage, and session query/archive APIs | `Motion-Node-API` | — | Critical | XL | `feature/telemetry-ingestion` |

## 4. SRS Traceability

| Requirement | Satisfied by |
|---|---|
| FR-14 (recording start creates/resumes session; stop closes it) | `POST /api/device/v1/sessions/`, `POST /api/device/v1/sessions/{id}/stop/`, UUID reconciliation |
| FR-16 / FR-17 (multi-sample batches with device, session, schema_version, batch_id) | v1 batch envelope validator + `TelemetryBatch` |
| FR-18 (validate device auth, schema, units/ranges, batch identity) | `DeviceTokenAuthentication`, serial/session ownership checks, capability & range validators |
| FR-19 / NFR-06 (transactional ingestion & idempotent retry protection) | `transaction.atomic()` + `select_for_update()` on session + `(device, batch_id)` & `(session, sequence)` uniqueness |
| FR-21 (readings grouped by session; review & bulk archive) | `RecordingSession` FK on all batches/samples + `/archive/` & `/unarchive/` with `AuditLog` |
| FR-24 (measured effective sampling rate from timestamps) | `RecordingSession.effective_imu_rate_hz` computed from `first_monotonic_us`..`last_monotonic_us` and `imu_sample_count` |
| FR-25 (historical session browsing & time-range reading queries) | `GET /api/v1/devices/{id}/sessions/` and `GET /api/v1/sessions/{id}/readings/` |
| FR-31 (new — quarantined/diagnostic record on rejected device batches) | `QuarantinedBatch` persisted on unknown `schema_version` or validation failure + `/quarantined-batches/` view |
| NFR-05 (server-side authorization on every session/reading resource) | Queryset scoping via `scope_devices_for_user` (`404` on unauthorized session IDs; role/grant write checks) |
| NFR-22 (new — batch size/sample limits, finite floats, bulk inserts) | `TELEMETRY_MAX_BATCH_BYTES`, `TELEMETRY_MAX_SAMPLES_PER_BATCH`, `math.isfinite`, `bulk_create` |

## 5. Decisions

Recommended defaults below — confirm or adjust before execution.

| ID | Decision | Recommended default | Why |
|---|---|---|---|
| D-01 | Sample sequence convention (Contract Rule 4) | **Monotonic `sequence >= 0` per sensor stream (`imu`, `gnss`, `environment`) within a `RecordingSession`** (`UniqueConstraint(session, sequence)` per sample table) | Matches the existing example JSON in `telemetry-contract.md` (`imu: 8400`, `gnss: 21`, `environment: 21`), eliminates cross-sensor ISR mutex contention on ESP32-C3, and makes per-sensor dropout detection exact. |
| D-02 | Monotonic vs UTC timestamps (Contract Rule 5) | **`time_monotonic_us >= 0` required on all sample types** (`imu`, `gnss`, `environment`); **`time_utc` optional/nullable** everywhere | Offline ESP32 units always have `esp_timer_get_time()` (`time_monotonic_us`) from boot, whereas wall-clock UTC may be unavailable until NTP or GNSS lock. Never invent UTC timestamps. |
| D-03 | Out-of-order / post-close offline batch uploads | Auto-create `RecordingSession` if batches arrive before `/sessions/` start; **accept delayed buffered batches for `closed` (unarchived) sessions** owned by the same device; reject uploads to `archived` sessions (`409`) | When Wi-Fi drops mid-run and the user presses Stop offline, queued batches drain after reconnect; accepting tail batches into a closed unarchived session prevents offline data loss. |
| D-04 | Malformed / unknown-schema batch handling | **Both quarantine and reject**: persist a size-bounded `QuarantinedBatch` diagnostic row (unless payload leaks forbidden Wi-Fi keys or exceeds raw byte cap) and return `400 Bad Request` (`422` for unsupported `schema_version`) | Satisfies `AGENTS.md` ("reject with a clear validation error or quarantine with diagnostics") and gives hardware bring-up immediate server-side visibility into bad payloads. |
| D-05 | Batch size & rate limits | Max **512 KB** raw body, max **2,000 total samples** per batch, throttle `device_telemetry = 600/min` (env-configurable) | Comfortably handles 1–5s batches at 200 Hz IMU + catch-up buffer bursts while bounding memory/DB work per request. |
| D-06 | Session bulk cleanup in Plan 003 (`TBD-08`) | **Auditable soft-archive / unarchive** (`owner`, `MANAGER` staff grant, or `superadmin`); permanent hard-delete deferred to Plan 006 | Follows `SRS §5.3` & `system-architecture.md` §5 recommendation to prevent accidental data destruction before retention policy is finalized. |
| D-07 | Readings query shape | `GET /api/v1/sessions/{id}/readings/?stream=imu|gnss|environment` with `since_sequence`, `start_monotonic_us`, `end_monotonic_us`, `limit` (default `500`, max `2000`), and `downsample_stride` (default `1`) | Serves both low-overhead 1–2s live chart polling (`since_sequence`) and zoomed-out full-session plots (`downsample_stride`) with clean per-stream OpenAPI types. |

## 6. Preconditions

- Plan 002 merged to `dev` (`apps.devices`, `DeviceTokenAuthentication`, `IsDevicePrincipal`, `scope_devices_for_user` present — confirmed).
- Remote branch `origin/feature/telemetry-ingestion` exists in `Motion-Node-API` from latest `dev` (`abd08d7` — confirmed).

## 7. Implementation Steps (`Motion-Node-API` — `feature/telemetry-ingestion`)

1. **Settings & URLs:**
   - Create `apps/telemetry/` (`__init__.py`, `apps.py`, `models.py`, `admin.py`, `serializers.py`, `views.py`, `urls.py`, `device_urls.py`, `services/`).
   - Add `"apps.telemetry"` to `INSTALLED_APPS` in `config/settings/base.py`.
   - Add settings & `.env.example` entries:
     - `TELEMETRY_MAX_BATCH_BYTES = env.int("TELEMETRY_MAX_BATCH_BYTES", default=524288)`
     - `TELEMETRY_MAX_SAMPLES_PER_BATCH = env.int("TELEMETRY_MAX_SAMPLES_PER_BATCH", default=2000)`
     - `REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]["device_telemetry"] = env("DEVICE_TELEMETRY_THROTTLE_RATE", default="600/min")`.
   - Mount `path("api/v1/", include("apps.telemetry.urls"))` and `path("api/device/v1/", include("apps.telemetry.device_urls"))` in `config/urls.py`.

2. **Models & migrations (`apps/telemetry/models.py` & `migrations/0001_initial.py`):**
   - `SessionState`: `OPEN = "open"`, `CLOSED = "closed"`, `FAULT_CLOSED = "fault_closed"`.
   - `RecordingSession` (UUID PK, `device` FK, `state`, `title`, `notes`, UTC + monotonic start/stop timestamps, `firmware_version`, `metadata`, counters `batch_count`, `imu_sample_count`, `gnss_sample_count`, `environment_sample_count`, `first_monotonic_us`, `last_monotonic_us`, `archived_at`, `archived_by`, `created_at`, `updated_at`, `@property def is_archived`, `@property def effective_imu_rate_hz`).
   - `TelemetryBatch` (`device`, `session`, `batch_id`, `schema_version`, `batch_sequence`, `first_sample_sequence` nullable, `last_sample_sequence` nullable, `created_at_device_utc` nullable, `imu_count`, `gnss_count`, `environment_count`, `accepted_sequences` JSONField, `raw_payload` JSONField, `received_at`; `UniqueConstraint(fields=["device", "batch_id"])`).
   - `QuarantinedBatch` (`device`, `batch_id` nullable, `session_id` nullable, `schema_version` nullable, `reason_code`, `error_detail` JSONField, `raw_payload` JSONField, `received_at`).
   - `ImuSample`, `GnssFix`, `EnvironmentalSample` with typed columns, `UniqueConstraint(fields=["session", "sequence"])`, and `(session, time_monotonic_us)` indexes.

3. **Services (`apps/telemetry/services/`):**
   - `authorization.py`:
     - `scope_sessions_for_user(queryset, user)` delegating device visibility through `scope_devices_for_user`.
     - `can_edit_session_notes(user, session)` (`superadmin`, device `owner`, or active `OPERATOR`/`MANAGER` staff grant).
     - `can_archive_session(user, session)` (`superadmin`, device `owner`, or active `MANAGER` staff grant).
   - `sessions.py`:
     - `start_or_reconcile_device_session(*, device, session_id, ...)` (verifies session isn't owned by another device or archived; updates `DeviceStatus.acquisition_state = RECORDING` and `active_session_id = session.id`).
     - `stop_device_session(*, device, session_id, ...)` (marks `CLOSED` or `FAULT_CLOSED`, updates `DeviceStatus`).
     - `archive_session(*, actor, session, request=None)` & `unarchive_session(*, actor, session, request=None)` (writes `AuditLog`).
   - `ingestion.py`:
     - `ingest_telemetry_batch(*, device, raw_body_bytes, payload) -> tuple[dict, bool]`:
       1. Enforce byte size limit and forbidden Wi-Fi key check (`_reject_wifi_keys`).
       2. Check `device_serial` matches `device.serial_number` (`403`).
       3. Validate `schema_version == 1` (if unsupported, record `QuarantinedBatch(reason_code="unsupported_schema_version")` and raise `ValidationError` / `UnsupportedSchemaError`).
       4. Validate envelope & sample arrays (finite floats, physical ranges, quaternion norm, total sample count `<= TELEMETRY_MAX_SAMPLES_PER_BATCH`, non-empty batch, monotonic intra-batch sequences, and enabled `DeviceSensor` capability checks). On validation failure, record `QuarantinedBatch(reason_code="validation_error")` and re-raise DRF `ValidationError`.
       5. Inside `with transaction.atomic():`:
          - Check existing `TelemetryBatch` for `(device, batch_id)`: if found, verify `(session_id, batch_sequence)` match (`409` on conflict) and return `(cached_ack, True)` (`duplicate=True`).
          - Get/create and `select_for_update()` `RecordingSession`; reject if owned by another device (`403`) or `archived_at is not None` (`409`).
          - Filter out any sample sequences already present in `(session, min_seq..max_seq)` per stream, `bulk_create` new `ImuSample`, `GnssFix`, `EnvironmentalSample` rows, create `TelemetryBatch` with `raw_payload` + `accepted_sequences`, update `RecordingSession` counters & min/max `monotonic_us`, and update `DeviceStatus.last_upload_at` + `last_heartbeat_at`.
          - Return `(ack_payload, False)`.

4. **Serializers, Views & Schema (`apps/telemetry/`):**
   - Explicit DRF serializers for device session start/stop, telemetry batch envelope/samples/ack, human session list/detail/update, typed stream reading responses (`ImuSampleSerializer`, `GnssFixSerializer`, `EnvironmentalSampleSerializer` + `ReadingsResponseSerializer`), and `QuarantinedBatchSerializer`.
   - DRF CBV views with `@extend_schema` annotations (`Device Ingestion`, `Sessions`).
   - Regenerate `backend/schema.yml`.

5. **Tests (`backend/tests/test_telemetry_ingestion.py`):**
   - Session start -> batch ingestion (IMU + GNSS + environment) -> stop lifecycle; verifies `TelemetryBatch.raw_payload` preserved, typed rows created, `RecordingSession` counts and `effective_imu_rate_hz` accurate, and `DeviceStatus` updated.
   - Idempotency & conflict detection: exact retry of `(device, batch_id)` returns `200 OK` (`duplicate: true`) with identical `accepted_sequences` and **zero** duplicate sample rows; reusing `batch_id` with a different `session_id` returns `409`.
   - Partial sequence overlap across distinct batches: batch 2 containing sequences `8590..8609` after batch 1 (`8400..8599`) inserts only `8600..8609` (`inserted: 10, deduplicated: 10`) without IntegrityError or double-counted session totals.
   - Offline out-of-order & post-close uploads: batch arriving before `/sessions/` start auto-creates the session; delayed batch arriving after `/sessions/{id}/stop/` succeeds; batch targeting an `archived` session is rejected (`409`).
   - Capability, range, schema-version & quarantine checks:
     - Submitting `gnss` samples from a device without `gnss` installed -> `400` + `QuarantinedBatch` row recorded, zero partial sample rows committed.
     - Submitting `schema_version: 99` -> `400` + `QuarantinedBatch(reason_code="unsupported_schema_version")`.
     - Submitting out-of-range values (e.g. `pressure_pa: 1013.25` hPa instead of Pa, `lat_deg: 120.0`, non-unit quaternion) -> `400` + `QuarantinedBatch`, transaction rolled back cleanly.
     - Submitting forbidden `wifi_password` -> `400` and **not** stored in `QuarantinedBatch`.
   - Cross-device isolation & human authorization:
     - Device B attempting to write to Device A's `session_id` or `device_serial` -> `403`.
     - Human session cookie rejected on `/api/device/v1/telemetry/batches/`; device token rejected on `/api/v1/sessions/{id}/`.
     - `User A` cannot list/read/archive `User B`'s sessions (`404`); `VIEWER` staff grant can read sessions and readings (with `since_sequence`, time window, and `downsample_stride`) but gets `403` on `PATCH` and `/archive/`; `MANAGER` staff grant and `owner` can archive/unarchive with `AuditLog` entries created.

## 8. Quality Gate (must be observed green)

- `uv run ruff format --check .`
- `uv run ruff check .`
- `uv run mypy .`
- `uv run python manage.py makemigrations --check --dry-run`
- `uv run pytest` *(requires PostgreSQL running via `docker compose up -d db`)*
- `uv run python manage.py spectacular --file schema.yml --fail-on-warn`
- `uv run python manage.py check --deploy --fail-level WARNING` (`config.settings.prod`)
