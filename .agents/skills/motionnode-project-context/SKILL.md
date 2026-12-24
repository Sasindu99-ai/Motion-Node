---
name: motionnode-project-context
description: Loads the MotionNode project context, architecture, telemetry schema and hardware constraints before implementing or reviewing system features.
---

# MotionNode project context

When working on MotionNode, first read:
- `README.md`
- `AGENTS.md`
- `docs/SRS.md`
- `docs/architecture/system-architecture.md`
- `docs/device/telemetry-contract.md`

Then identify whether the task affects the device firmware, simulator, API, database, frontend, deployment or more than one layer. Keep changes consistent across layers.

Before coding, state a small implementation plan and acceptance checks. After coding, run the relevant tests and report actual results. Update the docs if an architectural or protocol decision changes.

Do not infer that the physical sensors, sampling rate, IP rating, battery, or calibration are finalized unless the hardware validation records prove it.
