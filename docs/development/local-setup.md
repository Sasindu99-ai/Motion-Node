# Local Development Setup

This guide explains how to set up and run the MotionNode 3-repository workspace locally.

## 1. Prerequisites

- Git
- Docker Desktop (for local PostgreSQL 17)
- `uv` (manages Python 3.12 and backend dependencies)
- Node.js 24 LTS & npm
- Optional: GNU Make (`make`)

## 2. Repository Layout

Clone `Motion-Node` as the workspace root, and clone `Motion-Node-API` into `backend/` and `Motion-Node-Web` into `frontend/`:

```bash
git clone -b dev https://github.com/Sasindu99-ai/Motion-Node.git
cd Motion-Node
git clone -b dev https://github.com/Sasindu99-ai/Motion-Node-API.git backend
git clone -b dev https://github.com/Sasindu99-ai/Motion-Node-Web.git frontend
```

## 3. Environment Files

Copy the `.env.example` templates (never commit `.env` files):

```bash
cp .env.example .env
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```

## 4. Start PostgreSQL

```bash
docker compose up -d db
# or: make db-up
```

## 5. Run Backend (`Motion-Node-API`)

```bash
cd backend
uv sync --locked
uv run python manage.py migrate
uv run python manage.py runserver
```

Verify health: `http://localhost:8000/api/v1/health/`

## 6. Run Frontend (`Motion-Node-Web`)

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:3000` — the home page displays the live backend health badge.

## 7. Run Device Simulator (`device-simulator/`)

Register a simulated device in `Motion-Node-API` (Plan 002) and copy its one-time device token into `device-simulator/.env` (or root `.env` for Docker Compose). Never commit real tokens.

```bash
cd device-simulator
uv sync --locked
cp .env.example .env
uv run motionnode-sim --scenario slow_rotation --seed 42 --max-batches 10
```

Or run via the optional Docker Compose profile from the workspace root:

```bash
docker compose --profile simulator up --build
```

## 8. Run Quality Gates

From workspace root (if `make` is installed):

```bash
make verify
```

Or run per repository:
- **Simulator (`device-simulator/`):** `uv run ruff format --check . && uv run ruff check . && uv run mypy . && uv run pytest -v`
- **Backend (`backend/`):** `uv run ruff check . && uv run ruff format --check . && uv run mypy . && uv run python manage.py makemigrations --check --dry-run && uv run pytest`
- **Frontend (`frontend/`):** `npm run lint && npm run format:check && npm run typecheck && npm test && npm run build`
