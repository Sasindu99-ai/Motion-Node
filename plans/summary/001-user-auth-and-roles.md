# Plan 001 Summary — User Authentication, Roles & Server-Side Authorization Foundation

**Status:** Executed (pending `pytest` with live PostgreSQL & manual PRs)  
**Date:** 2026-12-25  
**Branches:**
- `Motion-Node-API` (`backend/`): `feature/user-auth-and-roles`
- `Motion-Node-Web` (`frontend/`): `feature/auth-and-nav-shell`
- `Motion-Node` (root): `dev` (SRS, Master Plan, Plan 001 archival)

## Changes Implemented

### 1. `Motion-Node-API` (`feature/user-auth-and-roles`)
- Added `django-cors-headers` and configured credentialed CORS, CSRF trusted origins, `SessionAuthentication`, `ScopedRateThrottle` (`login`: `10/min` default), and `HttpOnly` / `SameSite=Lax` cookie settings in `config/settings/base.py` + `.env.example`.
- Extended `accounts.User` with `UserRole` (`user`, `staff`, `superadmin`), `UserManager` email normalization + `create_superuser` defaulting to `superadmin`, and append-only `AuditLog` (`0002_user_role_auditlog.py`).
- Added `apps/accounts/services/` (`audit.py`, `auth.py`, `users.py`, `authorization.py`), `apps/accounts/permissions.py` (`IsSuperAdmin`, `IsStaffOrSuperAdmin`), serializers, CBV views, and URLs:
  - `/api/v1/auth/{csrf,login,logout,me,password}/`
  - `/api/v1/users/` and `/api/v1/users/{id}/` (Superadmin-only, with self-lockout guard and immediate session revocation on deactivation/role change).
- Regenerated `schema.yml` and added `tests/test_auth_and_roles.py`.

### 2. `Motion-Node-Web` (`feature/auth-and-nav-shell`)
- Synced `schema.yml`, installed `openapi-typescript`, added `npm run gen:api` (`lib/api/types.d.ts`), and added OpenAPI type-drift check to `.github/workflows/ci.yml`.
- Added `shadcn/ui` primitives (`input`, `label`, `table`, `dialog`, `select`, `separator`, `alert`).
- Updated `lib/api/client.ts` (`credentials: "include"`, automatic `X-CSRFToken` on mutating calls, `ApiError` decoding, `serverApiFetch`) and added `lib/api/auth.ts`, `lib/api/users.ts`, `lib/auth/redirect.ts`.
- Added Next.js 16 `proxy.ts`, `/login`, `app/(app)/layout.tsx` + `AppShell` (role-aware nav), `/dashboard`, `/account` (password change), and `/admin/users` (Superadmin user management + `403` state).
- Added Vitest tests in `tests/{redirect.test.ts,client-csrf.test.ts,login-form.test.tsx,app-shell.test.tsx}`.

## Verification Results
- **Backend (`Motion-Node-API`):** `ruff format --check .`, `ruff check .`, `mypy .` (33 files), `spectacular --file schema.yml --fail-on-warn`, `makemigrations --check --dry-run` (no changes), and `check --deploy --fail-level WARNING` (`prod` settings, 0 issues) all passed. `pytest` was not run locally because Docker Desktop / PostgreSQL was not running; CI runs `pytest` against `postgres:17-alpine`.
- **Frontend (`Motion-Node-Web`):** `npm run gen:api`, `npm run lint`, `npm run format:check`, `npm run typecheck`, `npm test` (5 files, 12/12 passed), and `npm run build` all passed.
