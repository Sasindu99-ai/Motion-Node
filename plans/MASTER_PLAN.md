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
| `000` | Workspace, CI/CD & Repo Baselines (Django `/api/v1/health`, Next.js shell, Compose Postgres, `.env.example`, GitHub Actions CI) | `Motion-Node`, `Motion-Node-API`, `Motion-Node-Web` | Planned (Next) | Establishes runnable baseline across all 3 repos |
| `001` | Custom User Model, Auth & Role/Staff-Grant Authorization | `Motion-Node-API`, `Motion-Node-Web` | Backlog | Owner, staff-grant, superadmin server-side enforcement |
| `002` | Device Registry, Sensor Capabilities & Per-Device Credentials | `Motion-Node-API` | Backlog | Unique serial + separate device auth |
| `003` | Recording Sessions & Idempotent Telemetry Batch Ingestion | `Motion-Node-API` | Backlog | Raw payload + typed samples, transactions, acks |
| `004` | Docker Device Simulator (Contract-Compliant) | `Motion-Node` | Backlog | Seeded scenarios, offline/retry/duplicate replay |
| `005` | Frontend MVP: Auth, Device List/Detail & Live Session Monitoring | `Motion-Node-Web` | Backlog | Independent online/recording/sync states, REST polling |
| `006` | Session Browsing, Data Export & Controlled Bulk Archive/Delete | `Motion-Node-API`, `Motion-Node-Web` | Backlog | Role-enforced lifecycle management |
| `007` | Production VPS Setup & `prod` CD Pipelines | `Motion-Node`, `Motion-Node-API`, `Motion-Node-Web` | Backlog | Docker Compose, Nginx SSL, host/private Postgres, backups |
| `008+` | ESP32-C3 Firmware (SoftAP Provisioning, Sensor Drivers, NVS/Buffer, HTTPS Upload) | `Motion-Node` | Backlog | After simulator + API pipeline is verified |
