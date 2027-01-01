# Plan 008 — Production VPS Setup, Nginx/Cloudflare Strict TLS, Backups & `prod` CD Pipelines

**Status:** Executed  
**Repos:** `Motion-Node` (`feature/vps-infra-and-backups`), `Motion-Node-API` (`feature/backend-prod-cd`), `Motion-Node-Web` (`feature/frontend-prod-cd`)

## 1. Objective

Establish production-ready Docker builds, host-Nginx reverse-proxy templates configured for **Cloudflare Full (Strict) SSL**, hardened **host-installed PostgreSQL** private-network configs and automated backup/restore scripts, and quality-gated `prod` CD pipelines with automatic rollback across all three MotionNode repositories — following the proven **UniLink/BIOM build-on-VPS pattern** with strict public-repo secret hygiene.

## 2. Scope

**In scope**

### 2.1 `Motion-Node` (root — `feature/vps-infra-and-backups`, Issue `13.`)
- `infra/README.md`: complete VPS bootstrap and operations runbook covering:
  - UFW firewall rules (allow only `22`, `80`, `443`; explicitly block public `5432`).
  - Host-installed PostgreSQL hardening bound strictly to `localhost` and Docker bridge (`172.17.0.1`).
  - Cloudflare Origin Certificate installation (`/etc/ssl/cloudflare/motionnode.pem` + `.key`) and **Full (Strict)** SSL mode.
  - Host Nginx site setup, cert permissions, and config validation (`nginx -t`).
  - Deploy user SSH key setup, GitHub Actions `production` environment secrets checklist (`SSH_HOST`, `SSH_PORT`, `SSH_USER`, `SSH_PRIVATE_KEY`, `DEPLOY_PATH`).
  - Manual rollback and disaster-recovery backup/restore drill checklist.
- `infra/nginx/motionnode-api.conf.template`:
  - HTTP (`80`) → HTTPS (`443`) redirect for `api.yourdomain.com`.
  - HTTPS (`443 ssl http2`) server block with Cloudflare Origin Cert, TLS 1.2/1.3, `client_max_body_size 2m`, proxying to `http://127.0.0.1:8000` with `Host`, `X-Real-IP`, `X-Forwarded-For`, and `X-Forwarded-Proto https`.
  - `location ~ ^/api/v1/sessions/[^/]+/export/` block with `proxy_buffering off;` so streaming CSV/JSON session exports never buffer in Nginx RAM/disk.
- `infra/nginx/motionnode-web.conf.template`:
  - HTTP (`80`) → HTTPS (`443`) redirect for `yourdomain.com`.
  - HTTPS (`443 ssl http2`) server block with Cloudflare Origin Cert, TLS 1.2/1.3, proxying to `http://127.0.0.1:3000`.
- `infra/postgres/postgresql.conf.snippet` & `infra/postgres/pg_hba.conf.snippet`:
  - Reference hardened configs (`listen_addresses = 'localhost,172.17.0.1'`, `password_encryption = scram-sha-256`, `pg_hba.conf` restricted to `127.0.0.1/32` and Docker bridge subnet `172.17.0.0/16`).
- `infra/scripts/backup_postgres.sh` & `infra/scripts/restore_postgres.sh`:
  - `set -euo pipefail`, sourcing config from server-local `.env.backup` (never hardcoded credentials).
  - `backup_postgres.sh`: timestamped compressed `pg_dump -Fc`, SHA-256 checksum sidecar, local retention pruning, and optional off-server sync hook (`rclone` / `rsync` when configured).
  - `restore_postgres.sh`: confirmation-gated `pg_restore` into target DB with checksum verification and post-restore row-count sanity check.
- `infra/env/backend.env.prod.example`, `infra/env/frontend.env.prod.example`, `infra/env/backup.env.example`:
  - Safe dummy placeholders only (`COOKIE_DOMAIN=.yourdomain.com`, `CORS_ALLOWED_ORIGINS=https://yourdomain.com`, `CSRF_TRUSTED_ORIGINS=https://yourdomain.com,https://api.yourdomain.com`, `ALLOWED_HOSTS=api.yourdomain.com,127.0.0.1,localhost`, `DATABASE_URL=postgres://motionnode:CHANGE_ME@host.docker.internal:5432/motionnode`).
- `.github/workflows/ci.yml` (`workspace-checks`):
  - Add `bash -n infra/scripts/*.sh` syntax check and extend secret/IP hygiene check to cover `infra/`.

### 2.2 `Motion-Node-API` (`backend/` — `feature/backend-prod-cd`, Issue `14.`)
- `pyproject.toml` & `uv.lock`:
  - Add `gunicorn>=23.0.0` (production WSGI server — Django's `runserver` is dev-only) and `whitenoise>=6.9.0` (serves Django admin/schema static assets directly from the container without extra Nginx static volume mounts).
- `config/settings/base.py`:
  - Set `STATIC_ROOT = BASE_DIR / "staticfiles"`.
  - Add `whitenoise.middleware.WhiteNoiseMiddleware` immediately after `django.middleware.security.SecurityMiddleware`.
  - Configure `STORAGES` with `whitenoise.storage.CompressedStaticFilesStorage`.
- `config/settings/prod.py`:
  - Add `SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/?$"]` so local HTTP Docker/CD health checks return `200 OK` without a `301` redirect to HTTPS.
  - Add `DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)`.
  - Add structured console `LOGGING` emitting timestamps, level, logger name, and message (never logging tokens, passwords, cookies, or raw Authorization headers).
- `Dockerfile` & `.dockerignore`:
  - Multi-stage build using `python:3.12-slim` + `uv` (`uv sync --locked --no-dev`), runs `collectstatic --noinput` at build time with a dummy non-secret env var, drops privileges to non-root `appuser`, serves via `gunicorn config.wsgi:application --bind 0.0.0.0:8000` (configurable `GUNICORN_WORKERS`, `GUNICORN_THREADS`, `GUNICORN_TIMEOUT`), and defines a `HEALTHCHECK` polling `http://127.0.0.1:8000/api/v1/health/`.
- `docker-compose.prod.yml`:
  - Build-on-VPS (`build: .`, `image: motionnode-api:latest`), `ports: ["127.0.0.1:${BACKEND_PORT:-8000}:8000"]`, `extra_hosts: ["host.docker.internal:host-gateway"]`, `env_file: .env`, `restart: unless-stopped`, json-file log rotation (`max-size: "10m"`, `max-file: "5"`).
- `.github/workflows/cd.yml`:
  - Triggers on `push: branches: [prod]` + `workflow_dispatch`.
  - Job `quality-gate`: runs full backend CI checks (Ruff lint/format, Mypy, `makemigrations --check --dry-run`, Pytest against `postgres:17-alpine`, OpenAPI schema currency, `check --deploy --fail-level WARNING`) **plus** `docker build` verification.
  - Job `deploy` (`needs: quality-gate`, `environment: production`): SSH via secrets (`SSH_HOST`, `SSH_PORT`, `SSH_USER`, `SSH_PRIVATE_KEY`, `DEPLOY_PATH`), runs `git fetch origin prod && git checkout prod && git pull --ff-only origin prod`, tags existing `motionnode-api:latest` as `motionnode-api:rollback-backup`, builds with `docker compose -f docker-compose.prod.yml build --no-cache`, runs `migrate --noinput` via one-off container, recreates service with `up -d --force-recreate`, polls `http://127.0.0.1:${BACKEND_PORT:-8000}/api/v1/health/` (up to 30 retries), and **automatically rolls back** to `:rollback-backup` and exits non-zero if health polling fails.
- `tests/test_prod_hardening.py`:
  - Verifies `/api/v1/health/` returns `200` over plain HTTP under `config.settings.prod` (`SECURE_REDIRECT_EXEMPT`).
  - Verifies non-health routes redirect (`301`) to HTTPS when `X-Forwarded-Proto` is absent under `prod` settings.
  - Verifies `DEBUG=False`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`, and `SECURE_HSTS_SECONDS >= 31536000`.

### 2.3 `Motion-Node-Web` (`frontend/` — `feature/frontend-prod-cd`, Issue `15.`)
- `app/api/health/route.ts`:
  - Lightweight `GET /api/health` returning `200` JSON `{"status":"ok"}` for Docker and CD liveness checks.
- `lib/api/client.ts`:
  - Allow optional server-only `INTERNAL_API_BASE_URL` inside `serverApiFetch` (falling back cleanly to `getApiBaseUrl()` when unset), preserving exact client-side behavior.
- `Dockerfile` & `.dockerignore`:
  - Multi-stage `node:24-alpine` build (`npm ci`, `ARG NEXT_PUBLIC_API_BASE_URL`, `npm run build`), copies `.next/standalone`, `.next/static`, and `public` (if present) into a minimal non-root `nextjs` runtime image (`HOSTNAME=0.0.0.0`, `PORT=3000`), with `HEALTHCHECK` polling `http://127.0.0.1:3000/api/health`.
- `docker-compose.prod.yml`:
  - Build-on-VPS (`build: { context: ., args: { NEXT_PUBLIC_API_BASE_URL } }`, `image: motionnode-web:latest`), `ports: ["127.0.0.1:${FRONTEND_PORT:-3000}:3000"]`, `extra_hosts: ["host.docker.internal:host-gateway"]`, `env_file: .env`, `restart: unless-stopped`, json-file log rotation (`max-size: "10m"`, `max-file: "5"`).
- `.github/workflows/cd.yml`:
  - Triggers on `push: branches: [prod]` + `workflow_dispatch`.
  - Job `quality-gate`: runs OpenAPI type currency check, ESLint, Prettier, TypeScript, Vitest, `next build`, **plus** `docker build` verification.
  - Job `deploy` (`needs: quality-gate`, `environment: production`): SSH via secrets (`SSH_HOST`, `SSH_PORT`, `SSH_USER`, `SSH_PRIVATE_KEY`, `DEPLOY_PATH`), runs `git fetch origin prod && git checkout prod && git pull --ff-only origin prod`, tags existing `motionnode-web:latest` as `motionnode-web:rollback-backup`, builds with `docker compose -f docker-compose.prod.yml build --no-cache`, recreates with `up -d --force-recreate`, polls `http://127.0.0.1:${FRONTEND_PORT:-3000}/api/health` (up to 30 retries), and **automatically rolls back** to `:rollback-backup` and exits non-zero if health polling fails.
- `tests/health-route.test.ts` (and `serverApiFetch` test coverage):
  - Verifies `GET /api/health` returns `200` `{"status":"ok"}`.
  - Verifies `serverApiFetch` honors `INTERNAL_API_BASE_URL` when set and falls back to `NEXT_PUBLIC_API_BASE_URL` otherwise.

**Out of scope**
- Merging PRs into `prod` or executing an actual production deploy (human-gated per `.agents/rules/20-security-and-public-repos.md`).
- Provisioning real VPS hostnames, IP addresses, Cloudflare Origin certs, DB passwords, or GitHub Environment secrets (manual operator step guided by `infra/README.md`).
- Remaining ESP32-C6 firmware services (`sd`, `imu`, `environment`, `power`, SoftAP provisioning, HTTPS uploader — Plan `009+`).

## 3. Issues & Branches

| No. | Issue title | Repo | Parent | Priority | Size | Branch |
|---|---|---|---|---|---|---|
| 13. | Production VPS infrastructure templates, Nginx reverse proxy, PostgreSQL backup/restore scripts, and deployment runbook | `Motion-Node` | — | Critical | M | `feature/vps-infra-and-backups` |
| 14. | Backend production Dockerfile, Gunicorn/WSGI hardening, healthcheck, and `prod` CD workflow | `Motion-Node-API` | — | Critical | M | `feature/backend-prod-cd` |
| 15. | Frontend production standalone Dockerfile, runtime config hardening, and `prod` CD workflow | `Motion-Node-Web` | — | Critical | M | `feature/frontend-prod-cd` |

Cross-reference Issues `13.`, `14.`, and `15.` in each issue body (`Related: Sasindu99-ai/...`).

## 4. SRS Traceability

| Requirement | Satisfied by |
|---|---|
| NFR-01 (HTTPS/TLS for Internet-facing traffic) | Host Nginx templates with Cloudflare Full (Strict) TLS 1.2/1.3 & Django HSTS/SSL redirect |
| NFR-04 (secrets outside Git; PostgreSQL never public) | `infra/env/*.example` placeholders only, host PostgreSQL bound to `127.0.0.1` + `172.17.0.1`, UFW runbook, CI secret hygiene |
| NFR-17 (tested DB backup and restore before production) | `infra/scripts/backup_postgres.sh`, `infra/scripts/restore_postgres.sh`, and restore drill runbook |
| NFR-18 (automated CI on PRs/pushes to `dev` and `main`) | Extended `workspace-checks` + full `quality-gate` job gating `deploy` in both `cd.yml` workflows |
| NFR-23 (new — hardened containers, Cloudflare Strict TLS, private host Postgres, gated `prod` CD + auto-rollback) | Non-root Dockerfiles, Nginx Cloudflare Origin Cert templates, `cd.yml` with `:rollback-backup` auto-rollback |
| TBD-13 (VPS resources, domain, backups) | Architecture confirmed; operator supplies final domain, VPS size, and off-server backup target in server-local env/secrets |

## 5. Confirmed Decisions

| ID | Decision | Confirmed choice | Rationale |
|---|---|---|---|
| D-01 | Deployment build strategy | **Option A — Build-on-VPS over SSH** (`git pull prod` + `docker compose -f docker-compose.prod.yml build --no-cache` + `:rollback-backup` tag) | Matches proven UniLink/BIOM workflow and avoids extra registry setup. |
| D-02 | PostgreSQL on VPS | **Host-installed PostgreSQL** bound strictly to `127.0.0.1` + Docker bridge (`172.17.0.1`), zero public `5432` | Matches UniLink setup; containers reach host DB via `host.docker.internal:5432` (`host-gateway`). |
| D-03 | Reverse proxy & TLS | **Host Nginx + Cloudflare Full (Strict) SSL** using Cloudflare Origin Certificate | Encrypts end-to-end traffic between Cloudflare and VPS while keeping origin certs under `/etc/ssl/cloudflare/`. |
| D-04 | Backend production runtime | **`gunicorn` + `whitenoise`**, `SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/?$"]` | Reliable WSGI process management, zero-mount admin static files, and clean local HTTP health polling. |
| D-05 | Frontend production runtime | **Next.js `output: "standalone"`** on `node:24-alpine` + `/api/health` route + optional `INTERNAL_API_BASE_URL` | Minimal non-root image size and clean SSR/healthcheck support. |
| D-06 | CD safety gate & rollback | `deploy` strictly `needs: quality-gate` (`production` GitHub environment), with automatic `:rollback-backup` retag/restart on failed health poll | Prevents broken releases from reaching or staying live in production. |

## 6. Preconditions

- Issues `10.` (`Motion-Node-API` PR #10), `11.` (`Motion-Node-Web` PR #7), and `12.` (`Motion-Node` PR #10) merged to `dev` across all 3 repos (verified).
- Remote branches `origin/feature/vps-infra-and-backups`, `origin/feature/backend-prod-cd`, and `origin/feature/frontend-prod-cd` created from latest `dev` (verified).

## 7. Implementation Steps

1. **`Motion-Node` (`feature/vps-infra-and-backups`):**
   - Create `infra/README.md`, `infra/nginx/{motionnode-api,motionnode-web}.conf.template`, `infra/postgres/{postgresql.conf,pg_hba.conf}.snippet`, `infra/scripts/{backup_postgres,restore_postgres}.sh`, and `infra/env/{backend.env.prod,frontend.env.prod,backup}.example`.
   - Extend `.github/workflows/ci.yml` (`workspace-checks`) with `bash -n infra/scripts/*.sh` and secret checks.
2. **`Motion-Node-API` (`backend/`, `feature/backend-prod-cd`):**
   - Add `gunicorn` & `whitenoise` (`pyproject.toml` + `uv lock`).
   - Update `config/settings/base.py` and `config/settings/prod.py`.
   - Create `Dockerfile`, `.dockerignore`, `docker-compose.prod.yml`, `.github/workflows/cd.yml`, and `tests/test_prod_hardening.py`.
3. **`Motion-Node-Web` (`frontend/`, `feature/frontend-prod-cd`):**
   - Create `app/api/health/route.ts` and update `lib/api/client.ts` (`INTERNAL_API_BASE_URL` fallback).
   - Create `Dockerfile`, `.dockerignore`, `docker-compose.prod.yml`, `.github/workflows/cd.yml`, and `tests/health-route.test.ts` (+ `serverApiFetch` test).

## 8. Quality Gate (must be observed green during execution)

- **`Motion-Node`:**
  - `docker compose config -q && docker compose --profile simulator config -q`
  - `bash -n infra/scripts/*.sh` (or Git Bash `bash.exe -n`)
  - Tracked-secret & placeholder-only hygiene check across `infra/`
- **`Motion-Node-API` (`backend/`):**
  - `uv run ruff format --check .`
  - `uv run ruff check .`
  - `uv run mypy .`
  - `uv run python manage.py makemigrations --check --dry-run`
  - `uv run python manage.py spectacular --file schema.yml --fail-on-warn`
  - `uv run python manage.py check --deploy --fail-level WARNING` (`config.settings.prod`)
  - `uv run pytest -v` (with temporary `postgres:17-alpine` if Docker daemon is available)
  - `docker compose -f docker-compose.prod.yml config -q` & `docker build -t motionnode-api:test .` (when Docker is running)
- **`Motion-Node-Web` (`frontend/`):**
  - `npm run format:check`, `npm run lint`, `npm run typecheck`, `npm test`, `npm run build`
  - `docker compose -f docker-compose.prod.yml config -q` & `docker build --build-arg NEXT_PUBLIC_API_BASE_URL=https://api.example.com/api/v1 -t motionnode-web:test .` (when Docker is running)

## 9. Post-Merge Manual Steps

1. Merge PRs for Issues `13.`, `14.`, and `15.` into `dev` after CI passes.
2. When ready to provision the real VPS, follow `infra/README.md` (host Postgres binding, UFW, Cloudflare Origin Cert + Full (Strict) SSL, `.env` files, backup cron, restore test drill).
3. Configure GitHub `production` environment secrets (`SSH_HOST`, `SSH_PORT`, `SSH_USER`, `SSH_PRIVATE_KEY`, `DEPLOY_PATH`) on `Motion-Node-API` and `Motion-Node-Web`.
4. Promote `dev` → `main` → `prod` via reviewed PRs to trigger automated deployment.
