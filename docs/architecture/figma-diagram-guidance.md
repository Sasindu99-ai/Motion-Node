# Figma architecture diagram guidance

The included `system-architecture.svg` is an editable starting point. Import it into Figma and ungroup the vectors as needed. For a supervisor-facing architecture pack, use three complementary views rather than forcing everything into one dense diagram.

## Diagram 1 — System context / component architecture

Use four vertical or horizontal swimlanes:
1. Device: ESP32-C3, BNO085, GNSS, barometer/temperature, local data buffer, power controls, record button and SoftAP provisioning.
2. Network/application: Wi-Fi, HTTPS batch transport, TLS reverse proxy, Django REST API, user/device authentication.
3. Data: PostgreSQL users/devices/sessions, raw batch store and typed samples; optional Redis only for live event delivery.
4. User: Next.js dashboard, device status, live measurements, session history, analysis and reports.

Use solid arrows for the production data path and dashed arrows for development-only simulation or optional features. Put a visible boundary around the VPS Docker Compose services. Do not show PostgreSQL exposed to the Internet.

## Diagram 2 — Device data and provisioning sequence

Show two separate flows:

**First-time provisioning:** Power on -> SoftAP starts -> user connects to `MotionNode-<id>` -> local setup page -> scan/select SSID -> submit password locally -> device stores credentials in protected NVS -> connect to Wi-Fi -> authenticate to API. Add a note that captive-portal auto-launch is best-effort and a manual URL fallback is always provided.

**Measurement flow:** Record button -> create session UUID -> sensor sampling/timestamps -> local buffer -> construct batch -> HTTPS upload -> API validates/authorizes -> persist raw batch + parsed samples -> server ACK -> device marks batch delivered. When offline, show the buffer/retry loop.

## Diagram 3 — VPS deployment architecture

Internet -> DNS/TLS -> reverse proxy -> frontend and Django API. The API connects to PostgreSQL and optional Redis on a private Docker network. PostgreSQL uses a persistent volume and scheduled backups. GitHub Actions builds/tests, publishes versioned images to GHCR and deploys them over an authenticated channel. Put database ports and environment secrets inside the private deployment boundary.

## Visual conventions
- Use a consistent left-to-right flow.
- Use one color per layer, not one color per box.
- Label protocols on arrows: Wi-Fi, HTTPS/JSON, REST, WebSocket (optional), SQL/private Docker network.
- Label the simulator as **development/test only** so it cannot be mistaken for a physical product component.
- Mark unresolved hardware items with “TBD” callouts, not definitive icons or values.
- Include a legend for solid (selected), dashed (optional/dev), and red/orange (risk/TBD) lines.
