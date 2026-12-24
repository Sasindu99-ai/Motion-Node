# Plan 000 — Workspace & Repository Baselines

**Status:** Executed
**Repos:** `Motion-Node`, `Motion-Node-API`, `Motion-Node-Web`

## 1. Objective

Bring all three repositories from empty to a runnable, testable, CI-checked baseline so every later plan only adds features, not scaffolding:

- local PostgreSQL via Docker Compose from the workspace root;
- Django + DRF project serving `GET /api/v1/health/` (with DB check) and a custom user model in the first migration;
- Next.js App Router shell with Tailwind + shadcn/ui and a typed API client;
- `.env.example` per repo, line-ending normalization, PR templates;
- GitHub Actions CI on every PR/push to `dev` and `main` in each repo.

## 2. Scope

**In scope**
- Root: `compose.yaml` (PostgreSQL only), `.env.example`, `.gitattributes`, `.editorconfig`, `Makefile` (convenience targets), `docs/development/local-setup.md`, `.github/workflows/ci.yml`, `.github/pull_request_template.md`.
- Backend: project skeleton, settings split, `accounts.User` (custom, minimal), `core` health endpoint, OpenAPI schema, tooling (ruff, mypy, pytest), CI.
- Frontend: Next.js scaffold, Tailwind, shadcn/ui init, `lib/api/` client, placeholder home page showing API health, tooling (ESLint, Prettier, Vitest), CI.

**Out of scope** (later plans)
- Authentication flows, roles, CORS (Plan 001) · device/session/telemetry models (002–003) · simulator (004) · Dockerfiles, CD, VPS (007) · firmware (008+).

## 3. Issues & Branches

| No. | Issue title | Repo | Branch |
|---|---|---|---|
| 1. | Workspace baseline: local PostgreSQL compose, env template and workspace CI | `Motion-Node` | `feature/workspace-baseline` |
| 2. | Backend baseline: Django + DRF skeleton with health endpoint and CI | `Motion-Node-API` | `feature/backend-baseline` |
| 3. | Frontend baseline: Next.js + Tailwind + shadcn/ui shell and CI | `Motion-Node-Web` | `feature/frontend-baseline` |

Cross-reference: issue 2 and 3 bodies link issue 1 (`Related: Sasindu99-ai/Motion-Node#<n>`).

## 4. SRS Traceability

| Requirement | Satisfied by |
|---|---|
| NFR-04 (secrets outside Git; private DB) | `.gitignore`/`.env.example` in each repo; DB port bound to `127.0.0.1` |
| NFR-10 (testable before hardware) | runnable local stack + test harnesses |
| NFR-18 (new) CI on every PR to `dev`/`main` | per-repo `ci.yml` |
| NFR-19 (new) reproducible local setup | `docs/development/local-setup.md`, `compose.yaml`, `Makefile` |
| Acceptance §10.8 (CI passes, local Compose workflow) | all of the above |

## 5. Decisions

Recommended defaults below — confirm or change before execution.

| ID | Decision | Recommended default | Why |
|---|---|---|---|
| D-01 | Python toolchain | **Python 3.12 + `uv`** (`pyproject.toml` + `uv.lock`) | `uv` is already installed and used in BIOM; no system Python on this machine. |
| D-02 | Django version | **Django 5.2 LTS**, DRF, drf-spectacular, django-environ, psycopg 3 | LTS support window covers the project. |
| D-03 | Custom user in 000 | **Yes** — minimal `accounts.User(AbstractUser)` with unique email; login flow in 001 | Swapping `AUTH_USER_MODEL` after first migration is painful. |
| D-04 | Server timezone | **`TIME_ZONE="UTC"`, `USE_TZ=True`**; UI renders local time | Telemetry is UTC/monotonic; avoids DST/offset bugs. |
| D-05 | DRF default permission | **`IsAuthenticated`** globally; health is `AllowAny` | Secure by default. |
| D-06 | PostgreSQL version | **`postgres:17-alpine`** locally and in CI | Current stable major; same in CI and dev. |
| D-07 | Node / package manager | **Node 24 LTS + npm** | Matches installed Node; npm used in UniLink. |
| D-08 | Next.js layout | App Router, TS strict, **no `src/`**, `output: "standalone"` | Standalone output is ready for the later Docker image. |
| D-09 | Frontend tests | **Vitest + Testing Library (jsdom)**; Playwright deferred | Smallest useful harness. |
| D-10 | Root `Makefile` | **Yes** (GNU Make 3.81 is installed); each command also documented as raw `uv`/`npm` | Convenience without lock-in on Windows. |
| D-11 | Workspace CI content | `docker compose config` validation + a "no tracked `.env`/keys" guard | Cheap checks until simulator/firmware exist. |
| D-12 | Secret scanning | Enable GitHub **secret scanning + push protection** in repo settings (manual) instead of adding a CI tool | Built-in, free for public repos, no dependency. |
| D-13 | Commit `schema.yml` | **Yes**, CI fails on drift | Frontend types will be generated from it from Plan 001. |

## 6. Preconditions

- Issues 1–3 exist; branches above exist on the remotes (confirmed 2026-12-25).
- Docker Desktop, `uv`, Node 24, Git available locally (confirmed).

## 7. Implementation Steps

### 7.1 `Motion-Node` — `feature/workspace-baseline`
1. `.gitattributes` (`* text=auto eol=lf`, binary types) and `.editorconfig`.
2. `compose.yaml`: service `db` (`postgres:17-alpine`), env from root `.env`, named volume `motionnode_pgdata`, healthcheck `pg_isready`, port `127.0.0.1:5432:5432` only.
3. `.env.example`: `POSTGRES_DB=motionnode`, `POSTGRES_USER=motionnode`, `POSTGRES_PASSWORD=change-me-local-only`.
4. `Makefile`: `db-up`, `db-down`, `db-logs`, `backend-install`, `backend-dev`, `backend-test`, `frontend-install`, `frontend-dev`, `frontend-test`, `verify` (runs both repos' gates).
5. `docs/development/local-setup.md`: prerequisites, clone layout (3 repos), env copy, start DB, run backend/frontend, run tests.
6. `.github/workflows/ci.yml` (PR/push to `dev`,`main`): `cp .env.example .env && docker compose config -q`; fail if any tracked file matches `.env`, `*.pem`, `*.key`.
7. `.github/pull_request_template.md` (summary, `Closes #`, checks run, docs updated, secrets checklist).
8. Update `README.md` (quick start link) and `docs/architecture/system-architecture.md` §9 if needed.

### 7.2 `Motion-Node-API` — `feature/backend-baseline`
1. `uv init` → `pyproject.toml`, `.python-version` (3.12), `uv.lock`. Deps: `django~=5.2`, `djangorestframework`, `drf-spectacular`, `django-environ`, `psycopg[binary]`. Dev group: `ruff`, `mypy`, `django-stubs`, `djangorestframework-stubs`, `pytest`, `pytest-django`, `pytest-cov`.
2. Layout:
   ```text
   manage.py
   config/settings/{base,dev,test,prod}.py, urls.py, wsgi.py, asgi.py
   apps/core/      # health view, (future) shared utilities
   apps/accounts/  # custom User
   tests/
   ```
3. Settings: env-driven (`SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `DATABASE_URL`), D-04, D-05, `DEFAULT_AUTO_FIELD=BigAutoField`, DRF + spectacular config. `prod.py`: HSTS, secure cookies, SSL redirect, `X-Forwarded-Proto` trust, so `check --deploy` is clean.
4. `accounts.User(AbstractUser)`: `email` unique; registered in admin; initial migration.
5. `GET /api/v1/health/` → `200 {"status":"ok","database":"ok"}`; `503 {"status":"degraded","database":"unavailable"}` when DB check fails. Schema at `/api/v1/schema/` (Swagger UI only when `DEBUG`).
6. `schema.yml` generated and committed.
7. Tests: health ok, health with DB failure (mocked) → 503, user model email uniqueness, settings sanity (`AUTH_USER_MODEL`, UTC).
8. `.env.example`, `.gitignore`, `.gitattributes`, `README.md` (commands), `.github/pull_request_template.md`.
9. `.github/workflows/ci.yml` (PR/push to `dev`,`main`): Postgres 17 service → `uv sync --locked` → ruff check → ruff format --check → mypy → `makemigrations --check --dry-run` → pytest → schema drift check → `check --deploy --fail-level WARNING` with `prod` settings and dummy CI env.

### 7.3 `Motion-Node-Web` — `feature/frontend-baseline`
1. `create-next-app` (TS, ESLint, Tailwind, App Router, npm, no `src/`, import alias `@/*`); `engines.node >=24`, `.nvmrc`.
2. `next.config.ts`: `output: "standalone"`.
3. `shadcn` init (neutral theme) + `button`, `card`, `badge`.
4. `lib/api/client.ts`: base URL from `NEXT_PUBLIC_API_BASE_URL`, JSON fetch helper with typed error; `lib/api/health.ts`: `getHealth()`.
5. `app/page.tsx`: MotionNode placeholder; server component calls `getHealth()` (`cache: "no-store"`) and shows an "API online / unreachable" badge without crashing when the API is down.
6. Tooling scripts: `lint`, `format`, `format:check` (Prettier + tailwind plugin), `typecheck` (`tsc --noEmit`), `test` (Vitest).
7. Tests: API client success/error handling (mocked `fetch`), health badge renders both states.
8. `.env.example` (`NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1`), `.gitignore`, `.gitattributes`, `README.md`, `.github/pull_request_template.md`.
9. `.github/workflows/ci.yml` (PR/push to `dev`,`main`): Node 24 → `npm ci` → lint → format:check → typecheck → test → build.

## 8. Quality Gate (must be observed green)

- Root: `docker compose config -q`; `docker compose up -d db` healthy.
- Backend: ruff check, ruff format --check, mypy, makemigrations --check, pytest, schema drift, `check --deploy` (prod settings).
- Frontend: lint, format:check, typecheck, test, build.
- Manual smoke: backend `runserver` + frontend `npm run dev` → home page shows "API online".

## 9. Post-merge Manual Steps (user)

1. Enable **secret scanning + push protection** on all three repos (D-12).
2. Branch protection on `dev` and `main` (and `prod` for API/Web): require PR + the CI job to pass.
3. After merging, PR `dev` -> `main` is optional at this point (baseline milestone).
