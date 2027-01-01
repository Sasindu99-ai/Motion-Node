# MotionNode

**Miniature Multi-Sensor Wireless Motion Instrumentation System**  
University of Peradeniya — Department of Mechanical Engineering  
Supervisor: Dr. DHS Maithripala  
Project team: E/22/100 W.T.R. Fernando; E/22/392 H.A.S. Tharuneth; E/22/445 P.M.S.S. Wijethunga.

## Source of truth

Read these before changing architecture or implementing features:
1. `AGENTS.md` and `.agents/rules/motionnode-project.md` — persistent project constraints.
2. `docs/SRS.md` — draft system/software requirements and open assumptions.
3. `docs/architecture/system-architecture.md` and `.svg` — selected architecture and diagram.
4. `docs/device/telemetry-contract.md` — common contract for the simulator and real firmware.
5. `docs/implementation/roadmap.md` — phased implementation plan.
6. `docs/development/local-setup.md` — local setup and quality-gate commands.

The documents deliberately distinguish **confirmed decisions**, **proposed design**, and **TBD items**. Do not silently convert a proposed target into an achieved specification.

## Current implementation decisions

- Organize the workspace as **three coordinated repositories**:
  - `Motion-Node` (root): orchestration, documentation, plans, `device-simulator/`, `firmware/`, and `infra/`.
  - `Motion-Node-API` (`backend/`): Django + Django REST Framework + PostgreSQL.
  - `Motion-Node-Web` (`frontend/`): Next.js App Router + TypeScript + Tailwind CSS + shadcn/ui (no Vite inside Next.js).
- Device development: Docker-based software simulator sending the same versioned telemetry protocol as the ESP32-C6 SuperMini firmware. Use ESP-IDF and optional QEMU tests for firmware-specific logic; QEMU does not emulate the full sensor stack.
- Device-to-server transport: HTTPS JSON batches with per-device credentials, sequence numbers, idempotent batch IDs and acknowledgements.
- Device provisioning: ESP32 SoftAP setup flow; Wi-Fi credentials remain on the device in protected NVS storage and are never sent to Django.
- Data organization: each recording is a `RecordingSession`; telemetry batches and typed sample records belong to that session.
- Deployment: merging a PR into `prod` (API and Web repos) triggers GitHub Actions CD to the VPS with Docker Compose (build-on-VPS vs GHCR images decided in Plan 007). PostgreSQL is never publicly exposed and persists with backups.

## Planned repository layout

```text
Motion-Node/                  # Main orchestration repo (dev -> main)
├── AGENTS.md
├── .agents/
│   ├── rules/
│   └── skills/
├── docs/
│   ├── SRS.md
│   ├── architecture/{system-architecture.md,system-architecture.svg,alternatives.md}
│   ├── deployment/README.md
│   ├── device/telemetry-contract.md
│   └── implementation/roadmap.md
├── plans/                   # Numbered plans (000-...), executed/, summary/
├── backend/                 # Independent repo: Motion-Node-API (dev -> main -> prod)
├── frontend/                # Independent repo: Motion-Node-Web (dev -> main -> prod)
├── firmware/                # ESP-IDF ESP32-C6 SuperMini firmware (src/ + test_apps/ + tests/host/)
├── hardware-tests/          # Physical verification plans, scripts, reports (unit/ + system/)
├── tools/
│   └── gnss-ref-logger/     # Kotlin Android 10+ pure-GNSS reference batch logger app
├── device-simulator/        # Python simulator; same protocol as firmware
├── infra/                   # Docker Compose, reverse proxy, deploy scripts
├── .github/workflows/       # Workspace CI checks
└── compose.yaml
```

## First implementation milestone

Build the API contract and data model, create the simulator, and demonstrate: simulated device online → recording session started → realistic sensor batches accepted → dashboard updates → session can be bulk archived/deleted according to permissions. Only then deepen the hardware firmware integration.

## Important limitations

- Sensor models and breakout-board electrical details must be checked against the exact parts acquired.
- 200 Hz sampling, IP65, and <=1 degree static orientation accuracy are preliminary project targets, not validated results.
- A local non-volatile data buffer is needed for reliable offline operation. The storage medium (microSD or other suitable flash) is still to be finalized.
- Wi-Fi captive portal auto-launch is best-effort. Always provide a printed/manual fallback URL or provisioning guide.
