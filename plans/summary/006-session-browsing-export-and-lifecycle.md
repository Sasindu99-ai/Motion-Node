# Plan 006 Summary — Session Browsing, Streaming Data Export & Controlled Bulk Archive/Delete

**Status:** Executed  
**Branches:**
- `Motion-Node-API` (`backend/`): `feature/session-export-and-lifecycle` (Issue `10.`)
- `Motion-Node-Web` (`frontend/`): `feature/session-browser-and-export` (Issue `11.`)
- `Motion-Node` (root): `dev` (docs, SRS, Master Plan, plan archive)

## What Changed

### `Motion-Node-API` (`backend/`)
- `apps/telemetry/services/sessions.py`: Added `bulk_archive_or_unarchive_sessions` (atomic all-or-nothing with `select_for_update(of=("self",))`, deduped IDs, `404` on invisible IDs, `403` before any write when lacking `can_archive_session`, `session.bulk_archived` / `session.bulk_unarchived` `AuditLog` entries) and `permanently_delete_session` (`Superadmin` only -> `403`, must already be archived -> `409 Conflict`, captures session summary in `session.deleted` `AuditLog`, cascades batches and samples).
- `apps/telemetry/services/export.py` (new): Added `stream_session_csv` and `stream_session_json` constant-memory generators over `.values_list(...).iterator(chunk_size=2000)` ordered by `sequence`, sanitized attachment filenames, canonical SI column names, and monotonic microsecond range slicing.
- `apps/telemetry/serializers.py`: Added `BulkSessionActionSerializer` (1–100 UUIDs, `archive` | `unarchive`) and `BulkSessionActionResponseSerializer`.
- `apps/telemetry/views.py` & `apps/telemetry/urls.py`: Added `SessionListView` (`GET /api/v1/sessions/` with `device_id`, `state`, `include_archived`, `archived_only`, `search`, `limit`), `SessionBulkActionView` (`POST /api/v1/sessions/bulk-action/`), `SessionExportView` (`GET /api/v1/sessions/{session_id}/export/` using `?export_format=csv|json` to avoid DRF's reserved `?format=` override), and `DELETE /api/v1/sessions/{session_id}/` on `SessionDetailView` guarded by `IsSuperAdmin`.
- `schema.yml`: Regenerated OpenAPI schema with zero warnings.
- `tests/test_session_export_and_lifecycle.py` (new): Covers cross-device list scoping/filters, streaming CSV/JSON exports + window slicing + `404`, atomic bulk archive/unarchive + `403`/`404` rollback, and two-step permanent delete (`403`, `409`, `204` + cascade + `AuditLog`).

### `Motion-Node-Web` (`frontend/`)
- `schema.yml` & `lib/api/types.d.ts`: Synced byte-for-byte with `backend/schema.yml` (SHA-256 `FC12097ACA2EA9C47FF9D8050D2F86EDDE2852F588C42F8AF98AC4F23AA5AB3B`) and regenerated TypeScript types.
- `.prettierignore`: Added `schema.yml` so Prettier never reformats the synced OpenAPI artifact.
- `lib/api/client.ts`: Added `apiDownload` helper (centralized credentialed `fetch`, `ApiError` parsing, `Content-Disposition` filename extraction).
- `lib/api/sessions.ts`: Added `listSessions`, `listServerSessions`, `archiveSession`, `unarchiveSession`, `bulkSessionAction`, `deleteSession`, and `downloadSessionExport`.
- `components/layout/app-shell.tsx`: Added `Sessions` (`/sessions`) primary nav link for all authenticated roles.
- `app/(app)/sessions/page.tsx`, `app/(app)/sessions/loading.tsx`, & `components/sessions/sessions-browser.tsx` (new): Cross-device session browser with search, device/state filters, `Active` / `Archived` / `All` toggle, multi-select bulk archive/restore confirmation dialog, and Superadmin confirmation-gated permanent delete on archived rows.
- `app/(app)/sessions/[id]/page.tsx` & `components/sessions/session-monitor.tsx`: Passed `currentUserRole`, added archived banner, Time Window & Stride explorer (`Start (s)`, `End (s)`, `Stride` `1x`/`2x`/`5x`/`10x`, pausing live polling while active), Export toolbar (`IMU CSV`, `GNSS CSV`, `Env CSV`, `JSON`), Edit Details dialog (`title`/`notes`), Archive/Restore confirmation dialog, and Superadmin Delete Permanently confirmation dialog (redirects to `/sessions`).
- `tests/app-shell.test.tsx`, `tests/session-monitor.test.tsx`, & `tests/sessions-browser.test.tsx` (new): Verified `Sessions` nav link, filtering, confirmation-gated bulk archive, Superadmin-only permanent delete visibility on archived rows, time-window + stride queries, and CSV export trigger.

### `Motion-Node` (root)
- `docs/SRS.md`: Added `FR-33` (streaming unit-preserving export, atomic bulk archive, two-step audited admin purge).
- `plans/MASTER_PLAN.md`: Recorded Plan `006` as `Executed` and Issues `10.`–`11.` as `In Review (pending PR)`.
- `plans/executed/006-session-browsing-export-and-lifecycle.md`: Archived executed plan.

## Verification Results

### Backend (`Motion-Node-API` — `feature/session-export-and-lifecycle`)
- `uv run ruff format --check .` — passed (`71 files already formatted`)
- `uv run ruff check .` — passed (`All checks passed!`)
- `uv run mypy .` — passed (`Success: no issues found in 69 source files`)
- `uv run python manage.py makemigrations --check --dry-run` — passed (`No changes detected`)
- `uv run python manage.py spectacular --file schema.yml --fail-on-warn` — passed (0 warnings)
- `uv run python manage.py check --deploy --fail-level WARNING` (`config.settings.prod`) — passed (`System check identified no issues (0 silenced).`)
- `uv run pytest -v` (against temporary `postgres:17-alpine` container, removed afterwards) — passed (**`22 passed in 23.59s`**)

### Frontend (`Motion-Node-Web` — `feature/session-browser-and-export`)
- `npm run gen:api` — passed (`145.1ms`), byte-for-byte `schema.yml` SHA-256 match with `backend/schema.yml`
- `npm run format:check` — passed (`All matched files use Prettier code style!`)
- `npm run lint` — passed (0 errors, 0 warnings)
- `npm run typecheck` — passed (0 errors)
- `npm test` — passed (**`10 test files passed (10), 23 tests passed (23)`**)
- `npm run build` — passed (routes `/sessions` and `/sessions/[id]` built cleanly)

### Workspace (`Motion-Node` — `dev`)
- `docker compose config -q && docker compose --profile simulator config -q` (temporary `.env` copied from `.env.example` and removed immediately after) — passed (`COMPOSE_EXIT=0`).

## Follow-ups
- Plan `007`: Production VPS Dockerfiles, Nginx reverse-proxy config, and `prod` CD pipelines for `Motion-Node-API` and `Motion-Node-Web`.
- Plan `008+`: ESP32-C3 ESP-IDF firmware aligned with the v1 telemetry contract.
