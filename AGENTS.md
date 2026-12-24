# MotionNode agent instructions

Before planning or editing, read `README.md`, `docs/SRS.md`, `docs/architecture/system-architecture.md`, `docs/device/telemetry-contract.md`, and `plans/MASTER_PLAN.md` when relevant.

## Repository topology (3-repo workspace)
- `Motion-Node` (root): orchestration workspace, documentation (`docs/`), plans (`plans/`), `device-simulator/`, `firmware/`, and `infra/`.
- `Motion-Node-API` (`backend/`): independent git repository for the Django + DRF backend.
- `Motion-Node-Web` (`frontend/`): independent git repository for the Next.js App Router frontend.
- Keep Next.js as Next.js. Do not add Vite to the Next.js application.
- Keep the Docker simulator and ESP32 firmware on the same versioned telemetry contract.

## GitHub Project & branching workflow
- `dev` is the default working branch on all three repositories.
- Work is tracked in a GitHub Project (`Backlog` -> `Ready` -> `In Progress` -> `In Review` -> `Done`) with 1-week sprints.
- For each issue, work on `feature/<feature-branch>` in the appropriate repo(s) and open a PR to `dev`.
- Major milestones are merged via PR from `dev` to `main`.
- `Motion-Node-API` (`backend/`) and `Motion-Node-Web` (`frontend/`) have a `prod` branch; merging a PR to `prod` triggers CD to the VPS.
- Whenever planning or starting work, explicitly state: target repo(s), issue(s) (and parent/sub-issue structure), and exact `feature/<feature-branch>` names.

## Plans & documentation lifecycle
- Number plans sequentially in `plans/`: `000-<slug>.md`, `001-<slug>.md`, etc.
- After executing a plan, write a completion summary in `plans/summary/NNN-<slug>.md` and move the plan file to `plans/executed/NNN-<slug>.md`.
- Continuously update `docs/SRS.md` (FRs/NFRs) and `plans/MASTER_PLAN.md` as features are planned and refined.

## Model usage protocol
- The agent cannot switch its own active chat model.
- Always remind/ask the user to switch to a high-reasoning model (e.g., Opus / Neon / Carbon) for **planning** and architectural decisions, and to a fast execution model (e.g., Hydrogen / Helium) when **executing** a finalized plan.

## Project invariants
- Use a unique serial number and unique device credential per physical unit. Never use one shared credential or commit secrets.
- Keep end-user authentication and device authentication separate.
- Every reading must belong to a device and a recording session. Every upload batch must be idempotent and acknowledgeable.
- Preserve raw received batch payloads and normalized typed samples. Never silently discard malformed or unknown data; reject it with a clear validation error or quarantine it with diagnostics.
- Wi-Fi credentials stay on the device. Never send Wi-Fi SSID passwords to the backend or log them.
- Do not assume every device model has every sensor. Model sensor capabilities explicitly.
- Device online state, recording state, and upload/synchronization state are independent.
- Do not treat a Docker simulator as proof of hardware correctness. Require firmware and hardware-in-the-loop tests as appropriate.
- PostgreSQL must not be exposed to the public Internet in production.
- Public-repo safety: never commit `.env`, API keys, signing keys, Wi-Fi passwords, VPS IPs/usernames, or production credentials.

## Engineering behavior
- Prefer the smallest maintainable implementation that satisfies the requirement. Avoid speculative abstractions and premature microservices.
- Do not add dependencies without explaining why an existing platform/library feature is insufficient.
- Validate every trust boundary: user permissions, device identity, payload schema, batch IDs, sequence numbers, and upload sizes.
- Use transactions for ingestion consistency and bulk operations for high-rate telemetry. Add indexes based on access patterns.
- Add tests with every behavior change. Run relevant tests, linters, type checks, migrations and production builds before claiming completion.
- Never claim a test passed unless it was run and its result observed.
- Preserve units, coordinate frames, timestamp semantics and schema versions in telemetry. Do not silently change units or coordinate conventions.
- Document new architectural decisions in `docs/architecture/adr/` and update source-of-truth documents when a decision changes.
- If a requirement is unknown, label it TBD and ask for confirmation only when implementation truly depends on it. Do not invent a hardware specification.

## Style
- Backend: Python, Django, Django REST Framework, explicit serializers and service boundaries; tests for permission and ingestion behavior.
- Frontend: Next.js App Router, TypeScript, Tailwind CSS and shadcn/ui; accessible components and responsive layouts.
- Firmware: ESP-IDF for ESP32-C3 unless a documented reason changes the platform; isolate sensor drivers from transport and application state.
- Use clear names, small functions, and comments for engineering decisions rather than comments that repeat the code.
