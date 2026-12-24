---
name: motionnode-project-rules
trigger: always_on
description: Persistent architecture, security, protocol, testing and implementation constraints for the MotionNode hardware/software project.
---

Follow the source-of-truth documents in the repository root `AGENTS.md` and `docs/`. Do not silently change architecture or project requirements.

- Use the 3-repository workspace: `Motion-Node` (root orchestration/docs/firmware/simulator/infra), `Motion-Node-API` (`backend/`), and `Motion-Node-Web` (`frontend/`).
- Next.js App Router + TypeScript + Tailwind + shadcn/ui; no Vite inside Next.js.
- Django REST Framework + PostgreSQL for the application backend.
- Docker simulator and physical ESP32 firmware must use the same versioned telemetry contract.
- Device identity is unique per device; device credentials are separate from user accounts.
- Wi-Fi credentials remain local to the device and must not be sent to the backend.
- Use recording-session IDs, idempotent batch IDs, monotonic sample sequence numbers and server acknowledgements.
- Keep raw batch payloads and typed time-series records; do not delete data merely because a browser disconnects.
- Separate online, recording and synchronization status.
- Enforce owner, staff-grant and superadmin authorization on the server, not only in the UI.
- Public-repo safety: no production secrets, `.env` files, keys, or server IPs/usernames in Git; no public PostgreSQL port.
- Mark unverified sensor rates, accuracy, enclosure protection, battery runtime and other hardware values as provisional/TBD.
- Prefer simple, tested, maintainable code; do not over-engineer. Never remove security, validation, error handling, accessibility or data-loss protection to reduce code.
