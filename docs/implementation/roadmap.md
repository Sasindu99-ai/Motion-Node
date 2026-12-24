# MotionNode Implementation Roadmap

The project is at the start of implementation. Use small vertical slices, keep hardware-dependent assumptions visible, and avoid building reports/analytics before the data pipeline is trustworthy.

## Phase 0 — Freeze architecture and SRS (immediate)
- Supervisor review of the architecture diagram and SRS draft.
- Confirm provisional targets, access/role matrix, retention policy, live dashboard delay and data export expectations.
- Confirm device sensor list and which sensor rates are independent.
- Decide local non-volatile buffer (microSD is a candidate) and capture exact power/storage constraints.

**Exit:** SRS v1.0 and architecture decision list approved or marked with agreed TBDs.

## Phase 1 — Repository and development environment
- Maintain the 3-repository workspace (`Motion-Node`, `Motion-Node-API` in `backend/`, `Motion-Node-Web` in `frontend/`).
- Create top-level `firmware/`, `device-simulator/`, `infra/`, `docs/`, `plans/` in `Motion-Node` and baseline skeletons in `backend/` and `frontend/`.
- Add Compose services for development PostgreSQL and simulator; add Redis only if needed for WebSocket live updates.
- Establish `.env.example` in each repo; do not commit `.env` or secrets.
- Add CI pull-request checks and branch protection for `dev` and `main`.

**Exit:** a fresh developer can start the API, database, frontend and simulator using documented commands.

## Phase 2 — Backend foundation and data model
1. Create custom Django user model before first migrations.
2. Implement Groups/Permissions and device-scoped access grants.
3. Implement device models, sensor capability catalogue, device registry and unique device credentials.
4. Implement recording sessions, batch metadata and sample tables.
5. Add device-authenticated batch endpoint, schema validation, idempotency, transaction and acknowledgement.
6. Add user-facing device/session/readings endpoints with object-level authorization.
7. Add tests for ownership, staff grants, superadmin access, invalid batches, retries, sequence duplicates, and bulk session archive/delete.

**Exit:** API contract tests pass and the simulator can ingest a session with repeat-safe batches.

## Phase 3 — Docker device simulator
- Build a Python simulator with configuration for serial, scenario, sampling rates, upload interval and failure mode.
- Generate coherent IMU/quaternion, GNSS and environmental streams.
- Include seeded randomness for reproducibility.
- Simulate online/offline, delayed uploads, duplicate requests, rejected batches and reconnect/replay.
- Send the same versioned payload defined in `docs/device/telemetry-contract.md`.

**Exit:** an end-to-end demo works without physical sensors, and failure scenarios prove no duplicate or lost acknowledged batches.

## Phase 4 — Frontend MVP
- Authentication and role-aware navigation.
- Device list and device detail.
- Show online/last-seen, acquisition state, upload state, firmware, RSSI/battery when available.
- Live charts from the simulator, actual sampling rate, and session timeline.
- Session browsing and controlled archive/delete.

Begin with REST polling; implement WebSocket push only if the dashboard latency requirement justifies it.

**Exit:** a user can log in, see only authorized devices, monitor a simulated device, browse a session and archive/delete it.

## Phase 5 — VPS and CI/CD
- Dockerfiles for frontend/backend/simulator (simulator remains development/testing only in production).
- GH Actions: tests, lint/type checks, builds, image tagging/push to GHCR.
- Deploy workflow restricted to `main`/production environment; use GitHub environment secrets and a VPS deploy account.
- Docker Compose on VPS with reverse proxy, frontend, API, PostgreSQL, optional Redis, health checks and persistent DB volume.
- No public DB port; scheduled backups copied off-server; run migrations as controlled release step; keep rollback image tags.
- Verify HTTPS, Django `check --deploy`, `DEBUG=False`, allowed hosts, secure cookies, CORS/CSRF and log redaction.

**Exit:** tested commit deploys reproducibly and DB can be restored from backup.

## Phase 6 — ESP32-C3 firmware while hardware is arriving
- Use ESP-IDF; define application state machine independent of actual sensor drivers.
- Implement Wi-Fi SoftAP provisioning and recovery workflow; persist credentials locally.
- Implement device identity and per-device credentials without hardcoding shared secrets.
- Implement sensor abstraction interfaces and mock drivers so application logic can be tested.
- Implement recording/session IDs, timestamping, queueing, batch serialization, HTTPS upload, acknowledgement/retry.
- Use QEMU for supported CPU/peripheral-level tests; do not treat QEMU as sensor hardware-in-the-loop.

**Exit:** firmware builds and its mock/test mode emits contract-compliant payloads.

## Phase 7 — Physical integration and validation
- Bench test each module separately: power, I2C/SPI/UART discovery, BNO085 output, GNSS fix/antenna, pressure/temperature response, storage, Wi-Fi.
- Build breadboard/dot-board integration, verify current consumption and radio peaks, charging/power-path transitions and battery protection.
- Run hardware-in-the-loop tests for sampling jitter, timestamp continuity, sensor dropouts, Wi-Fi loss/reconnect, SD queue overflow, duplicate resend, reset/power loss and battery transitions.
- Compare motion/orientation against a reference; test environmental sensors against references; assess enclosure sealing and pressure venting if IP65 is targeted.
- Preserve test case ID, setup, firmware/API version, raw evidence, expected result, observed result and pass/fail record.

**Exit:** traceable test report supports the claims made in the final demonstration/report.

## Phase 8 — Final PCB and product refinement
- Only after stable breadboard integration, complete schematic/PCB and enclosure placement.
- Revalidate antenna separation, BNO085 magnetic interference, sensor thermal bias, pressure vent and battery mechanical safety.
- Complete repeated PCB bring-up and regression testing.

## Suggested Git workflow
- `dev`: default working branch across `Motion-Node`, `Motion-Node-API`, and `Motion-Node-Web`.
- `feature/<feature-branch>`: short-lived issue branches branched from `dev` and merged back via PR to `dev` (auto-moves GitHub Project issue to `In Progress`, then `In Review` -> `Done` on merge).
- `main`: milestone branch updated via PR from `dev` when a major part is complete.
- `prod` (`Motion-Node-API` and `Motion-Node-Web`): production deployment branch; PR merge to `prod` triggers CD to the VPS.
- For a 3-person team, use path/repo ownership but keep shared protocol and DB changes reviewed by at least one other member.
