# Plan 005 — Frontend MVP: Device Registry UI, Device Detail & Live Session Monitoring

**Status:** Executed
**Repos:** `Motion-Node-Web` (`frontend/`, branch `feature/devices-and-live-dashboard`), plus planning docs in `Motion-Node`

## 1. Objective

Deliver the interactive device and live-telemetry frontend MVP in `Motion-Node-Web` consuming the Plan 002 and Plan 003 backend APIs:
- Synchronize `frontend/schema.yml` and generated OpenAPI TypeScript types (`lib/api/types.d.ts`) with `Motion-Node-API`.
- Display authorized devices (`/devices` and `/devices/[id]`) with **independent** Connectivity (`is_online`), Acquisition (`idle` / `recording` / `fault`), and Synchronization (`idle` / `uploading` / `backlog` / `error`) status indicators, installed sensor profiles, power/RSSI/fault diagnostics, and recording sessions.
- Provide Superadmin UI workflows for hardware model management, device registration, one-time device token issuance/rotation/revocation (with explicit confirmation and memory-only display), staff access grants, and quarantined-batch diagnostics.
- Provide a live & recent session monitor (`/sessions/[id]`) using incremental REST polling (`?since_sequence=`) to render multi-axis IMU, GNSS, and environmental telemetry alongside **configured target rate vs. measured effective IMU sampling rate** (`FR-24`).

## 2. Scope

**In scope (`Motion-Node-Web` — `feature/devices-and-live-dashboard`)**
- Repo hygiene & OpenAPI sync:
  - Narrow `*credentials*` / `*secret*` in `frontend/.gitignore` to secret data extensions (`*credentials*.json`, `*secret*.json`, `credentials.{txt,yml,yaml}`) so TypeScript source/test files are never ignored.
  - Copy latest `backend/schema.yml` -> `frontend/schema.yml` and run `npm run gen:api` to update `lib/api/types.d.ts`.
  - Add official `shadcn/ui` primitives: `skeleton`, `tabs`, `textarea` (via `npx shadcn@latest add ... --overwrite`).
- Typed API resource modules (strictly inside `frontend/lib/api/`):
  - `lib/api/devices.ts`: sensor types, device models (list/create/update), devices (list/retrieve/register/update), credential rotate/revoke, staff access grants (list/create/delete), and quarantined batches (list), plus SSR `serverApiFetch` counterparts.
  - `lib/api/sessions.ts`: device sessions list, session detail/update, and typed stream readings (`imu`, `gnss`, `environment` with `since_sequence`, `limit`, `downsample_stride`), plus SSR counterparts.
- Navigation, route protection & overview:
  - Update `proxy.ts` (`PROTECTED_PREFIXES` + `matcher`) to guard `/devices/:path*` and `/sessions/:path*`.
  - Update `AppShell` (`components/layout/app-shell.tsx`) to add `Devices` (`/devices`) to primary navigation for all authenticated roles.
  - Upgrade `/dashboard` (`app/(app)/dashboard/page.tsx`) from static Plan 001 placeholders to live authorized device summary cards (Total Authorized, Online Now, Recording Now, Sync Backlog / Faults) and quick links to `/devices`.
- Device list & Superadmin onboarding (`/devices`):
  - `components/devices/device-state-badges.tsx`: reusable, accessible 3-dimension status badges (**Connectivity**, **Acquisition**, **Sync**) + registration state badge when suspended/decommissioned.
  - `app/(app)/devices/page.tsx` + `components/devices/devices-view.tsx`:
    - Client search (serial/name/model) and state filters (`All`, `Online`, `Recording`, `Sync Issues`) with clear empty state when 0 devices are assigned.
    - Superadmin actions: **Device Models** dialog (view/create hardware model with sensor capabilities & nominal rates) and **Register Device** dialog (serial, name, model, optional owner, simulated toggle) opening a **One-Time Device Token Modal** (`components/devices/one-time-token-dialog.tsx`) that warns the secret is shown only once and clears state on close.
- Device detail & administration (`/devices/[id]`):
  - `app/(app)/devices/[id]/page.tsx` + `components/devices/device-detail-view.tsx`:
    - Graceful `404` / not-found card when device is unauthorized or missing.
    - Three independent status cards (**Connectivity & Power**, **Acquisition**, **Synchronization & Queue**) plus sensor-fault alert banner when `sensor_faults` is non-empty (`NFR-08`).
    - Installed sensors table (`sensor_code`, `channel`, `unit`, `configured_rate_hz`, `is_enabled`).
    - Device recording sessions table highlighting active (`open`) sessions with a **Monitor Live** button and linking all sessions to `/sessions/[sessionId]`.
    - Role-aware management tabs/dialogs:
      - Owner / Manager / Superadmin: edit friendly device `name` (Superadmin can also update `owner`, `registration_state`, `is_simulated`) and inspect **Quarantined Batches** diagnostics.
      - Superadmin only: **Rotate Credential** / **Revoke Credential** (with confirmation dialog + one-time token modal) and **Staff Access Grants** manager (grant `viewer` / `operator` / `manager` to a `staff` user with optional expiry; revoke grant with confirmation).
- Live & recent session telemetry monitor (`/sessions/[id]`):
  - `components/charts/time-series-chart.tsx`: zero-dependency, accessible (`role="img"`), responsive pure-SVG multi-series `<polyline>` chart with auto-scaled Y-axis, gridlines, physical unit labels, latest-value legend, and empty/waiting state.
  - `app/(app)/sessions/[id]/page.tsx` + `components/sessions/session-monitor.tsx`:
    - Displays session metadata, state badge (`open` / `closed` / `fault_closed`), sample/batch counters, and **Configured IMU Target Rate (`configured_rate_hz`) vs. Measured Effective IMU Rate (`effective_imu_rate_hz`)** side-by-side (`FR-24`).
    - Incremental REST polling (`1.5 s` default when session is `open` or user toggles **Live Polling** on; pauses cleanly when tab unmounts or user clicks **Pause**): polls session detail + `/readings/?stream=...&since_sequence=...` for enabled streams, maintaining a bounded sliding window (latest `600` IMU samples, `120` GNSS fixes, `120` environmental samples) so memory stays constant during long runs.
    - Multi-stream panels:
      1. **IMU Acceleration (`m/s²` — X, Y, Z)** & **Angular Velocity (`rad/s` — X, Y, Z)** charts + latest quaternion `(w, x, y, z)` readout.
      2. **Environment (`pressure_pa`, `temperature_c`, optional `relative_humidity_pct`)** chart & latest cards when environmental sensors exist.
      3. **GNSS Fix (`lat_deg`, `lon_deg`, `alt_m`, `speed_m_s`, `fix_quality`, `satellites`, `hdop`)** latest fix metrics & 2D relative path SVG preview when GNSS exists.
- Loading skeletons (`app/(app)/devices/loading.tsx`, `app/(app)/sessions/[id]/loading.tsx`) and Vitest unit/component tests.

**Out of scope** (deferred to Plan 006+)
- Cross-device historical session explorer, custom time-window range scrubbers, session CSV/JSON export, and bulk session archive/unarchive/delete UI (Plan 006).
- WebSocket / Django Channels push (deferred per `docs/SRS.md` `TBD-09` & `roadmap.md` Phase 4 until REST polling latency is measured).

## 3. Issues & Branches

| No. | Issue title | Repo | Parent | Priority | Size | Branch |
|---|---|---|---|---|---|---|
| 9. | Device list, device detail, admin device registration/access grants, and live session monitoring dashboard | `Motion-Node-Web` | — | Critical | XL | `feature/devices-and-live-dashboard` |

## 4. SRS Traceability

| Requirement | Satisfied by |
|---|---|
| FR-03 / FR-04 / FR-30 (device models, capabilities, device registration, one-time credentials & staff grants) | `/devices` Superadmin model/device registration dialogs, one-time token modal, `/devices/[id]` credential rotation/revocation & staff grant controls |
| FR-05 / FR-06 / FR-07 / NFR-05 (role-aware UX backed by server authorization) | Scoped SSR/CSR device & session views, `404` not-found handling, role-gated admin controls |
| FR-22 (display connectivity, acquisition, and synchronization states separately) | `DeviceStateBadges` + 3 independent status cards on `/devices` and `/devices/[id]` |
| FR-23 / NFR-16 (live or near-live measurement visualizations via 1–2s polling) | `SessionMonitor` incremental `1.5 s` `?since_sequence=` polling + `TimeSeriesChart` |
| FR-24 (display configured target rate separately from measured effective rate) | Dedicated side-by-side **Configured Rate** vs **Measured Effective Rate** cards on `/sessions/[id]` |
| FR-31 / NFR-08 (expose sensor, upload, disconnect & quarantine diagnostics) | Sensor-fault banner, `last_sync_error` display, and Quarantined Batches diagnostic panel |
| NFR-11 (responsive desktop & mobile browser layouts) | Responsive CSS Grid/Flex layouts, scrollable tables, accessible shadcn/ui dialogs |

## 5. Decisions

Recommended defaults below — confirm or adjust before execution.

| ID | Decision | Recommended default | Why |
|---|---|---|---|
| D-01 | Live chart rendering | **Zero-dependency responsive pure-SVG `<polyline>` `TimeSeriesChart`** styled with Tailwind theme tokens | Renders 600-point 200 Hz 3-axis waveforms as 3 `<polyline>` nodes at 60 FPS with 0 KB bundle bloat, zero React 19 peer-dependency friction, and deterministic jsdom testing in Vitest (`AGENTS.md`). |
| D-02 | Live update transport (`TBD-09`) | **Incremental REST polling every `1.5 s`** using `?since_sequence=<last_seq>` + bounded 600-sample ring buffer + Pause/Resume toggle | Matches `roadmap.md` Phase 4 & `SRS NFR-16` ("1–2 second polling"), transfers only delta samples each tick, and bounds browser memory on long runs. |
| D-03 | One-time device token UX | **Memory-only modal dialog** with copy button and explicit warning; cleared from component state on close (never persisted to Web Storage or URL) | Prevents secret leakage into `localStorage`, browser history, or logs (`20-security-and-public-repos.md`). |
| D-04 | Staff grant UI target | Select from existing `staff`-role users (`GET /api/v1/users/`, Superadmin-only) with `viewer` / `operator` / `manager` level and optional expiry | Works directly against existing `Motion-Node-API` endpoints with zero backend modifications required in Plan 005. |
| D-05 | Scope split with Plan 006 | Plan 005 delivers `/devices`, `/devices/[id]`, and live `/sessions/[id]` monitoring; Plan 006 delivers historical session search/time-scrubbing, CSV export, and bulk archive/unarchive/delete | Matches `plans/MASTER_PLAN.md` 005 vs 006 boundary and keeps PR #9 focused and reviewable. |

## 6. Preconditions

- Plans 001–003 merged to `Motion-Node-API` `dev` (`backend/schema.yml` contains all auth, device, capability, grant, session, readings, and quarantine endpoints — confirmed).
- Plan 004 merged to `Motion-Node` `dev` (`device-simulator/` available for end-to-end live demo — confirmed).
- Remote branch `origin/feature/devices-and-live-dashboard` exists in `Motion-Node-Web` from latest `dev` (`72d39d6` — confirmed).

## 7. Implementation Steps (`Motion-Node-Web` — `feature/devices-and-live-dashboard`)

1. **Branch, `.gitignore`, OpenAPI sync & shadcn primitives:**
   - Checkout `feature/devices-and-live-dashboard` in `frontend/`.
   - Narrow `*credentials*` / `*secret*` in `frontend/.gitignore`.
   - Copy `backend/schema.yml` -> `frontend/schema.yml` and run `npm run gen:api` (verifying `.prettierignore` keeps `lib/api/types.d.ts` untouched).
   - Add official `shadcn/ui` primitives: `npx --yes shadcn@latest add skeleton tabs textarea -y --overwrite`.

2. **Typed API modules (`frontend/lib/api/`):**
   - `lib/api/devices.ts`: typed wrappers around `/sensor-types/`, `/device-models/`, `/devices/`, `/devices/{id}/`, `/devices/{id}/credentials/{rotate,revoke}/`, `/devices/{id}/access-grants/`, `/devices/{id}/quarantined-batches/` (both client `apiFetch` and SSR `serverApiFetch`).
   - `lib/api/sessions.ts`: typed wrappers around `/devices/{id}/sessions/`, `/sessions/{id}/`, and `/sessions/{id}/readings/` (client + SSR).

3. **Route protection, navigation & dashboard overview:**
   - Update `frontend/proxy.ts` to protect `/devices/:path*` and `/sessions/:path*`.
   - Update `components/layout/app-shell.tsx` to include `{ href: "/devices", label: "Devices" }`.
   - Update `app/(app)/dashboard/page.tsx` to fetch authorized devices via `listServerDevices` and render live fleet metrics (Authorized Devices, Online, Recording, Sync Backlog/Errors) + recent devices quick-access list.

4. **Devices list, detail & Superadmin workflows (`components/devices/` & `app/(app)/devices/`):**
   - `device-state-badges.tsx`: independent Connectivity, Acquisition, and Sync badges with clear accessible labels.
   - `one-time-token-dialog.tsx`: modal displaying `Authorization: Device <token>` / raw token once with copy feedback and state wipe on close.
   - `device-models-dialog.tsx` & `register-device-dialog.tsx` (Superadmin): create hardware models (selecting canonical `SensorType` capabilities + nominal Hz) and register devices.
   - `devices-view.tsx` & `app/(app)/devices/page.tsx` (+ `loading.tsx`).
   - `device-detail-view.tsx` & `app/(app)/devices/[id]/page.tsx`: 3 independent state cards, installed sensors table, sessions table, edit metadata dialog, Superadmin credential rotate/revoke confirmation dialogs, Superadmin staff access-grants panel, and owner/manager/superadmin Quarantined Batches diagnostic card.

5. **Live session telemetry monitor (`components/charts/`, `components/sessions/` & `app/(app)/sessions/[id]/`):**
   - `components/charts/time-series-chart.tsx`: responsive pure-SVG multi-series chart (`TimeSeriesSeries[]`, unit label, min/max auto-scaling, accessible `aria-label`, empty state).
   - `components/sessions/session-monitor.tsx` & `app/(app)/sessions/[id]/page.tsx` (+ `loading.tsx`):
     - Side-by-side **Configured Target Rate** (from device's `imu` `DeviceSensor.configured_rate_hz`) vs **Measured Effective Rate** (`session.effective_imu_rate_hz`) display (`FR-24`).
     - Incremental `1.5 s` polling hook (`useEffect` + `AbortController` / clean timer teardown) fetching `/sessions/{id}/` and `/sessions/{id}/readings/?stream=...&since_sequence=...` for enabled streams, appending deduplicated samples into bounded ring buffers (`600` IMU, `120` GNSS, `120` Environment).
     - IMU Accel & Gyro waveforms + Quaternion readout, Environment waveform & cards, and GNSS fix metrics + 2D trajectory SVG card.

6. **Tests (`frontend/tests/`):**
   - Update `tests/app-shell.test.tsx` to assert `Devices` nav link renders for all roles.
   - `tests/device-state-badges.test.tsx`: verifies Connectivity (`Online`/`Offline`), Acquisition (`Idle`/`Recording`/`Fault`), and Sync (`Synced`/`Uploading`/`Backlog`/`Sync Error`) render independently (e.g., an `Offline` device with `Recording` + `Backlog (4)` displays all three states accurately without conflating them!).
   - `tests/time-series-chart.test.tsx`: verifies empty state vs multi-axis SVG `<polyline>` rendering and unit/legend output.
   - `tests/session-monitor.test.tsx`: verifies configured target rate vs measured effective rate rendering, initial sample chart rendering, and incremental `?since_sequence=` polling appending new samples without duplicates + pause toggle stopping polling.
   - `tests/one-time-token-dialog.test.tsx`: verifies one-time warning and token display/close behavior.

## 8. Quality Gate (must be observed green)

- Clean `.next/` removal check before typecheck (`Remove-Item -Recurse -Force .next -ErrorAction SilentlyContinue` so `tsc --noEmit` never relies on stale `.next/types/`!).
- `npm run gen:api` + `git diff --exit-code lib/api/types.d.ts`
- `npm run format:check`
- `npm run lint`
- `npm run typecheck`
- `npm test` (all Vitest suites green)
- `npm run build`
- `git status -uall -s` confirming no source/test file is ignored by `.gitignore`.
