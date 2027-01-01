# Plan 008 Summary — Production VPS Setup, Nginx/Cloudflare Strict TLS, Backups & `prod` CD Pipelines

**Status:** Executed  
**Branches:**
- `Motion-Node` (root): `feature/vps-infra-and-backups` (Issue `13.`)
- `Motion-Node-API` (`backend/`): `feature/backend-prod-cd` (Issue `14.`)
- `Motion-Node-Web` (`frontend/`): `feature/frontend-prod-cd` (Issue `15.`)

## What Changed

### `Motion-Node` (root — `feature/vps-infra-and-backups`)
- `infra/README.md`: Complete VPS bootstrap and operations runbook (UFW firewall, host PostgreSQL private-only hardening, Cloudflare Origin Certificate + **Full (Strict) SSL**, Nginx setup, deploy user SSH setup, GitHub Actions `production` environment secrets table, backup cron, restore drill, and manual rollback procedure).
- `infra/nginx/motionnode-api.conf.template` & `infra/nginx/motionnode-web.conf.template`: HTTPS (`443 ssl http2`) reverse-proxy templates with TLS 1.2/1.3, HTTP→HTTPS redirect, security headers, WebSocket upgrade headers (web), and `proxy_buffering off` on `/api/v1/sessions/*/export/` (API streaming exports).
- `infra/postgres/postgresql.conf.snippet` & `infra/postgres/pg_hba.conf.snippet`: Hardened host PostgreSQL binding strictly to `localhost` and Docker bridge (`172.17.0.1`) with `scram-sha-256`.
- `infra/scripts/backup_postgres.sh` & `infra/scripts/restore_postgres.sh`: Compressed `pg_dump -Fc` with SHA-256 checksum sidecar, retention pruning, optional `rclone`/`rsync` off-server sync hooks, and confirmation-gated `pg_restore` (`--confirm-restore`).
- `infra/env/backend.env.prod.example`, `infra/env/frontend.env.prod.example`, `infra/env/backup.env.example`: Placeholder-only env templates.
- `.github/workflows/ci.yml`: Added `bash -n infra/scripts/*.sh` syntax check in `workspace-checks`.
- `docs/SRS.md`: Added `NFR-23`, updated `TBD-13`.
- `docs/deployment/README.md`: Updated with confirmed build-on-VPS, host PostgreSQL, and Cloudflare Full (Strict) SSL architecture.
- `plans/MASTER_PLAN.md`: Marked Plans `006` & `007` (`10.`, `11.`, `12.*`) `Done`; Plan `008` `Executed`; Issues `13.`–`15.` `In Review (pending PR)`.
- `plans/executed/008-vps-setup-and-prod-cd.md`: Archived executed plan.

### `Motion-Node-API` (`backend/` — `feature/backend-prod-cd`)
- `pyproject.toml` & `uv.lock`: Added `gunicorn>=23.0.0` (resolved `27.0.1`) and `whitenoise>=6.9.0` (resolved `6.12.0`).
- `config/settings/base.py`: Added `WhiteNoiseMiddleware`, `STATIC_ROOT = BASE_DIR / "staticfiles"`, and `CompressedStaticFilesStorage`.
- `config/settings/prod.py`: Added `SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/?$"]`, `CONN_MAX_AGE` (default `60`), and structured console `LOGGING`.
- `Dockerfile` & `.dockerignore`: Multi-stage non-root `python:3.12-slim` image with `uv sync --locked --no-dev`, build-time `collectstatic --noinput`, Gunicorn startup, and stdlib Python `HEALTHCHECK`.
- `docker-compose.prod.yml`: Build-on-VPS config bound to `127.0.0.1:${BACKEND_PORT:-8000}:8000`, `host.docker.internal:host-gateway`, log rotation.
- `.github/workflows/cd.yml`: Quality-gated `prod` CD workflow (full CI + `docker build` verification → SSH build-on-VPS, `:rollback-backup` tag, `migrate --noinput`, health poll, automatic rollback on failure).
- `tests/test_prod_hardening.py`: Verifies prod security flags, `/api/v1/health/` HTTP exemption, HTTPS redirect on non-health routes, and `X-Forwarded-Proto: https` handling.

### `Motion-Node-Web` (`frontend/` — `feature/frontend-prod-cd`)
- `app/api/health/route.ts`: Lightweight `GET /api/health` returning `200` `{"status":"ok"}`.
- `lib/api/client.ts`: Added `getServerApiBaseUrl()` supporting optional server-only `INTERNAL_API_BASE_URL` with fallback to `NEXT_PUBLIC_API_BASE_URL`.
- `Dockerfile` & `.dockerignore`: Multi-stage non-root `node:24-alpine` Next.js standalone image with `/api/health` `HEALTHCHECK`.
- `docker-compose.prod.yml`: Build-on-VPS config with `NEXT_PUBLIC_API_BASE_URL` build arg, bound to `127.0.0.1:${FRONTEND_PORT:-3000}:3000`, log rotation.
- `.github/workflows/cd.yml`: Quality-gated `prod` CD workflow (full CI + `docker build` verification → SSH build-on-VPS, `:rollback-backup` tag, health poll, automatic rollback on failure).
- `tests/health-route.test.ts`: Verifies `GET /api/health` and `INTERNAL_API_BASE_URL` fallback behavior.

## Quality Gate Results (Observed)

### `Motion-Node` (`feature/vps-infra-and-backups`)
- `bash -n infra/scripts/backup_postgres.sh` & `restore_postgres.sh` — **PASS** (`BASH_SYNTAX=OK`)
- `docker compose config -q && docker compose --profile simulator config -q` — **PASS** (`ROOT_COMPOSE_EXIT=0,0`)
- Secret/IP hygiene scan across `infra/` — **PASS** (only loopback `127.0.0.1`, Docker bridge `172.17.0.1`, and `0.0.0.0` doc references)

### `Motion-Node-API` (`backend/` — `feature/backend-prod-cd`)
- `uv run ruff format --check .` — **PASS** (`72 files already formatted`)
- `uv run ruff check .` — **PASS** (`All checks passed!`)
- `uv run mypy .` — **PASS** (`Success: no issues found in 70 source files`)
- `uv run python manage.py makemigrations --check --dry-run` — **PASS** (`No changes detected`)
- `uv run python manage.py spectacular --file schema.yml --fail-on-warn` + `git diff --exit-code schema.yml` — **PASS** (`0` warnings, clean diff)
- `uv run pytest tests/test_prod_hardening.py -v` — **PASS** (`2 passed in 0.59s`)
- `uv run python manage.py check --deploy --fail-level WARNING` (`config.settings.prod`) — **PASS** (`System check identified no issues (0 silenced).`)
- `docker compose -f docker-compose.prod.yml config -q` — **PASS** (`BE_COMPOSE_EXIT=0`)
- Full DB-backed `pytest` & `docker build` — **Not run locally** (Docker Desktop daemon is not running on this workstation; both run in GitHub Actions `cd.yml` / `ci.yml`.)

### `Motion-Node-Web` (`frontend/` — `feature/frontend-prod-cd`)
- `npm run format:check` — **PASS** (after formatting `tests/health-route.test.ts` with Prettier)
- `npm run lint` — **PASS** (`0` errors, `0` warnings)
- `npm run typecheck` — **PASS** (`0` errors)
- `npm test` — **PASS** (`11 test files passed (11), 25 tests passed (25)`)
- `npm run build` — **PASS** (route `/api/health` built cleanly with Next.js 16.5.3 standalone)
- `docker compose -f docker-compose.prod.yml config -q` — **PASS** (`FE_COMPOSE_EXIT=0`)
- `docker build` — **Not run locally** (Docker Desktop daemon is not running; verified in GitHub Actions `cd.yml`.)

## Post-Merge Manual Steps
1. Merge PRs for Issues `13.`, `14.`, and `15.` into `dev` after CI passes.
2. Provision the VPS following [infra/README.md](../../infra/README.md) (UFW, host PostgreSQL binding, Cloudflare Origin Cert + Full (Strict) SSL, server-local `.env` files, backup cron, restore verification drill).
3. Configure GitHub `production` environment secrets (`SSH_HOST`, `SSH_PORT`, `SSH_USER`, `SSH_PRIVATE_KEY`, `DEPLOY_PATH`) on `Motion-Node-API` and `Motion-Node-Web`.
4. Promote `dev` → `main` → `prod` via reviewed PRs to trigger automated deployment.
