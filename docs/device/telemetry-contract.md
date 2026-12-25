# MotionNode Telemetry Contract (proposed v1)

The simulator and ESP32 firmware must produce the same contract. Keep this document versioned. Any breaking payload change increments `schema_version` and is supported/translated explicitly by the backend.

## Batch envelope

```json
{
  "schema_version": 1,
  "device_serial": "MN-0001",
  "session_id": "uuid",
  "batch_id": "uuid",
  "batch_sequence": 42,
  "first_sample_sequence": 8400,
  "last_sample_sequence": 8599,
  "created_at_device_utc": "2026-12-23T12:00:00.000Z",
  "samples": {
    "imu": [
      {
        "sequence": 8400,
        "time_monotonic_us": 42000000,
        "time_utc": "2026-12-23T12:00:00.000Z",
        "accel_m_s2": [0.02, -0.01, 9.80],
        "gyro_rad_s": [0.001, 0.0, -0.002],
        "mag_uT": [21.1, 3.4, -41.2],
        "quat_wxyz": [0.999, 0.0, 0.02, 0.01]
      }
    ],
    "gnss": [
      {"sequence": 21, "time_monotonic_us": 42000000, "time_utc": "2026-12-23T12:00:00.000Z", "lat_deg": 7.25, "lon_deg": 80.59, "alt_m": 500.0, "fix_quality": 3, "satellites": 10}
    ],
    "environment": [
      {"sequence": 21, "time_monotonic_us": 42000000, "time_utc": "2026-12-23T12:00:00.000Z", "pressure_pa": 100800.0, "temperature_c": 28.4, "relative_humidity_pct": 65.0}
    ]
  }
}
```

This is an illustrative schema, not a frozen sensor calibration or final unit declaration. Confirm BNO085 output frame, quaternion convention, axis convention, units, GNSS fix fields and actual environmental sensor capabilities before firmware/API contract freeze. Do not assume GNSS and environmental sensors run at the IMU rate.

## Contract rules

1. `device_serial` identifies the registered physical device. Authentication is provided separately by a unique device credential in the HTTPS request.
2. `session_id` is a UUID created once per acquisition run and persisted locally until closed/synchronized.
3. `batch_id` is a UUID generated once per batch and reused on retry. Server uniqueness makes retries idempotent.
4. Sample sequence numbers are monotonically increasing (`>= 0`) **per sensor stream** (`imu`, `gnss`, `environment`) within a `session_id`. Envelope `first_sample_sequence` and `last_sample_sequence` are optional summary fields; authoritative deduplication uses `(session_id, sequence)` per stream.
5. `time_monotonic_us` (`>= 0`) is required on every sample across `imu`, `gnss` and `environment` to preserve timing even when wall-clock time is not synchronized. `time_utc` (and `created_at_device_utc`) are optional/nullable and added only when a valid clock is available; do not invent timestamps.
6. Server acknowledgement includes accepted `batch_id`, `duplicate` flag, and per-stream `accepted_sequences` (`first`, `last`, `inserted`, `deduplicated`). Device removes a local batch only after valid acknowledgement.
7. Validate payload size, field ranges, units and schema version. Unknown schema versions are rejected with a clear response or quarantined; never silently reinterpret them.
8. Batches can contain different counts for IMU, GNSS and environmental samples because sensors may run at different rates.
9. Sample rate shown in the dashboard is derived from sample timestamps, not HTTP batch frequency.
10. The simulator should generate coherent, smooth physical scenarios with bounded noise/drift, not independent random values for every axis.

## Suggested simulator scenarios

- Stationary: gravity vector stable, gyro near zero with small bias/noise, stable orientation.
- Slow rotation: orientation/quaternion, gyro and gravity projection remain mathematically consistent.
- Rotating/vibrating machine: configurable periodic motion and vibration frequency/amplitude.
- Shock/transient: a time-limited acceleration event.
- GNSS movement: plausible trajectory, speed and bounded location noise; no unrealistic jumps each sample.
- Environmental drift: slow temperature/pressure variation.
- Network outage: buffer batches, lose connectivity, reconnect and resend without duplicates.
- Device fault: sensor timeout or low-battery condition for UI/error-path testing.
