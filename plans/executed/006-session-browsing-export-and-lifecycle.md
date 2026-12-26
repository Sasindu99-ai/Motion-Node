# Plan 006 — Session Browsing, Streaming Data Export & Controlled Bulk Archive/Delete

**Status:** Executed  
**Repos:** `Motion-Node-API` (`backend/`, `feature/session-export-and-lifecycle`), `Motion-Node-Web` (`frontend/`, `feature/session-browser-and-export`), plus planning/SRS docs in `Motion-Node`

## 1. Objective

Complete the end-to-end prototype software workflow (`README.md` First Implementation Milestone & `SRS §10` Acceptance Criteria 1–8) by adding cross-device historical session browsing, memory-safe streaming CSV/JSON exports, time-range reading exploration, session title/notes editing, atomic role-enforced bulk archive/unarchive, and two-step audited permanent session purge.

## 2. Scope

**In scope**
- **Backend (`Motion-Node-API` — `feature/session-export-and-lifecycle`):**
  - `GET /api/v1/sessions/`: cross-device session list scoped by `scope_sessions_for_user`, supporting `?device_id=`, `?state=`, `?include_archived=`, `?archived_only=`, `?search=` (matching session title, device serial, or device name), and `?limit=` (default `100`, max `500`).
  - `GET /api/v1/sessions/{session_id}/export/`: streaming export (`StreamingHttpResponse` over `.iterator(chunk_size=2000)`) supporting `?export_format=csv|json` (avoiding DRF's reserved `?format=` query parameter), `?stream=imu|gnss|environment`, and optional `?start_monotonic_us=` / `?end_monotonic_us=` slicing while preserving canonical units and column headers.
  - `POST /api/v1/sessions/bulk-action/`: atomic bulk `"archive"` or `"unarchive"` over `session_ids` (1..100 UUIDs), verifying every session is visible (`404` otherwise) and every session satisfies `can_archive_session` (`owner`, active `MANAGER` staff grant, or `superadmin` -> `403` with zero partial writes otherwise), recording `AuditLog` entries.
  - `DELETE /api/v1/sessions/{session_id}/`: two-step permanent purge restricted to **`Superadmin`** (`IsSuperAdmin`) and requiring `session.is_archived == True` (`409 Conflict` if the session has not been archived first), cascading batch/sample deletion and writing an `AuditLog` entry (`session.deleted`) with session summary metadata.
  - Regenerated `backend/schema.yml` and comprehensive tests (`tests/test_session_export_and_lifecycle.py`).
- **Frontend (`Motion-Node-Web` — `feature/session-browser-and-export`):**
  - Sync `frontend/schema.yml` & `lib/api/types.d.ts` (`npm run gen:api`).
  - Extend `lib/api/sessions.ts` with `listSessions`, `listServerSessions`, `archiveSession`, `unarchiveSession`, `bulkSessionAction`, `deleteSession`, and `downloadSessionExport` (Blob download helper kept strictly inside `lib/api/`).
  - Add `Sessions` (`/sessions`) to `AppShell` primary navigation for all authenticated roles.
  - Build `/sessions` (`app/(app)/sessions/page.tsx`, `loading.tsx`, `components/sessions/sessions-browser.tsx`):
    - Search, Device filter, State filter, and `Active` / `Archived` / `All` view toggle.
    - Multi-select checkboxes + confirmation-gated **Archive Selected** and **Restore Selected** bulk actions.
    - Row actions including confirmation-gated Superadmin **Delete Permanently** on archived sessions.
  - Enhance `/sessions/[id]` (`components/sessions/session-monitor.tsx`):
    - **Time-Range & Stride Explorer** (`Start (s)`, `End (s)`, `Stride 1x/2x/5x/10x`, `Apply Window`, `Reset`) pausing live polling while inspecting a historical window (`FR-25`).
    - **Export Toolbar** downloading IMU CSV, GNSS CSV, Environment CSV, or JSON for the session (or active time window).
    - **Edit Title / Notes** dialog, **Archive / Restore** confirmation dialog, and Superadmin **Delete Permanently** confirmation dialog when archived.
  - Vitest tests for `SessionsBrowser` (filters, selection, bulk-archive confirmation) and `SessionMonitor` (time-window query & export trigger).

**Out of scope** (later plans)
- Automated PDF/FFT/modal-analysis report generation (`FR-26` P2 analytical extensions — CSV & JSON satisfy initial export per `TBD-10`).
- Production VPS Dockerfiles, Nginx configs, and `prod` CD workflows (Plan 007).
- ESP32-C3 ESP-IDF firmware (Plan 008+).

## 3. Issues & Branches

| No. | Issue title | Repo | Parent | Priority | Size | Branch |
|---|---|---|---|---|---|---|
| 10. | Cross-device session listing, streaming CSV/JSON export, and role-enforced bulk session archive/delete API | `Motion-Node-API` | — | Major | L | `feature/session-export-and-lifecycle` |
| 11. | Historical session browser, time-range explorer, CSV/JSON export, and bulk archive/delete UI | `Motion-Node-Web` | — | Major | L | `feature/session-browser-and-export` |

Cross-reference: link issues 10 and 11 in their descriptions (`Related: Sasindu99-ai/Motion-Node-API#<n>` / `Motion-Node-Web#<n>`).

## 4. SRS Traceability

| Requirement | Satisfied by |
|---|---|
| FR-21 (review, export, archive, or bulk remove sessions) | `/api/v1/sessions/`, `/export/`, `/bulk-action/`, `DELETE /sessions/{id}/`, `/sessions` UI |
| FR-25 (historical session browsing & time-range reading queries) | `/sessions` cross-device browser + monotonic time-window & downsample explorer on `/sessions/[id]` |
| FR-26 (session export for analysis) | Streaming CSV (IMU, GNSS, Environment) and JSON export with canonical SI units |
| FR-33 (new — streaming unit-preserving export, atomic bulk archive, two-step audited admin purge) | `StreamingHttpResponse` generator, `@transaction.atomic` bulk action, archived-only Superadmin `DELETE` + `AuditLog` |
| NFR-05 (server-side authorization on every session resource) | `scope_sessions_for_user`, `can_archive_session`, `IsSuperAdmin` on permanent purge |

## 5. Decisions

Recommended defaults below — confirm or adjust before execution.

| ID | Decision | Recommended default | Why |
|---|---|---|---|
| D-01 | Export formats (`TBD-10`) & query parameter | **Streaming CSV** (per stream: `imu`, `gnss`, `environment`) + **JSON** (session metadata + stream readings) selected via **`?export_format=csv\|json`** | Uses `StreamingHttpResponse` + `.iterator(chunk_size=2000)` for constant $O(1)$ memory on 720k-row sessions; naming the param `export_format` avoids colliding with DRF's reserved `?format=` content-negotiation override. |
| D-02 | Bulk archive/restore atomicity | **All-or-nothing transaction** (`max 100` `session_ids`): returns `404` if any ID is outside the user's visible scope and `403` if any ID lacks `can_archive_session` (`owner`, `MANAGER` grant, or `superadmin`) | Prevents partial/inconsistent bulk mutations and blocks unauthorized UUID enumeration. |
| D-03 | Permanent deletion policy (`TBD-08`) | **Two-step audited purge**: `DELETE /api/v1/sessions/{id}/` requires **`Superadmin`** role **and** `session.is_archived == True` (`409 Conflict` if not archived first) | Protects lab/research recordings from accidental one-click permanent loss while providing a clean, audited admin purge path (`SRS §5.3` & `system-architecture.md` §5). |
| D-04 | Time-range explorer UX | Input window in **seconds from session start** (converted to `start_monotonic_us` / `end_monotonic_us` relative to `first_monotonic_us ?? 0`) + `downsample_stride` (`1`, `2`, `5`, `10`) | Human-readable seconds in the UI while preserving exact microsecond monotonic queries on the wire. |

## 6. Preconditions

- Plans 000–005 merged to `dev` across all 3 repos (confirmed).
- Remote branches `origin/feature/session-export-and-lifecycle` (`Motion-Node-API`) and `origin/feature/session-browser-and-export` (`Motion-Node-Web`) exist from latest `dev` (confirmed).

## 7. Implementation Steps

### 7.1 `Motion-Node-API` (`backend/` — `feature/session-export-and-lifecycle`)

1. **Services (`apps/telemetry/services/`):**
   - `sessions.py`:
     - `bulk_archive_or_unarchive_sessions(*, actor, session_ids, action, request=None) -> list[RecordingSession]`: deduplicates `session_ids`, fetches visible sessions via `scope_sessions_for_user(RecordingSession.objects.select_related("device"), actor).filter(pk__in=unique_ids)`, raises `Http404` if `len(found) != len(unique_ids)`, verifies `can_archive_session(actor, s)` for every session (`PermissionDenied` if any fails), applies archive/unarchive inside `transaction.atomic()`, and records `session.bulk_archived` / `session.bulk_unarchived` in `AuditLog`.
     - `permanently_delete_session(*, actor, session, request=None) -> None`: requires `actor.role == UserRole.SUPERADMIN` (`PermissionDenied` otherwise) and `session.is_archived` (`SessionConflictError("Session must be archived before permanent deletion.")` -> `409` otherwise); captures summary (`device_id`, `device_serial`, `batch_count`, `imu_sample_count`, `gnss_sample_count`, `environment_sample_count`), deletes `session` (`CASCADE` removes batches & samples), and records `session.deleted` in `AuditLog`.
   - `export.py` (new):
     - `stream_session_csv(*, session, stream, start_monotonic_us=None, end_monotonic_us=None) -> tuple[str, Iterator[str]]`: yields header row + formatted CSV lines from `.values_list(...).iterator(chunk_size=2000)` ordered by `sequence`, returning sanitized filename `motionnode_<serial>_<shortid>_<stream>.csv`.
     - `stream_session_json(*, session, stream=None, start_monotonic_us=None, end_monotonic_us=None) -> tuple[str, Iterator[str]]`: yields valid JSON object (`session` metadata + requested stream array(s)) incrementally via generator chunks without materializing full lists in RAM, returning filename `motionnode_<serial>_<shortid>.json`.

2. **Serializers, Views & URLs (`apps/telemetry/`):**
   - `serializers.py`: `BulkSessionActionSerializer` (`session_ids`: `ListField(UUIDField(), min_length=1, max_length=100)`, `action`: `ChoiceField(["archive", "unarchive"])`) and `BulkSessionActionResponseSerializer` (`updated_count`, `action`, `sessions`).
   - `views.py`:
     - `SessionListView` (`GET /api/v1/sessions/`): cross-device scoped list with `?device_id=`, `?state=`, `?include_archived=`, `?archived_only=`, `?search=`, `?limit=`.
     - Extend `SessionDetailView` with `DELETE /api/v1/sessions/<uuid:session_id>/` (`IsSuperAdmin`, calls `permanently_delete_session` -> `204 No Content`).
     - `SessionBulkActionView` (`POST /api/v1/sessions/bulk-action/`).
     - `SessionExportView` (`GET /api/v1/sessions/<uuid:session_id>/export/`): `@extend_schema` with `OpenApiParameter`s (`export_format`, `stream`, `start_monotonic_us`, `end_monotonic_us`), returns `StreamingHttpResponse` with `Content-Disposition: attachment; filename="..."`.
   - Wire routes in `apps/telemetry/urls.py` and regenerate `backend/schema.yml`.

3. **Backend tests (`backend/tests/test_session_export_and_lifecycle.py`):**
   - Cross-device `GET /api/v1/sessions/`: owner sees only own sessions, staff sees only granted-device sessions, superadmin sees all; `search`, `state`, `device_id`, `include_archived`, and `archived_only` filters work accurately.
   - Streaming CSV & JSON export: verifies exact headers, unit-preserving numeric values, `Content-Disposition` filename, `start_monotonic_us`..`end_monotonic_us` window filtering, and `404` for unauthorized users.
   - Atomic bulk archive/unarchive: succeeds for owner/`MANAGER` grant/superadmin and writes `AuditLog`; rolls back completely (`0` rows changed) with `403` when a `VIEWER`/`OPERATOR` staff member attempts it or when mixed authorized + view-only sessions are submitted; returns `404` when an invisible `session_id` is included.
   - Two-step permanent delete: `DELETE /api/v1/sessions/{id}/` rejected (`403`) for owner & staff; rejected (`409`) for superadmin when session is not yet archived; succeeds (`204`) once archived, removing `RecordingSession`, `TelemetryBatch`, and typed samples while preserving the `session.deleted` `AuditLog` record.

### 7.2 `Motion-Node-Web` (`frontend/` — `feature/session-browser-and-export`)

1. **OpenAPI sync & API client (`frontend/lib/api/sessions.ts`):**
   - Copy `backend/schema.yml` -> `frontend/schema.yml` and run `npm run gen:api`.
   - Add `listSessions`, `listServerSessions`, `archiveSession`, `unarchiveSession`, `bulkSessionAction`, `deleteSession`, and `downloadSessionExport` in `lib/api/sessions.ts`.

2. **Navigation & `/sessions` Historical Browser (`components/layout/app-shell.tsx`, `app/(app)/sessions/page.tsx`, `loading.tsx`, `components/sessions/sessions-browser.tsx`):**
   - Add `{ href: "/sessions", label: "Sessions" }` to `AppShell`.
   - `SessionsBrowser`:
     - Search input, Device selector, State selector, and Archive view tabs/buttons (`Active`, `Archived`, `All`).
     - Multi-select checkboxes + confirmation dialog for **Archive Selected** / **Restore Selected**.
     - Confirmation dialog for Superadmin **Delete Permanently** on archived rows.

3. **Enhanced `/sessions/[id]` Explorer, Export & Lifecycle (`components/sessions/session-monitor.tsx`):**
   - Add **Time Window & Stride** bar (`Start (s)`, `End (s)`, `Stride`, `Apply Window`, `Reset`) querying `getSessionReadings` over the requested monotonic microsecond range and pausing live polling while a custom window is active.
   - Add **Export** buttons (`IMU CSV`, `GNSS CSV`, `Env CSV`, `JSON`) calling `downloadSessionExport` (passing active time-window bounds if set).
   - Add **Edit Details** (`title`, `notes`) dialog, **Archive / Restore** confirmation dialog, and Superadmin **Delete Permanently** confirmation dialog (when `session.is_archived`).

4. **Frontend tests (`frontend/tests/`):**
   - Update `tests/app-shell.test.tsx` to verify `Sessions` primary nav link renders for all roles.
   - `tests/sessions-browser.test.tsx`: verifies filtering, multi-select bulk archive confirmation dialog calling `bulkSessionAction`, and Superadmin permanent-delete confirmation visibility on archived sessions only.
   - Extend `tests/session-monitor.test.tsx`: verifies applying a time-range window queries `start_monotonic_us` / `end_monotonic_us` and pauses live polling, and clicking `IMU CSV` triggers `downloadSessionExport`.

## 8. Quality Gate (must be observed green)

- **Backend (`backend/`):**
  - `uv run ruff format --check .`
  - `uv run ruff check .`
  - `uv run mypy .`
  - `uv run python manage.py makemigrations --check --dry-run`
  - `uv run python manage.py spectacular --file schema.yml --fail-on-warn`
  - `uv run python manage.py check --deploy --fail-level WARNING` (`config.settings.prod`)
  - `uv run pytest` *(when PostgreSQL is running; CI runs against `postgres:17-alpine`)*
- **Frontend (`frontend/`):**
  - `npm run gen:api` + `git diff --exit-code lib/api/types.d.ts`
  - Delete `.next/`, then `npm run format:check`, `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`
- **Workspace (`Motion-Node`):**
  - `docker compose config -q && docker compose --profile simulator config -q` + tracked-secret check + `git status -uall -s` across touched repos.
