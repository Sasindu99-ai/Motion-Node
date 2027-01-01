# Software Requirements Specification (SRS)

## MotionNode — Miniature Multi-Sensor Wireless Motion Instrumentation System

**Document ID:** MN-SRS-001  
**Version:** 0.1 — Draft for supervisor review  
**Date:** 23 December 2026  
**Project supervisor:** Dr. DHS Maithripala  
**Institution:** Department of Mechanical Engineering, University of Peradeniya  
**Project team:** E/22/100 W.T.R. Fernando; E/22/392 H.A.S. Tharuneth; E/22/445 P.M.S.S. Wijethunga.

> Draft note: This document converts the current project concept into testable system/software requirements. Proposed hardware targets are clearly marked as provisional. Items marked TBD require confirmation rather than being treated as finalized specifications.

## 1. Introduction

### 1.1 Purpose
This SRS defines the preliminary functional, interface, data, security, performance and verification requirements for MotionNode. It is intended to guide implementation of the embedded firmware, device communication, backend API, database and web dashboard, and to provide a baseline for supervisor review.

### 1.2 Scope
MotionNode is intended to be a compact, modular wireless instrumentation platform for collecting, recording and monitoring engineering-system measurements. Target application areas include rotating machinery, structures and mechanical testing. The planned device integrates motion/orientation sensing, GNSS positioning, barometric pressure and temperature sensing. It supports external power and battery operation, wireless communication, a supporting API/database and a browser-based software interface.

The current prototype uses an ESP32-C6 SuperMini development board (updated from initial ESP32-C3 draft; see [ADR-0001](architecture/adr/0001-esp32-c6-supermini-and-service-firmware-layout.md)) and off-the-shelf sensor modules. Hardware, firmware and software will be developed progressively; a custom PCB and final enclosure follow only after the integrated prototype is validated.

### 1.3 Definitions
- **Device:** physical MotionNode instrumentation unit.
- **Device model/type:** a hardware configuration/profile that describes supported capabilities.
- **Sensor capability:** a sensor function supported by a model or installed on a particular device.
- **Recording session:** one continuous acquisition run, from record-start to record-stop.
- **Telemetry batch:** a group of timestamped samples uploaded together.
- **Device simulator:** software that generates contract-compliant synthetic data for development before physical sensors are available.
- **Online:** device has sent a recent valid heartbeat to the backend; it does not imply that it is recording.
- **Synchronization:** transfer of locally buffered batches to the backend.

## 2. Overall description

### 2.1 Product perspective
The product consists of five cooperating parts:
1. Sensor and power hardware controlled by an ESP32-C6 SuperMini.
2. Embedded firmware for sampling, timestamps, recording state, local buffering, Wi-Fi provisioning and upload.
3. Django REST API for users, devices, sessions, telemetry ingestion and authorization.
4. PostgreSQL database for accounts, device registry, recording metadata and sensor data.
5. Next.js web application for device management, live monitoring, session browsing, visualizations and reports.

A Docker-based device simulator will implement the same telemetry contract as the physical ESP32 so that backend and frontend work can proceed before all modules arrive.

### 2.2 User classes
| User class | Responsibilities / permissions |
|---|---|
| Normal user / device owner | View and operate devices assigned to their account; monitor measurements; browse and manage their recording sessions. |
| Staff | View devices explicitly assigned or granted to them, subject to the agreed clearance policy. |
| Superadmin | Manage users, device registrations, device types, permissions and all device data. |
| Device (machine identity) | Authenticate independently from a human user; send heartbeat, session events and telemetry batches. |

### 2.3 Operating environment
- Device: ESP32-C6 SuperMini development board for the initial prototype; exact sensor breakout variants must be confirmed (u-blox NEO-6M GNSS module confirmed).
- Firmware: ESP-IDF (proposed).
- Connectivity: Wi-Fi; local SoftAP provisioning during first-time setup or recovery.
- Backend: Django + Django REST Framework.
- Frontend: Next.js App Router, TypeScript, Tailwind CSS and shadcn/ui.
- Database: PostgreSQL.
- Deployment: Docker Compose on a VPS; GitHub Actions for CI/CD; reverse proxy and HTTPS.
- Development simulation: Docker container/service generating synthetic sensor telemetry.

### 2.4 Design constraints
- The workspace uses three coordinated GitHub repositories: `Motion-Node` (orchestration, docs, plans, simulator, firmware, infra), `Motion-Node-API` (`backend/`), and `Motion-Node-Web` (`frontend/`).
- The software must support more than one device model and different sensor combinations; it must not assume all future device types contain every sensor.
- Human-user credentials and device credentials are separate.
- Wi-Fi passwords remain local to the physical device and are not transmitted to the backend.
- Network interruptions must not silently destroy a recording. Local non-volatile buffering is required; the exact storage medium is TBD.
- The current ESP32-C6 SuperMini has limited resources. Sampling must be decoupled from HTTP networking and uploads must be batched.

## 3. Functional requirements

Priorities: **P1** = required for the first integrated prototype; **P2** = important extension; **TBD** = awaiting supervisor/project decision.

| ID | Requirement | Priority | Verification |
|---|---|---:|---|
| FR-01 | The system shall allow users to authenticate and log out securely. | P1 | Authentication tests and UI test. |
| FR-02 | The system shall enforce role-based permissions for normal users, staff and superadmins. | P1 | API permission tests for each role. |
| FR-03 | The system shall allow an administrator to register a device with a unique serial number and device model. | P1 | Create/retrieve registry tests. |
| FR-04 | The system shall represent sensor capabilities at model level and actual installed sensors at device level. | P1 | Model/device capability tests. |
| FR-05 | A normal user shall see only devices assigned to their account. | P1 | Cross-account authorization tests. |
| FR-06 | Staff access shall be limited to explicitly granted devices and permissions. | P1 | Device-access grant tests. |
| FR-07 | A superadmin shall be able to view and administer all registered devices, subject to audit controls. | P1 | Superadmin permission tests. |
| FR-08 | An unprovisioned device shall provide a local Wi-Fi setup method using a SoftAP or an approved equivalent. | P1 | Provisioning test on actual ESP32. |
| FR-09 | The setup flow shall allow the user to discover available SSIDs, select a network and submit its password to the device. | P1 | Hardware provisioning test. |
| FR-10 | The device shall store Wi-Fi credentials locally so that they remain available after restart. | P1 | Power-cycle test; inspect storage/security configuration. |
| FR-11 | The device shall connect to the configured Wi-Fi network and authenticate to the API using a unique device identity/credential. | P1 | Device/API integration test. |
| FR-12 | The device shall report periodic heartbeat/status information, including device state and available diagnostics. | P1 | API heartbeat test. |
| FR-13 | The device shall support a recording start/stop control independent of its power control. | P1 | Button/state-machine test. |
| FR-14 | Each recording start shall create or resume one uniquely identified recording session; stop shall close that session. | P1 | Session lifecycle test. |
| FR-15 | The device shall acquire and timestamp samples from the sensors that are installed and configured. | P1 | Sensor/firmware test. |
| FR-16 | The device shall package multiple samples into telemetry batches rather than sending one network request per sample. | P1 | Payload inspection and throughput test. |
| FR-17 | Every telemetry batch shall identify the device, session, schema version and unique batch ID. | P1 | Contract validation test. |
| FR-18 | The API shall validate device authentication, payload schema, units/ranges and batch identity before accepting telemetry. | P1 | Positive and negative API tests. |
| FR-19 | The API shall process batch ingestion transactionally and prevent duplicate records when a batch is resent. | P1 | Retry/idempotency test. |
| FR-20 | The device shall buffer unacknowledged telemetry locally and retry upload when connectivity returns. | P1 | Network-loss/recovery test on hardware. |
| FR-21 | The system shall keep readings grouped by recording session so a user can review, export, archive or request bulk removal of a session. | P1 | Session query/archive/delete test. |
| FR-22 | The web application shall display authorized devices and their current connectivity, acquisition and synchronization states separately. | P1 | UI and status-state test. |
| FR-23 | The web application shall display live or near-live measurement visualizations from accepted telemetry. | P1 | End-to-end simulator demonstration. |
| FR-24 | The dashboard shall display configured/target sampling rate separately from measured effective sampling rate. | P2 | Rate calculation test. |
| FR-25 | The system shall support historical session browsing and time-range reading queries. | P1 | API/UI integration test. |
| FR-26 | The system shall provide analysis, reporting and export features for completed sessions. | P2 | Report/export acceptance test; formats TBD. |
| FR-27 | The simulator shall generate contract-compliant synthetic IMU, GNSS and environmental data for software development and testing. | P1 | Simulator contract/integration tests. |
| FR-28 | The system shall record software/device test evidence and validation results. | P1 | Test record review. |
| FR-29 | The system shall allow a superadmin to create user accounts, assign roles (`user`, `staff`, `superadmin`), and activate or deactivate accounts, recording an append-only audit log entry for each administrative action. | P1 | Superadmin API/UI tests and audit-log assertions. |
| FR-30 | The system shall allow a superadmin to issue, rotate and revoke per-device credentials (returning the raw secret only once at issuance) and manage user or group staff device-access grants, recording an audit log entry for each action. | P1 | Credential rotation/revocation, grant expiry and audit-log tests. |
| FR-31 | When an authenticated device submits a telemetry batch that fails schema-version or payload validation, the API shall reject it with structured validation errors and record a bounded quarantine diagnostic entry (excluding forbidden secret fields). | P1 | Malformed-batch and unknown-schema quarantine tests. |
| FR-32 | The device simulator shall support deterministic seeded scenarios, persistent local batch queuing across simulated network outages, duplicate-delivery replay, and malformed/fault injection without logging raw device tokens. | P1 | Simulator unit, determinism, and fault-replay tests. |
| FR-33 | The system shall stream unit-preserving CSV and JSON session exports, support atomic role-verified bulk session archive and restore, and restrict permanent session deletion to already-archived sessions under superadmin audit control. | P1 | Streaming export, bulk-archive rollback, and two-step purge tests. |
| FR-34 | Hardware component unit-test runners shall exercise reusable production firmware services directly, support laptop serial batch capture and paired pure-GNSS reference logging (recording coordinates, fix status, TTFF, HDOP/accuracy, and C/N0 signal quality), and produce traceable verification evidence under `hardware-tests/`. | P1 | Host parser unit tests, Android reference logger unit tests, Python comparison tests, and hardware-in-the-loop field test records. |

## 4. External interface requirements

### 4.1 Hardware interface
The ESP32-C6 SuperMini shall communicate with the selected sensors over the interfaces supported by the exact breakout variants (expected I2C/SPI/UART, subject to confirmation). The final pin allocation shall be checked against the actual ESP32-C6 SuperMini revision and all peripheral requirements (see [ADR-0001](architecture/adr/0001-esp32-c6-supermini-and-service-firmware-layout.md)).

The hardware is expected to provide motion/orientation, GNSS position, barometric pressure and temperature. A humidity value may be available if the selected environmental sensor supports it; it is not a mandatory confirmed capability in this draft.

### 4.2 User interface
The web interface shall provide authentication, device list/detail, device status, live measurement visualization, session history and administrative device/access management. The interface shall be responsive for desktop and mobile browsers.

### 4.3 Communication interfaces
- Device-to-API: HTTPS with JSON telemetry batches and per-device authentication.
- Browser-to-API: HTTPS using human-user authentication and authorization.
- Optional browser live push: WebSocket via Django Channels/Redis if polling does not meet the agreed latency requirement.
- Device provisioning: local SoftAP setup flow; captive-portal automatic opening is best-effort, with a manual local URL fallback.

## 5. Data requirements

### 5.1 Core entities
The database shall represent users, roles/groups, device models, sensor types, model capabilities, devices, installed device sensors, device access grants, recording sessions, telemetry batches, typed sensor samples and current device status.

### 5.2 Time-series data
The system shall preserve the original uploaded batch payload for traceability and schema evolution, and store parsed measurements in typed fields suitable for querying and visualization. IMU, GNSS and environmental samples may have different sampling rates and shall not be forced into one common rate.

The preferred initial database is PostgreSQL. Normal relational tables and JSONB are sufficient for the first prototype; time partitioning or a dedicated time-series extension shall be considered only after measured data volume and query performance justify it.

### 5.3 Recording-session lifecycle and bulk operations
A recording session is the primary grouping for a continuous acquisition run. All batches and sample records shall reference a session. Users shall only archive or delete sessions they are authorized to manage. Permanent deletion and retention period are TBD; an auditable soft-delete/archive step is recommended initially.

### 5.4 Time and sequence integrity
Samples shall include a monotonically increasing sequence value and a monotonic device timestamp. UTC wall-clock time shall be included when available from GNSS or network synchronization. The API shall detect repeated batches/samples and avoid duplicate insertion.

## 6. Non-functional requirements

| ID | Requirement | Priority / status |
|---|---|---|
| NFR-01 | All Internet-facing user and device API traffic shall use HTTPS/TLS. | P1 |
| NFR-02 | Device credentials shall be unique per physical device, revocable and separate from user credentials. | P1 |
| NFR-03 | Wi-Fi passwords shall not be transmitted to or stored in the application database. | P1 |
| NFR-04 | Production secrets shall be kept outside source control and production PostgreSQL shall not be publicly exposed. | P1 |
| NFR-05 | API authorization shall be enforced server-side for every device/session/reading resource. | P1 |
| NFR-06 | Upload retries shall be safe and shall not create duplicate samples. | P1 |
| NFR-07 | Sampling shall continue independently of network request timing. | P1 |
| NFR-08 | The system shall expose errors/diagnostics for sensor failures, upload failures and device disconnection. | P1 |
| NFR-09 | The software shall support additional device models and sensor combinations without redesigning the core data model. | P1 |
| NFR-10 | The system shall be testable with a Docker simulator before the physical sensor modules are integrated. | P1 |
| NFR-11 | The interface shall be usable on common desktop and mobile browser sizes. | P1 |
| NFR-12 | The system shall support a preliminary 200 Hz IMU sampling target, subject to confirmation and hardware timing/memory/power tests. | Provisional |
| NFR-13 | Static orientation accuracy <= 1 degree is a preliminary target only; test method and conditions require definition. | Provisional |
| NFR-14 | IP65 enclosure protection is a preliminary target only and requires a defined enclosure and ingress test. | Provisional |
| NFR-15 | Battery runtime, charging rate, current consumption and thermal limits shall be measured and documented before final claims. | TBD |
| NFR-16 | Live dashboard latency target shall be agreed; initial software prototype may use 1-2 second polling until measured. | TBD |
| NFR-17 | Database backup and restore shall be tested before production use. | P1 |
| NFR-18 | Each repository shall run automated CI (lint, type checks, tests, build) on every pull request and push to `dev` and `main`. | P1 |
| NFR-19 | A new developer shall be able to start the database, API and frontend locally using documented commands and committed `.env.example` templates. | P1 |
| NFR-20 | Human authentication endpoints shall enforce configurable rate limiting and generic credential-failure responses to mitigate brute-force and account-enumeration attacks. | P1 |
| NFR-21 | Per-device credentials shall be stored only as cryptographic hashes (never in plaintext), and device API endpoints shall reject human session cookies and cross-device serial mismatches. | P1 |
| NFR-22 | Telemetry batch ingestion shall enforce configurable payload-size and sample-count limits, validate finite numeric values, and use bulk database inserts within an atomic transaction. | P1 |
| NFR-23 | Production backend and frontend services shall run as non-root hardened Docker containers behind host Nginx with Cloudflare Full (Strict) TLS, connect to private host PostgreSQL without exposing port 5432 publicly, and deploy from `prod` branches only after quality-gate passage with automated healthcheck verification and image rollback on failure. | P1 |

## 7. Security requirements

- Human users authenticate through the web application; physical devices authenticate using separate per-device credentials.
- Device APIs must verify device identity and authorize the device to write only to its own sessions.
- User APIs must enforce account ownership, staff grants and superadmin policy at the server.
- Wi-Fi credentials must remain local to the ESP32 and be stored using the platform's protected storage features. Release security settings (flash/NVS encryption and secure boot) shall be introduced only with a documented key-management and recovery procedure.
- Do not put API secrets, Wi-Fi passwords, Django secret keys or database passwords in Git, client-side bundles or logs.
- Apply request-size limits, validation, rate limits, secure cookie/CORS/CSRF settings and audit logging to sensitive administrative actions.

## 8. Verification and acceptance approach

### 8.1 Software-only verification
- Django model, serializer, service, authentication and permission tests.
- Batch schema validation, duplicate upload, sequence gap, malformed payload and transaction rollback tests.
- Simulator-to-API integration tests, including offline/reconnect and repeated batch scenarios.
- Frontend authorization, device-status, session-history and chart tests.
- CI checks for lint, type checking, unit tests, Docker build and production build.

### 8.2 Firmware verification
- Build and static checks for ESP32-C6 SuperMini firmware.
- Unit tests for state machine, payload serialization, time/sequence and retry queue using mocks.
- QEMU may be used for CPU/peripheral-level firmware checks supported by the emulator; it does not replace tests with physical I2C/SPI/UART sensors, radio or battery circuits.

### 8.3 Hardware-in-the-loop verification
- Sensor presence, communication and sample-rate tests.
- GNSS fix/antenna placement and environmental response checks.
- Timestamp continuity and sampling jitter under simultaneous Wi-Fi upload.
- Local buffer behavior during network loss, reboot and recovery.
- Power input, battery charging, power-path transitions, current consumption and thermal checks.
- Motion/orientation comparison against a reference instrument.
- Enclosure/ingress and pressure-vent testing if IP65 remains a target.

Every test record shall include test ID, setup, device/firmware/API version, procedure, expected result, observed result, evidence/log path, date and pass/fail outcome.

## 9. Assumptions, dependencies and open decisions

| ID | Item requiring confirmation | Current position |
|---|---|---|
| TBD-01 | Exact sensor module models / breakout variants | ESP32-C6 SuperMini MCU and u-blox NEO-6M GNSS module confirmed; BNO085 ordered (breakout variant TBD) and environmental module to be confirmed. |
| TBD-02 | Sampling rate per sensor | 200 Hz is a preliminary IMU target; GNSS and environmental rates are expected to differ. |
| TBD-03 | Local offline storage | Required for loss-resistant operation; microSD is a candidate, not yet finalized. |
| TBD-04 | Battery and power path | 1S battery architecture previously considered; battery, runtime, charger and regulator not finalized. |
| TBD-05 | Wi-Fi onboarding UX | SoftAP portal proposed; automatic captive-page launch is not guaranteed by all clients. |
| TBD-06 | Device enrollment and claiming | Unique serial + unique device credential recommended; ownership/claim workflow to be agreed. |
| TBD-07 | Staff clearance model | Explicit per-device grant recommended; supervisor to define clearance groups. |
| TBD-08 | Data retention and permanent deletion | Session archive/soft-delete recommended first; retention period and purge authorization TBD. |
| TBD-09 | Live update latency | Start with 1-2 s polling; confirm requirement before implementing WebSockets. |
| TBD-10 | Report/export outputs | CSV is a sensible initial export; PDF/report formats and analysis methods TBD. |
| TBD-11 | Power runtime and protection | Must be measured after all hardware and radio behavior are integrated. |
| TBD-12 | IP65 and accuracy targets | Preliminary only; confirm target and verification method with supervisor. |
| TBD-13 | VPS resources, domain and backups | Build-on-VPS over SSH (UniLink pattern), host PostgreSQL bound to localhost/Docker bridge, and host Nginx with Cloudflare Full (Strict) SSL confirmed (Plan 008); final production domain, VPS sizing, and off-server backup destination remain operator-configured in VPS secrets. |

## 10. Prototype acceptance criteria

The first integrated software prototype is considered demonstrable when:
1. A user can authenticate and sees only devices allowed by their role.
2. A registered simulated MotionNode appears online and reports heartbeat/state.
3. A recording session can start and stop, and each session has a unique identifier.
4. The simulator streams realistic IMU/GNSS/environmental batches through the same API contract planned for firmware.
5. The API stores raw batch payloads and parsed readings without duplicates when requests are retried.
6. The dashboard shows connectivity, recording and synchronization separately and visualizes incoming data.
7. A user can browse and archive/delete an authorized session in bulk.
8. CI tests pass and the services can be started locally using the documented Docker Compose workflow.

This acceptance list demonstrates the software architecture; it does not prove physical sensor accuracy, RF performance, battery life, enclosure IP rating or production readiness.
