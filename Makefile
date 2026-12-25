.PHONY: db-up db-down db-logs backend-install backend-dev backend-test frontend-install frontend-dev frontend-test sim-install sim-test sim-run verify

db-up:
	docker compose up -d db

db-down:
	docker compose down

db-logs:
	docker compose logs -f db

backend-install:
	cd backend && uv sync --locked

backend-dev:
	cd backend && uv run python manage.py runserver

backend-test:
	cd backend && uv run pytest

frontend-install:
	cd frontend && npm ci

frontend-dev:
	cd frontend && npm run dev

frontend-test:
	cd frontend && npm test

sim-install:
	cd device-simulator && uv sync --locked

sim-test:
	cd device-simulator && uv run pytest -v

sim-run:
	cd device-simulator && uv run motionnode-sim

verify:
	cd device-simulator && uv run ruff format --check . && uv run ruff check . && uv run mypy . && uv run pytest -v
	cd backend && uv run ruff check . && uv run ruff format --check . && uv run mypy . && uv run python manage.py makemigrations --check --dry-run && uv run pytest
	cd frontend && npm run lint && npm run format:check && npm run typecheck && npm test && npm run build
