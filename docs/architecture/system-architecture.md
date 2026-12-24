# MotionNode System / Software Architecture

**Status:** Proposed architecture for supervisor review (v0.1, 23 December 2026).  
**Selected approach:** modular device + HTTPS batch ingestion + Django monolith + PostgreSQL + Next.js dashboard, deployed as Docker services on one VPS for the prototype.

## 1. Architecture at a glance

The system has four principal layers:

1. **Device layer:** ESP32-C3, motion/orientation sensor, GNSS, barometric/environmental sensor, local non-volatile buffer, power and record controls, and status indication.
2. **Network and application layer:** Wi-Fi provisioning, HTTPS batch transport, reverse proxy, Django REST API, user/device authentication and authorization, ingestion and session services.
3. **Data layer:** PostgreSQL records users, device models/capabilities, devices, access grants, recording sessions, received batches and parsed sensor samples. Redis is optional for live browser events, not the source of truth.
4. **Presentation layer:** Next.js dashboard for device status, live measurements, recording sessions, analysis, visualization and reports.

See `system-architecture.svg` for the block diagram. Import the SVG directly into Figma if further visual editing is required.

## 2. Device firmware and provisioning

### Startup and Wi-Fi setup
- If no Wi-Fi credentials are provisioned, the ESP32 starts a device-specific SoftAP, for example `MotionNode-<short-id>`.
- A local setup page lets the user scan available SSIDs, select a network and submit the password.
- The device stores Wi-Fi credentials in protected non-volatile storage (NVS). Wi-Fi passwords are not uploaded to Django and must never appear in logs.
- Use Espressif's provisioning/security mechanisms where practical (SoftAP transport with proof-of-possession/security); if a custom browser portal is required, keep its credential exchange local and authenticated.
- A captive-portal pop-up can be attempted, but phone and laptop operating systems do not guarantee automatic launch. Show a clear manual fallback such as `http://192.168.4.1` and a QR/setup instruction.
- If saved credentials stop working, provide a physical recovery action (e.g. hold the setup button during boot) to clear/re-enter credentials.

### Data collection and control states
- Physical power control is separate from acquisition control. The power switch/button controls the power-management circuit; the record button starts/stops a recording session.
- Model at least three independent state dimensions: **device connectivity**, **recording/acquisition**, and **upload synchronization**.
- Sensor acquisition is timestamped locally. Do not make high-rate sampling depend on HTTP request timing.
- Buffer samples/batches in non-volatile local storage when Wi-Fi or the API is unavailable. Send batches when connectivity returns and delete/mark them delivered only after server acknowledgement.
- Storage medium remains TBD; microSD is a practical candidate for a robust offline queue and data logging. Confirm size, SPI pins, power and enclosure packaging before purchase.

## 3. Device-to-server communication choice

**MVP choice: HTTPS REST with JSON batches.** The ESP32 sends a batch covering a short time window (for example 1-2 seconds at a 200 Hz IMU target), rather than issuing one HTTP request per sensor sample. Batch size and interval must be tuned on hardware.

Each batch contains a schema version, device serial, recording-session UUID, unique batch UUID, sequence range, device timestamps, and sensor arrays. The server validates the device identity and payload, stores the original batch, parses normalized sample records in a database transaction, and acknowledges the batch. Duplicate batch submissions must be safe and must not create duplicate samples.

MQTT over TLS is a valid future alternative if the system grows to many devices, needs more bidirectional control, or requires broker-based fan-out. It is not necessary for the first demonstrator. A persistent device WebSocket is also possible but adds connection-state complexity without improving the current batch-ingestion use case.

## 4. Backend application and authorization

Use one Django project with Django REST Framework. Start with a custom user model before the first production migrations. Keep human-user authentication separate from device authentication.

### Suggested domain models
- `User`: human account; use Django's custom user model.
- `Role` / Django Groups and Permissions: customer/user, staff, superadmin.
- `DeviceModel`: product/model type and hardware/firmware compatibility.
- `SensorType` and `DeviceModelSensor`: sensor capability catalogue; do not assume every future model has every sensor.
- `Device`: unique serial number, model, owner, status, firmware version, registration state and credential reference/hash.
- `DeviceSensor`: sensors actually present/configured on one physical device, with channel, unit and configured rate where known.
- `DeviceAccess`: explicit staff/user access grants to specific devices and permission level.
- `RecordingSession`: one acquisition run; created on each record-start and closed on record-stop. It is the unit for browsing, export, archive and bulk deletion.
- `TelemetryBatch`: one uploaded network batch, unique by device + batch UUID; stores receive time, sequence range, schema version and original JSON payload.
- Typed sample tables: `ImuSample`, `GnssFix`, `EnvironmentalSample` (pressure/temperature and humidity only if the chosen sensor provides it).
- `DeviceStatus` or latest-state record: last heartbeat, last upload, firmware, battery/voltage (when measured), RSSI and current state.

### Access policy
- Normal user: only devices owned/assigned to that account.
- Staff: only devices explicitly granted to them or to their staff group, subject to the clearance policy agreed with the supervisor.
- Superadmin: all devices and administration functions.
- Enforce every rule in API querysets/permissions. Hiding a device in the frontend is not access control.

For the prototype, a unique serial number can be assigned in a per-device configuration step, but do not commit one shared serial value into the common firmware source. Production identity should be unique and paired with a unique per-device credential.

## 5. Telemetry storage and session organization

The user's proposed “clusters/instances” should be represented as **Recording Sessions**. One session begins when the record button is pressed and ends when it is pressed again or the device reports a controlled stop. Every batch and every sample belongs to exactly one session.

Recommended hybrid storage:
- Preserve each original received batch in `TelemetryBatch.raw_payload` (PostgreSQL JSONB) for traceability and schema evolution.
- Parse high-rate IMU samples into typed columns so timestamp filtering, charting and numerical analysis are efficient.
- Store GNSS fixes and environmental samples separately because their sampling rates may differ from the IMU rate.
- Use unique keys such as `(device_id, session_id, batch_id)` for batch idempotency and `(device_id, session_id, sample_sequence)` for sample deduplication.
- Use Django bulk inserts inside transactions for sample ingestion. Validate before writing; a failed parse must not partially commit a batch.
- Add indexes for `(device_id, session_id, timestamp)` and the time queries used by the dashboard. Start with normal PostgreSQL tables. Consider time partitioning or TimescaleDB only after real volume/retention measurements justify it.

At a 200 Hz IMU rate, one device produces 720,000 IMU samples per hour. This is why uploads must be batched and database inserts must be bulk-oriented. The 200 Hz figure remains a preliminary target, not yet a validated sensor/system rate.

Bulk cleanup should operate on a recording session, not arbitrary rows from an unspecified time range. Recommended first behavior is archive/soft-delete with an audit record; permanent purge can be a controlled admin action or retention job after policy is agreed.

## 6. API surface (proposed)

**Human-facing API (JWT/session auth):**
- `/api/v1/auth/` — login, refresh, logout, profile.
- `/api/v1/devices/` — list devices visible to the current user; device details and access grants.
- `/api/v1/devices/{id}/sessions/` — list sessions for an authorized device.
- `/api/v1/sessions/{id}/readings/` — query readings by time range, sensor and pagination/downsampling options.
- `/api/v1/sessions/{id}/archive/` and `/api/v1/sessions/{id}/` — archive/delete according to role and retention policy.

**Device-facing API (per-device token or signed request):**
- `/api/device/v1/heartbeat/` — current state, firmware, battery/RSSI if available.
- `/api/device/v1/sessions/` — start/stop session metadata or reconcile a locally created session UUID.
- `/api/device/v1/telemetry/batches/` — submit batch; response acknowledges accepted batch/sequence range.
- `/api/device/v1/config/` — fetch device configuration if/when remote configuration is needed.

All device requests use HTTPS. Never reuse a human user's JWT for a physical device. Define request-size limits, rate limits, schema versions and authentication failure behavior.

## 7. Live dashboard and status indicators

Show status independently:
- **Connectivity:** online/offline based on recent heartbeat (the timeout value is configurable; e.g. 3 missed 15-second heartbeats is a starting proposal).
- **Acquisition:** idle/recording/fault from explicit device state/session events.
- **Synchronization:** current upload, last successful batch, queued batch count/oldest queued age, or error.
- **Sampling:** actual effective sample rate calculated from sample timestamps, displayed separately from configured/target rate.

A REST polling dashboard is sufficient for the first vertical slice. Add Django Channels + Redis WebSocket push after the ingestion pipeline and authorization are tested if low-latency live visualization is required. Do not use Redis as the canonical measurement store.

## 8. Frontend and software organization

Keep the frontend in `frontend/` using Next.js App Router, TypeScript, Tailwind CSS and shadcn/ui. Next.js is not a Vite app; use the Next.js build/dev scripts and its supported bundler.

Suggested UI areas: authentication; device list; device detail/status; live measurement page; recording-session history; session detail/plots; export/report views; admin device/user/access management. Deliver a focused MVP first: device list, device detail, live chart, session list and session archive/delete.

## 9. Deployment and CI/CD

Use three coordinated repositories: `Motion-Node` (docs, plans, simulator, firmware, infra), `Motion-Node-API` (`backend/`) and `Motion-Node-Web` (`frontend/`). Branch flow: `feature/*` -> `dev` -> `main`; API and Web also have `prod`, whose PR merge triggers CD to the VPS.

- CI on pull requests: backend tests/lint, frontend lint/type-check/build, simulator tests, contract/schema checks, Docker image build.
- `prod` deployment: run the quality gate, then update the VPS (mechanism — build on the VPS over SSH vs pull GHCR images — decided in Plan 007), run database migrations as a controlled release step, and update Docker Compose services.
- VPS Compose services: reverse proxy, frontend, Django API, PostgreSQL, and (if Channels is enabled) Redis. The simulator is dev/test-only and should not be publicly exposed.
- PostgreSQL is reachable only over the private Docker network (e.g. hostname `db`, port 5432). Do not publish 5432 to the public interface. Use a persistent named volume and automated off-server backups.
- Store production secrets in VPS environment/secrets and GitHub Actions environment secrets; never in the repository. Use HTTPS, secure cookies, production Django settings, health checks, logs and a rollback path.

## 10. Architecture alternatives

| Decision | Alternative A | Alternative B | MVP decision |
|---|---|---|---|
| Device transport | HTTPS REST batches | MQTT over TLS | HTTPS batches; MQTT later if scale/control requires |
| Frontend | Next.js | React + Vite | Next.js (no Vite inside it) |
| Device simulation | Docker protocol simulator | ESP32-C3 QEMU | Both have roles: Docker for end-to-end; QEMU for selected firmware tests |
| Data store | PostgreSQL | Time-series DB from day one | PostgreSQL first; partition/Timescale only when measured |
| Live dashboard | REST polling | WebSocket via Channels/Redis | Polling for first vertical slice; add WebSocket as needed |
| Backend deployment | Multiple microservices | Modular Django monolith | Modular Django monolith |

## 11. Decisions still requiring confirmation

1. Exact GNSS and environmental sensor models / breakout electrical details.
2. Per-sensor sampling rates, especially whether 200 Hz applies to BNO085 output only.
3. Local storage part and capacity for offline queue.
4. Battery model, runtime requirement, charger/power-path and charge current.
5. Whether captive-portal browser provisioning must be mandatory, or an official provisioning app/BLE option is acceptable.
6. Device/user/staff role and clearance matrix; device claiming/enrollment process.
7. Data retention, archive and permanent deletion policy.
8. Required live dashboard latency and report/export formats.
9. Confirm whether proposed IP65 and static orientation accuracy targets remain in the SRS and define acceptance test methods.
10. VPS domain/TLS, available resources, backup destination and whether the server is shared with other applications.
