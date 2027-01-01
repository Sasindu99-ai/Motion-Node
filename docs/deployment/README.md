# MotionNode Deployment & CI/CD Blueprint

> **Public-repo notice:** Keep all real hostnames, VPS IP addresses, SSH users, database passwords, and keys out of Git. Store them only in GitHub Environment/Repository Secrets and server-local `.env` files.

This guide adapts the proven deployment pattern from prior projects (`UniLink` and `BIOM`) to MotionNode's 3-repository setup.

## 1. Branch-to-Environment Mapping

| Repo | `feature/* -> dev` | `dev -> main` | `main -> prod` |
|---|---|---|---|
| `Motion-Node` | Workspace/simulator/firmware CI | Milestone docs & infra release | *(no auto-CD; infra templates only)* |
| `Motion-Node-API` | Backend CI (`ruff`, `mypy`, `makemigrations --check`, `pytest`, `check --deploy`) | Release candidate | **CD to VPS** (`backend` container + migrations) |
| `Motion-Node-Web` | Frontend CI (`eslint`, `prettier`, `tsc`, `vitest`, `next build`) | Release candidate | **CD to VPS** (`frontend` container) |

## 2. CI Workflows (`.github/workflows/ci.yml`)

- **Backend (`Motion-Node-API`):**
  - Trigger on `push` / `pull_request` to `dev` and `main`.
  - Spin up `postgres:16-alpine` service container.
  - Run `ruff check .`, `ruff format --check .`, `mypy .`, `python manage.py makemigrations --check --dry-run`, `pytest`, `drf-spectacular` schema check, and `python manage.py check --deploy --fail-level WARNING`.
- **Frontend (`Motion-Node-Web`):**
  - Trigger on `push` / `pull_request` to `dev` and `main`.
  - Run `npm ci`, `npm run lint`, `npm run format:check`, `npm run typecheck`, `npm test`, and `npm run build`.

## 3. CD Workflows (`.github/workflows/cd.yml` on `prod`)

- **Confirmed strategy (Plan `008`, UniLink/BIOM pattern):** Build-on-VPS over SSH via `docker-compose.prod.yml`.
- Trigger on `push` to `prod` (via PR merge from `main`) + `workflow_dispatch`.
- Run the full Quality Gate job first (`needs: quality-gate`, including Docker build verification).
- Deploy via SSH using GitHub `production` environment secrets (`SSH_PRIVATE_KEY`, `SSH_HOST`, `SSH_USER`, `SSH_PORT`, `DEPLOY_PATH`):
  - `git fetch origin prod && git checkout prod && git pull --ff-only origin prod`
  - Tag current image as `:rollback-backup` before rebuilding.
  - `docker compose -f docker-compose.prod.yml build --no-cache` and `up -d --force-recreate`.
  - Backend: run `python manage.py migrate --noinput` as a controlled release step.
  - Poll local health endpoint (`http://127.0.0.1:8000/api/v1/health/` or `http://127.0.0.1:3000/api/health`) before marking deploy green; automatically retag/recreate from `:rollback-backup` on failure.

## 4. VPS Architecture & Security Rules

- **Reverse Proxy & TLS:** Host Nginx with **Cloudflare Full (Strict) SSL** using a Cloudflare Origin Certificate (`/etc/ssl/cloudflare/...`), proxying `api.yourdomain.com` -> `127.0.0.1:8000` (with `proxy_buffering off` on session export routes) and `yourdomain.com` -> `127.0.0.1:3000`.
- **Database:** Host-installed PostgreSQL bound strictly to `localhost` and the Docker bridge (`172.17.0.1`) — **never** exposed to the public Internet (no public `5432` port). Containers connect via `host.docker.internal:5432` (`extra_hosts: host-gateway`).
- **Backups:** Scheduled compressed `pg_dump` backups with SHA-256 verification and off-server sync hook (`infra/scripts/backup_postgres.sh` and `infra/scripts/restore_postgres.sh`).
- **Environment & Runbook:** Templates and full VPS bootstrap instructions live in `infra/` (dummy placeholders only in Git). Server-local `.env` files enforce `DEBUG=False`, generated `SECRET_KEY`, strict `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`, `COOKIE_DOMAIN`, `SECURE_SSL_REDIRECT=True`, and secure cookies.
