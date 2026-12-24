# Architecture alternatives and decision record

| Area | Option 1 | Option 2 | Recommendation for this project |
|---|---|---|---|
| Device transport | HTTPS REST with JSON batches | MQTT over TLS | REST batch first: simpler device implementation, easy retry/acknowledgement and direct Django integration. Revisit MQTT for many devices or frequent downlink commands. |
| Browser live updates | Poll REST endpoints | WebSocket (Django Channels + Redis) | Start with polling for first demo; adopt WebSocket if the expected update delay or dashboard load warrants it. |
| Device simulation | Python service in Docker implementing protocol | QEMU emulating ESP32-C3 CPU/peripherals | Use both for different purposes. Docker simulator provides end-to-end telemetry now. QEMU tests selected firmware behavior but cannot stand in for real BNO085/GNSS hardware. |
| Data store | PostgreSQL relational + JSONB | Dedicated time-series DB from day one | PostgreSQL first, raw JSONB batch archive + typed sample tables; index and measure before adding partitioning/TimescaleDB. |
| Backend topology | Modular Django monolith | Multiple microservices | Modular Django monolith; project size does not justify distributed services yet. |
| Frontend | Next.js | React + Vite | Keep Next.js since it is the established project preference. Vite is not used inside a Next.js app. |
| Database deployment | Host PostgreSQL service exposed to containers | PostgreSQL Compose service on private network | For reproducible deployment, use a PostgreSQL service/container with persistent volume on the private Compose network. Host service is also possible but requires more network/backup management. |

## Important trade-offs

- REST batching is not intended to send 200 individual HTTP requests per second. The device samples locally and uploads a group of samples over a short interval.
- A Docker simulator proves the software contract and server behavior; it does not validate ADC, I2C/SPI/UART, RF, battery, timing jitter, sensor accuracy or electromagnetic compatibility.
- PostgreSQL can manage the initial workload. The 200 Hz IMU target implies 720,000 samples per hour per device, so measure row size, query latency and retention before increasing deployment scale.
- A captive portal can guide users to a local setup page, but automatic browser launch varies by operating system. Keep a manual URL fallback.
