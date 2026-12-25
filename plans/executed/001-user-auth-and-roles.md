# Plan 001 — User Authentication, Roles & Server-Side Authorization Foundation

**Status:** Executed
**Repos:** `Motion-Node-API` (`backend/`), `Motion-Node-Web` (`frontend/`), plus planning/SRS docs in `Motion-Node`

## 1. Objective

Establish secure human-user authentication, explicit user roles (`user`, `staff`, `superadmin`), server-side DRF authorization primitives, administrative user management with append-only audit logging, and a responsive Next.js App Router login + role-aware dashboard shell.

After this plan:
- Human users can sign in with email + password, inspect their profile, change their password, and sign out cleanly with immediate server-side session revocation.
- Superadmins can create users, assign/change roles, and activate/deactivate accounts via `/api/v1/users/` and `/admin/users`, with every administrative mutation recorded in `AuditLog`.
- Reusable DRF permission classes and authorization service hooks are in place for Plan 002 (device registry & staff grants) while keeping human authentication strictly separated from future per-device credentials.

## 2. Scope

**In scope**
- **Backend (`Motion-Node-API`):**
  - Extend `accounts.User` with explicit `role` (`user`, `staff`, `superadmin`), case-insensitive normalized `email`, and synchronization helpers so `createsuperuser` defaults to `role="superadmin"`.
  - DB-backed Django `SessionAuthentication` + CSRF protection + `django-cors-headers` configured for credentialed requests from `Motion-Node-Web` (`localhost:3000` in dev; env-configured domain in prod).
  - Auth endpoints under `/api/v1/auth/`: `GET csrf/`, `POST login/` (rate-limited), `POST logout/`, `GET me/`, `POST password/`.
  - Superadmin user-management endpoints under `/api/v1/users/`: `GET /` (list), `POST /` (create user), `GET /{id}/`, `PATCH /{id}/` (update name, role, `is_active`, with self-lockout protection so a superadmin cannot deactivate or demote themselves).
  - Append-only `AuditLog` model (`apps.core` or `apps.accounts`) recording user creation, role changes, activation/deactivation, and password changes.
  - Central DRF permission classes (`IsSuperAdmin`, `IsStaffOrSuperAdmin`, `IsActiveAuthenticated`) and `apps/accounts/services/` authorization & user-management services.
  - Regenerated `schema.yml` + unit/API/permission/throttling/CSRF tests.
- **Frontend (`Motion-Node-Web`):**
  - Copy `schema.yml` and add `openapi-typescript` (`npm run gen:api`) producing `lib/api/types.d.ts` with CI drift verification.
  - Upgrade `lib/api/client.ts` for `credentials: "include"`, automatic CSRF token handling on mutating requests, structured error decoding, and SSR cookie forwarding.
  - Add `lib/api/auth.ts` and `lib/api/users.ts`.
  - Public `/login` page (email/password form, error alert, safe `?next=` redirect validation, API health indicator).
  - Protected `app/(app)/layout.tsx` shell verifying `getMe()` on the server, displaying user identity + role badge + sign-out button, and rendering role-aware navigation (`/dashboard`, `/account`, and Superadmin-only `/admin/users`).
  - Next.js 16 `proxy.ts` (non-deprecated replacement for `middleware.ts`) for fast cookie-presence redirect on protected routes, backed by authoritative `getMe()` check in `app/(app)/layout.tsx`.
  - `/dashboard` overview shell, `/account` profile & password-change page, and `/admin/users` user-management table + create/edit dialogs (with explicit `403` access-denied state if visited by `user` or `staff`).
  - Vitest tests covering login, open-redirect protection, CSRF client behavior, role-aware nav rendering, and non-superadmin access denial.

**Out of scope** (deferred to later plans)
- Per-device authentication (`DeviceTokenAuthentication`), `Device`, `DeviceModel`, and `DeviceAccess` tables (Plan 002).
- Recording sessions and telemetry batch ingestion (Plan 003).
- Self-service email password reset / SMTP delivery (can be added later once an email provider is configured; superadmins can reset/manage users for the prototype).
- Social OAuth / OTP login.

## 3. Issues & Branches

| No. | Issue title | Repo | Branch |
|---|---|---|---|
| 4. | User authentication, roles, and server-side authorization foundation | `Motion-Node-API` | `feature/user-auth-and-roles` |
| 5. | Authentication UI, session handling, and role-aware navigation shell | `Motion-Node-Web` | `feature/auth-and-nav-shell` |

Cross-reference: link issues 4 and 5 in their descriptions (`Related: Sasindu99-ai/Motion-Node-API#<n>` / `Motion-Node-Web#<n>`).

## 4. SRS Traceability

| Requirement | Satisfied by |
|---|---|
| FR-01 (secure login and logout) | `/api/v1/auth/login/`, `/api/v1/auth/logout/`, DB-backed `HttpOnly` session cookies + CSRF, `/login` UI & sign-out action |
| FR-02 (role-based permissions for `user`, `staff`, `superadmin`) | `User.role` enum, `IsSuperAdmin` / `IsStaffOrSuperAdmin` DRF permissions, server-enforced `/api/v1/users/` |
| FR-07 (superadmin administration subject to audit controls) | Superadmin `/api/v1/users/` CRUD + append-only `AuditLog` |
| FR-29 (new — superadmin user & role management with audit log) | `/api/v1/users/`, `/admin/users`, self-demotion/deactivation guard, `AuditLog` |
| NFR-04 / §7 (secure cookie/CORS/CSRF settings, no secrets in client) | `HttpOnly` session cookie, `Secure` in prod, `SameSite=Lax`, explicit `CORS_ALLOWED_ORIGINS` & `CSRF_TRUSTED_ORIGINS` |
| NFR-05 (server-side API authorization) | DRF permission classes + service-layer checks; frontend nav hiding is UX only |
| NFR-11 (responsive desktop & mobile UI) | Responsive shadcn/ui login, sidebar/header shell, and user management views |
| NFR-20 (new — auth rate limiting & anti-enumeration) | Configurable DRF throttle on `login/` + generic `"Invalid email or password."` with constant-time password check |

## 5. Decisions

Recommended defaults below — confirm or adjust before execution.

| ID | Decision | Recommended default | Why |
|---|---|---|---|
| D-01 | Human auth transport | **Django DB-backed `SessionAuthentication` + CSRF** (`HttpOnly` session cookie, `SameSite=Lax`, `Secure` in prod; `COOKIE_DOMAIN` env for subdomain prod) | Built into Django/DRF; zero JWT refresh race conditions across browser tabs; instant server-side revocation on logout, password change, or user deactivation; cleanly separate from Plan 002 device tokens. |
| D-02 | Login identifier | **Email (case-insensitive) + password** (`username` auto-populated or kept internal; `email` normalized lowercase) | Matches `User.email` uniqueness from Plan 000 and standard dashboard UX. |
| D-03 | Account creation policy | **Superadmin-provisioned only** (`POST /api/v1/users/`); no public self-registration endpoint | Prevents random public signups on the internet-facing lab VPS; fits university/engineering team workflow. |
| D-04 | Role representation | **`User.role` (`user`, `staff`, `superadmin`)** + retain Django `Groups` for future staff clearance groups (`TBD-07`) | Simple, explicit 3-role checks now while keeping `Groups` ready for group-based `DeviceAccess` in Plan 002. `staff` role does **not** grant Django `/admin/` access unless `is_staff=True` is explicitly set. |
| D-05 | Login rate limit | **DRF `ScopedRateThrottle` (`login`: `10/min` default, env-overridable)** | Protects `/api/v1/auth/login/` against brute force without adding Redis yet. |
| D-06 | OpenAPI type sync | Copy `backend/schema.yml` -> `frontend/schema.yml` and generate `frontend/lib/api/types.d.ts` via `openapi-typescript` | Keeps `Motion-Node-Web` CI self-contained as an independent repo while preventing API type drift. |
| D-07 | Next.js 16 route guard | **`app/(app)/layout.tsx` server `getMe()` check** (authoritative) + lightweight `proxy.ts` cookie-presence redirect | Follows Next.js 16 `proxy.ts` (replacing deprecated `middleware.ts`) while ensuring revoked cookies never render protected pages. |
| D-08 | `Motion-Node` root docs commit | Commit Plan 001 archival + SRS/Master Plan updates directly to `Motion-Node` `dev` (or via a branch if preferred) | No simulator/firmware/infra code changes in `Motion-Node` in this slice. |

## 6. Preconditions

- Plan 000 merged to `dev` across all 3 repos (confirmed).
- Remote branches `origin/feature/user-auth-and-roles` (`Motion-Node-API`) and `origin/feature/auth-and-nav-shell` (`Motion-Node-Web`) exist from latest `dev` (confirmed).

## 7. Implementation Steps

### 7.1 `Motion-Node-API` (`backend/` — `feature/user-auth-and-roles`)

1. **Dependencies & settings:**
   - `uv add django-cors-headers` (only new package; required for browser credentialed requests across `:3000` -> `:8000` and `yourdomain.com` -> `api.yourdomain.com`).
   - Update `config/settings/base.py`:
     - Add `"corsheaders"` to `INSTALLED_APPS` and `"corsheaders.middleware.CorsMiddleware"` above `CommonMiddleware`.
     - Configure `CORS_ALLOW_CREDENTIALS = True`, `CORS_ALLOWED_ORIGINS` (default `["http://localhost:3000", "http://127.0.0.1:3000"]`), `CSRF_TRUSTED_ORIGINS` (matching default).
     - Session/CSRF cookie settings: `SESSION_COOKIE_HTTPONLY = True`, `SESSION_COOKIE_SAMESITE = "Lax"`, `CSRF_COOKIE_SAMESITE = "Lax"`, optional `SESSION_COOKIE_DOMAIN` / `CSRF_COOKIE_DOMAIN` from `COOKIE_DOMAIN` env var (unset/None in local dev).
     - `REST_FRAMEWORK`: `DEFAULT_AUTHENTICATION_CLASSES = ["rest_framework.authentication.SessionAuthentication"]`, `DEFAULT_THROTTLE_CLASSES = ["rest_framework.throttling.ScopedRateThrottle"]`, `DEFAULT_THROTTLE_RATES = {"login": env("AUTH_LOGIN_THROTTLE_RATE", default="10/min")}`.
   - Update `backend/.env.example` with `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, and optional `COOKIE_DOMAIN`.

2. **User model, manager & audit log (`apps/accounts`):**
   - Add `UserRole(models.TextChoices)`: `USER = "user"`, `STAFF = "staff"`, `SUPERADMIN = "superadmin"`.
   - Add `role = models.CharField(max_length=20, choices=UserRole.choices, default=UserRole.USER, db_index=True)` on `accounts.User`.
   - Normalize `email = email.strip().lower()` in custom `UserManager` and `User.save()` / `clean()`. Override `create_superuser` so `role` defaults to `UserRole.SUPERADMIN`.
   - Add `AuditLog` model in `apps/accounts/models.py`:
     - `id` (BigAutoField), `actor` (FK to `User`, `SET_NULL`, nullable), `action` (CharField, indexed, e.g. `user.created`, `user.updated`, `auth.password_changed`), `target_type` (CharField), `target_id` (CharField), `metadata` (JSONField, default `dict`, never storing passwords/tokens), `ip_address` (GenericIPAddressField, nullable), `created_at` (DateTimeField `auto_now_add=True`, indexed).
     - Explicit `Meta.ordering = ["-created_at", "-id"]`.
   - Generate migration `0002_user_role_auditlog.py`.

3. **Services (`apps/accounts/services/`):**
   - `audit.py`: `record_audit_event(*, actor, action, target_type, target_id, metadata=None, request=None) -> AuditLog`.
   - `auth.py`:
     - `authenticate_by_email(*, request, email, password) -> User`: normalizes email; if no user matches, runs `Hasher().encode(...)` / `check_password` dummy work to prevent timing enumeration; rejects `is_active=False` with the same generic error; calls `django.contrib.auth.login(request, user)`.
     - `change_user_password(*, request, user, current_password, new_password) -> None`: verifies `current_password`, runs `validate_password(new_password, user)`, sets password, calls `update_session_auth_hash(request, user)` so current session stays valid while invalidating stale hashes, logs `auth.password_changed`.
   - `users.py`:
     - `create_managed_user(*, actor, email, password, first_name="", last_name="", role=UserRole.USER, request=None) -> User`: auto-derives unique `username` if omitted, validates password, saves user, logs `user.created`.
     - `update_managed_user(*, actor, target_user, data, request=None) -> User`: forbids `actor.id == target_user.id` when deactivating (`is_active=False`) or demoting from `SUPERADMIN`; saves changes; if `is_active` became `False` or `role` changed, deletes active `Session` rows for `target_user` so revocation is immediate; logs `user.updated` with changed field summary.
   - `authorization.py`: helper predicates `is_superadmin(user)`, `is_staff_or_superadmin(user)` (ready for `scope_devices_for_user` in Plan 002).

4. **Permissions, Serializers & Views (`apps/accounts/`):**
   - `permissions.py`: `IsSuperAdmin`, `IsStaffOrSuperAdmin`.
   - `serializers.py`: `UserSerializer` (id, email, first_name, last_name, role, is_active, date_joined, last_login), `LoginSerializer`, `CsrfSerializer`, `PasswordChangeSerializer`, `ManagedUserCreateSerializer`, `ManagedUserUpdateSerializer`.
   - `views.py` (DRF CBVs with `@extend_schema` annotations):
     - `GET /api/v1/auth/csrf/` (`AllowAny`, sets CSRF cookie and returns `{"csrf_token": ...}`).
     - `POST /api/v1/auth/login/` (`AllowAny`, `throttle_scope = "login"`, returns `{ "user": UserSerializer, "csrf_token": ... }`).
     - `POST /api/v1/auth/logout/` (`IsAuthenticated`, calls `logout(request)` -> `204 No Content`).
     - `GET /api/v1/auth/me/` (`IsAuthenticated`, returns `UserSerializer`).
     - `POST /api/v1/auth/password/` (`IsAuthenticated`, changes password -> `204 No Content`).
     - `GET, POST /api/v1/users/` (`IsSuperAdmin`, paginated list & user creation).
     - `GET, PATCH /api/v1/users/{id}/` (`IsSuperAdmin`, retrieve & update user).
   - Wire `path("api/v1/", include("apps.accounts.urls"))` in `config/urls.py` and regenerate `schema.yml`.

5. **Backend tests (`backend/tests/test_auth_and_roles.py`):**
   - Login success (case-insensitive email), wrong password -> `400`/`401` generic message, unknown email -> same generic message, inactive user -> rejected.
   - Logout invalidates session (`GET /api/v1/auth/me/` returns `401`/`403`).
   - Login throttling returns `429` once threshold exceeded.
   - Password change validates strength, rejects wrong current password, keeps current session valid, writes `AuditLog`.
   - Role permissions: `user` and `staff` receive `403` on `GET/POST/PATCH /api/v1/users/`; `superadmin` succeeds.
   - Self-lockout guard: `superadmin` cannot deactivate or demote their own account (`400`).
   - Deactivating a user immediately invalidates their existing session and records an `AuditLog` entry (verifying no password appears in `AuditLog.metadata`).

### 7.2 `Motion-Node-Web` (`frontend/` — `feature/auth-and-nav-shell`)

1. **Dependencies, OpenAPI types & UI primitives:**
   - Copy `backend/schema.yml` -> `frontend/schema.yml`.
   - `npm install -D openapi-typescript` and add `"gen:api": "openapi-typescript schema.yml -o lib/api/types.d.ts"` to `package.json` (plus CI drift check in `frontend/.github/workflows/ci.yml`).
   - Add official shadcn/ui primitives: `npx shadcn@latest add input label table dialog select separator alert`.

2. **API client & resource modules (`frontend/lib/api/`):**
   - `lib/api/client.ts`:
     - Always pass `credentials: "include"` on browser requests.
     - Structured `ApiError` carrying `status`, `detail`, and `fieldErrors`.
     - For mutating methods (`POST`, `PUT`, `PATCH`, `DELETE`), automatically ensure a CSRF token (cached in module state from `/auth/csrf/` or `/auth/login/`, refreshed once if missing) and attach `X-CSRFToken`.
     - Server-side `serverApiFetch` helper reading `cookies()` from `next/headers` to forward `Cookie` header during SSR.
   - `lib/api/auth.ts`: `getCsrf()`, `login()`, `logout()`, `getMe()`, `getServerMe()`, `changePassword()`.
   - `lib/api/users.ts`: `listUsers()`, `createUser()`, `updateUser()`.
   - `lib/auth/redirect.ts`: `sanitizeNextPath(next)` allowing only single-slash internal paths (`/^\/(?!\/)/`), defaulting to `"/dashboard"`.

3. **Routing, `proxy.ts` & Role-Aware Shell (`frontend/app/` & `components/`):**
   - `proxy.ts` (Next.js 16): if visiting `/dashboard`, `/account`, or `/admin/:path*` without a `sessionid` cookie, redirect to `/login?next=<encoded-path>`.
   - `app/page.tsx`: check `getServerMe()`; redirect to `/dashboard` if authenticated, else `/login`.
   - `app/login/page.tsx` + `components/auth/login-form.tsx`: email/password card, accessible labels, inline error alert, loading state, API health badge in footer.
   - `app/(app)/layout.tsx` + `components/layout/app-shell.tsx`:
     - Calls `getServerMe()`; if null (expired/revoked session), redirects to `/login`.
     - Responsive header + navigation bar/sidebar showing:
       - `Overview` (`/dashboard`)
       - `Account` (`/account`)
       - `Users` (`/admin/users`) — rendered **only when `user.role === "superadmin"`**
     - Displays user's name/email, role `Badge`, and `Sign out` button (calls `logout()` then `router.replace("/login")` + `router.refresh()`).
   - `app/(app)/dashboard/page.tsx`: role-aware welcome overview, live API health card, and upcoming Device Registry / Recording Sessions cards.
   - `app/(app)/account/page.tsx`: read-only account info + change-password form with success/error feedback.
   - `app/(app)/admin/users/page.tsx` + `components/admin/users-manager.tsx`:
     - Server check: if `user.role !== "superadmin"`, renders an explicit `403 Access Denied` card (never calls admin mutations).
     - Superadmin view: users table (email, name, role badge, active status badge, joined date), "New User" dialog, role selector, and active/deactivate confirmation dialog (disabled on the current superadmin's own row).

4. **Frontend tests (`frontend/tests/`):**
   - `tests/redirect.test.ts`: `sanitizeNextPath` blocks `https://evil.com`, `//evil.com`, `javascript:...`, allows `/dashboard` and `/admin/users`.
   - `tests/client-csrf.test.ts`: `apiFetch` fetches CSRF token and sends `X-CSRFToken` + `credentials: "include"` on `POST`, decodes field validation errors.
   - `tests/login-form.test.tsx`: submits credentials, renders invalid-credentials alert on `400`/`401`, disables button while submitting.
   - `tests/app-shell.test.tsx`: shows `Users` link only for `superadmin`, hides it for `user` and `staff`, triggers `logout` on sign-out click.

## 8. Quality Gate (must be observed green)

- **Backend (`backend/`):**
  - `uv run ruff check .`
  - `uv run ruff format --check .`
  - `uv run mypy .`
  - `uv run python manage.py makemigrations --check --dry-run`
  - `uv run pytest` *(requires local PostgreSQL running via `docker compose up -d db`)*
  - `uv run python manage.py spectacular --file schema.yml --fail-on-warn`
  - `uv run python manage.py check --deploy --fail-level WARNING` (with `prod` settings)
- **Frontend (`frontend/`):**
  - `npm run gen:api` (no diff in `lib/api/types.d.ts`)
  - `npm run lint`
  - `npm run format:check`
  - `npm run typecheck`
  - `npm test`
  - `npm run build`
