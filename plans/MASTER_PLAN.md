# MotionNode Master Plan

Living index of progressive delivery slices, GitHub issues, target repositories, and plan status.
Broaden each slice into a numbered plan (`plans/NNN-<slug>.md`) before implementation.

## Repositories
- **Main (`Motion-Node`):** docs, plans, `device-simulator/`, `firmware/`, `infra/`
- **Backend (`Motion-Node-API` -> `backend/`):** Django + DRF + PostgreSQL
- **Frontend (`Motion-Node-Web` -> `frontend/`):** Next.js App Router + TypeScript + Tailwind + shadcn/ui

## Roadmap & Plan Index

| Plan | Milestone / Slice | Target Repo(s) | Status | Notes |
|---|---|---|---|---|
| `000` | Workspace & repository baselines (Compose Postgres, Django health, Next.js shell, CI) | `Motion-Node`, `Motion-Node-API`, `Motion-Node-Web` | Done | Issues 1–3 merged to `dev` |
| `001` | Custom user auth & role/staff-grant authorization | `Motion-Node-API`, `Motion-Node-Web` | Done | Issues 4–5 merged to `dev` |
| `002` | Device registry, sensor capabilities & per-device credentials | `Motion-Node-API` | Done | Issue 6 merged to `dev` |
| `003` | Recording sessions & idempotent telemetry batch ingestion | `Motion-Node-API` | Done | Issue 7 merged to `dev` |
| `004` | Docker device simulator (contract-compliant) | `Motion-Node` | Done | Issue 8 merged to `dev` |
| `005` | Frontend MVP: device list/detail & live session monitoring | `Motion-Node-Web` | Done | Issue 9 merged to `dev` |
| `006` | Session browsing, export & controlled bulk archive/delete | `Motion-Node-API`, `Motion-Node-Web` | Done | Issues 10–11 merged to `dev` ([plan](executed/006-session-browsing-export-and-lifecycle.md), [summary](summary/006-session-browsing-export-and-lifecycle.md)) |
| `007` | Hardware verification structure, ESP32-C6 GNSS firmware service baseline & Kotlin GPS reference logger | `Motion-Node` | Done | Issues 12, 12.1–12.3 merged to `dev` ([plan](executed/007-gnss-service-and-unit-tests.md), [summary](summary/007-gnss-service-and-unit-tests.md)) |
| `008` | Production VPS setup & `prod` CD pipelines | `Motion-Node`, `Motion-Node-API`, `Motion-Node-Web` | Executed | Issues 13–15 ([plan](executed/008-vps-setup-and-prod-cd.md), [summary](summary/008-vps-setup-and-prod-cd.md)); build-on-VPS, host Postgres, Cloudflare Full (Strict) SSL |
| `009+` | ESP32-C6 firmware: `sd`/`imu`/`env`/`power` services, SoftAP provisioning, buffer, HTTPS upload | `Motion-Node` | Backlog | Follows GNSS service baseline (Plan 007) |

## Issue Registry

Top-level numbers are global across all three repos. Sub-issues (`N.M.`, `N.M.K.`) stay in the parent's repo. Max depth 3.

| No. | Title | Repo | Parent | Branch | Plan | Status |
|---|---|---|---|---|---|---|
| 1. | Workspace baseline: local PostgreSQL compose, env template and workspace CI | `Motion-Node` | — | `feature/workspace-baseline` | `000` | Done |
| 2. | Backend baseline: Django + DRF skeleton with health endpoint and CI | `Motion-Node-API` | — | `feature/backend-baseline` | `000` | Done |
| 3. | Frontend baseline: Next.js + Tailwind + shadcn/ui shell and CI | `Motion-Node-Web` | — | `feature/frontend-baseline` | `000` | Done |
| 4. | User authentication, roles, and server-side authorization foundation | `Motion-Node-API` | — | `feature/user-auth-and-roles` | `001` | Done |
| 5. | Authentication UI, session handling, and role-aware navigation shell | `Motion-Node-Web` | — | `feature/auth-and-nav-shell` | `001` | Done |
| 6. | Device models, sensor capabilities, device registry, access grants, and per-device credentials | `Motion-Node-API` | — | `feature/device-registry-and-auth` | `002` | Done |
| 7. | Recording sessions, idempotent telemetry batch ingestion, typed sample storage, and session query/archive APIs | `Motion-Node-API` | — | `feature/telemetry-ingestion` | `003` | Done |
| 8. | Contract-compliant Python & Docker device simulator with seeded scenarios, offline buffer, retry/duplicate replay, and CI tests | `Motion-Node` | — | `feature/device-simulator` | `004` | Done |
| 9. | Device list, device detail, admin device registration/access grants, and live session monitoring dashboard | `Motion-Node-Web` | — | `feature/devices-and-live-dashboard` | `005` | Done |
| 10. | Cross-device session listing, streaming CSV/JSON export, and role-enforced bulk session archive/delete API | `Motion-Node-API` | — | `feature/session-export-and-lifecycle` | `006` | Done |
| 11. | Historical session browser, time-range explorer, CSV/JSON export, and bulk archive/delete UI | `Motion-Node-Web` | — | `feature/session-browser-and-export` | `006` | Done |
| 12. | Hardware verification structure, ESP32-C6 GNSS firmware service baseline, and Kotlin GPS reference logger | `Motion-Node` | — | `feature/gnss-service-and-unit-tests` | `007` | Done |
| 12.1. | Hardware verification structure (unit + system), GNSS test plan, laptop serial capture & comparison scripts | `Motion-Node` | `12.` | `feature/gnss-service-and-unit-tests` | `007` | Done |
| 12.2. | ESP32-C6 firmware service architecture (`src/services/gnss`) and GNSS unit-test runner | `Motion-Node` | `12.` | `feature/gnss-service-and-unit-tests` | `007` | Done |
| 12.3. | Kotlin Android (10+) GPS reference batch logger app with mobile storage export | `Motion-Node` | `12.` | `feature/gnss-service-and-unit-tests` | `007` | Done |
| 13. | Production VPS infrastructure templates, Nginx reverse proxy, PostgreSQL backup/restore scripts, and deployment runbook | `Motion-Node` | — | `feature/vps-infra-and-backups` | `008` | In Review (pending PR) |
| 14. | Backend production Dockerfile, Gunicorn/WSGI hardening, healthcheck, and `prod` CD workflow | `Motion-Node-API` | — | `feature/backend-prod-cd` | `008` | In Review (pending PR) |
| 15. | Frontend production standalone Dockerfile, runtime config hardening, and `prod` CD workflow | `Motion-Node-Web` | — | `feature/frontend-prod-cd` | `008` | In Review (pending PR) |

Next free top-level number: **16**
