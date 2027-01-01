# Firmware Controllers

Controllers orchestrate application state, Wi-Fi provisioning, recording sessions, offline batch queuing, and HTTPS API uploads.

**Boundary rule:** Controllers consume typed structs produced by `src/services/*` and **never** perform raw I2C/SPI/UART sensor I/O directly. This keeps sampling independent of network request timing (`NFR-07`).

Planned implementations (Plan `009+`):
- `provisioning_controller`: SoftAP setup portal, local NVS Wi-Fi storage (never uploaded or logged).
- `session_controller`: record button state machine, unique `session_id` lifecycle.
- `telemetry_controller`: contract v1 batch serializer, local queue retry, HTTPS API client.
