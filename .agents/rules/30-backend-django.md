---
trigger: glob
globs: backend/**/*.py
description: Django + DRF engineering rules for Motion-Node-API (backend/).
---

# Backend Rules — Django + DRF (`Motion-Node-API`)

## Layering
```text
DRF class-based view -> serializer -> service -> model
```
- Prefer DRF class-based views (`APIView`, `GenericAPIView`, `ViewSet`).
- Keep business logic, ingestion workflows, and permission/ownership resolution in explicit `services/` modules, not in views or serializers.
- Use `transaction.atomic()` for telemetry batch ingestion, session state transitions, and multi-model writes.
- Use bulk operations (`bulk_create`) for high-rate typed telemetry samples.

## API & Telemetry Contract
- Prefix user and device endpoints under `/api/v1/`.
- Follow `docs/device/telemetry-contract.md` strictly; preserve units, coordinate frames, timestamp semantics, and schema versions.
- Every reading belongs to a `Device` and a `RecordingSession`.
- Batch uploads must be idempotent (keyed by device + batch ID) and return explicit acknowledgements.
- Preserve raw received batch payloads alongside normalized typed samples; reject malformed data with clear validation errors rather than silently discarding it.
- Keep `drf-spectacular` OpenAPI schema (`schema.yml`) clean without warnings.

## Authorization & Models
- Enforce owner, staff-grant, and superadmin authorization on the server at the queryset/object level.
- Keep end-user auth and per-device auth separate.
- Explicit `Meta.ordering` on listed models; add database indexes for device/session/timestamp query patterns.
- `makemigrations --check --dry-run` must be clean before completion.
