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

- Trigger on `push` to `prod` (via PR merge from `main`) + `workflow_dispatch`.
- Run the full Quality Gate job first (`needs: quality-gate`).
- Deploy via SSH using GitHub Secrets (`SSH_PRIVATE_KEY`, `SSH_HOST`, `SSH_USER`, `SSH_PORT`):
  - `git fetch origin prod && git checkout prod && git pull origin prod`
  - Tag current image as `:rollback-backup` before rebuilding.
  - `docker compose build --no-cache` and `docker compose up -d --force-recreate`.
  - Backend: run `python manage.py migrate --noinput` as a controlled release step.
  - Poll local health endpoint (e.g., `http://127.0.0.1:8000/api/v1/health` or `http://127.0.0.1:3000/`) before marking deploy green.

## 4. VPS Architecture & Security Rules

- **Reverse Proxy:** Nginx on host with SSL termination (Let's Encrypt / Cloudflare Origin cert), proxying `api.yourdomain.com` -> `127.0.0.1:<backend_port>` and `yourdomain.com` -> `127.0.0.1:<frontend_port>`.
- **Database:** PostgreSQL is **never** exposed to the public Internet (no public `5432` port). Either run in a private Docker network with a persistent named volume or bind host PostgreSQL only to `localhost` and the Docker bridge (`172.17.0.1`).
- **Backups:** Scheduled `pg_dump` backups stored off-server.
- **Environment:** Server-local `.env` files with `DEBUG=False`, generated `SECRET_KEY`, strict `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `SECURE_SSL_REDIRECT=True`, and secure cookies.
