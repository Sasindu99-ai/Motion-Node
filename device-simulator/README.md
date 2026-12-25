# MotionNode Device Simulator

Contract-compliant Python 3.12 simulator implementing `docs/device/telemetry-contract.md` (v1) against `Motion-Node-API`'s `/api/device/v1/*` endpoints.

- **Zero third-party runtime dependencies** (stdlib-only runtime).
- **Persistent SQLite offline batch queue** (deletes batches only after matching `200`/`201` server acknowledgement).
- **5 seeded physical scenarios:** `stationary`, `slow_rotation`, `vibrating_machine`, `shock_transient`, `gnss_movement`.
- **5 fault injection modes:** `none`, `network_outage`, `duplicate_batch`, `malformed_batch`, `device_fault`.
- **Safe logging:** raw device tokens are redacted in config representations and never printed.

## Local Usage (`uv`)

```bash
cd device-simulator
uv sync
cp .env.example .env
# Edit SIM_DEVICE_SERIAL and SIM_DEVICE_TOKEN with a real registered device token
uv run motionnode-sim --scenario slow_rotation --seed 42 --max-batches 5
```

## Quality Checks

```bash
uv run ruff format --check .
uv run ruff check .
uv run mypy .
uv run pytest -v
```

## Docker Compose Profile

From the `Motion-Node` root:

```bash
docker compose --profile simulator up --build
```
