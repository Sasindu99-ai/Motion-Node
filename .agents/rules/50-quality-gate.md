---
trigger: model_decision
description: Quality gate checks for MotionNode backend, frontend, simulator, and firmware before declaring completion.
---

# Quality Gate Checklist

Never declare a plan or issue complete—and never ask the user to commit changes—while required CI checks fail or remain unrun after your last edit. Never skip tests or weaken assertions.

## Backend (`backend/` — `Motion-Node-API`)
1. `ruff check .`
2. `ruff format --check .`
3. `mypy .`
4. `python manage.py makemigrations --check --dry-run`
5. `pytest` (unit + API + permission + ingestion idempotency tests)
6. `python manage.py spectacular --file schema.yml --fail-on-warn` (when API changes)
7. `python manage.py check --deploy --fail-level WARNING` (for release/deploy changes)

## Frontend (`frontend/` — `Motion-Node-Web`)
1. `npm run lint`
2. `npm run format:check`
3. `npm run typecheck`
4. `npm test`
5. `npm run build`

## Simulator (`device-simulator/` — `Motion-Node`)
1. `ruff check .` (or configured linter)
2. `pytest` (contract conformance, seeded reproducibility, retry/idempotency tests)

## Firmware (`firmware/` — `Motion-Node`)
1. `idf.py build`
2. Host/QEMU unit tests where applicable (never treat QEMU as physical sensor proof).
