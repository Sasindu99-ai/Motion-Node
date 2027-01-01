# MotionNode Hardware Verification (`hardware-tests/`)

This directory stores physical-product test plans, laptop capture/analysis tools, test datasets, and SRS §8.3 verification records for **MotionNode**.

## Directory Structure

```text
hardware-tests/
├── pyproject.toml              # Shared Python environment for hardware-test scripts (uv)
├── uv.lock
├── tests/                      # Automated unit tests for capture/analysis scripts
├── unit/                       # Component / subsystem bench & field characterization
│   ├── gnss/                   # u-blox NEO-6M characterization & phone-reference comparison
│   │   ├── test-plan.md
│   │   ├── scripts/            # capture_gnss_batch.py, compare_gnss_vs_phone.py
│   │   ├── data/               # Sanitized/public logs only (private logs go in data/private/)
│   │   └── reports/            # Completed SRS §8.3 Markdown test records
│   ├── imu/                    # Future: BNO085 drift, noise, static orientation accuracy
│   ├── environment/            # Future: barometer & temperature calibration/response
│   ├── power/                  # Future: 1S battery runtime, regulator dropout, thermals
│   └── enclosure/              # Future: IP65 / pressure-vent / RF attenuation summary
└── system/                     # Integrated HIL & full-system verification (later slices)
    ├── hil/                    # Multi-sensor jitter, Wi-Fi upload + sampling, offline buffer
    ├── field-trials/           # End-to-end mechanical/structural field tests
    └── reports/                # Integrated system test reports
```

## Test ID Convention

- **Unit / subsystem tests:** `MN-HT-<SUBSYSTEM>-NNN` (e.g., `MN-HT-GNSS-001`, `MN-HT-IMU-001`, `MN-HT-PWR-001`)
- **System / HIL tests:** `MN-ST-NNN` (e.g., `MN-ST-001`)

## SRS §8.3 Test Record Template

Every completed test record saved under `reports/` should include:

```markdown
# <Test ID>: <Short Title>

- **Date (UTC):** YYYY-MM-DD
- **Tester(s):** <name / initials>
- **Hardware setup:** <MCU board, sensor breakout, antenna, enclosure/cover + thickness mm, supply V / mA>
- **Firmware / App version:** <git commit or tag, ESP-IDF version, Android logger version>
- **Reference instrument:** <device model, provider, Airplane Mode state>
- **Procedure:** <reference to test-plan.md section + deviations>
- **Expected result:** <quantitative target or comparison basis>
- **Observed result:** <measured summary table>
- **Evidence / log paths:** <filenames of batch .txt and *_nmea.txt logs>
- **Outcome:** PASS / FAIL / INCONCLUSIVE
- **Notes / follow-ups:** <anomalies, environmental conditions, next actions>
```

## Public-Repository Privacy Rules

This repository may be public. **Never commit:**
- Raw GPS coordinates from homes, dorms, or private locations.
- Unsanitized phone/device logs containing personal metadata.

Store raw field-capture files under `hardware-tests/unit/<subsystem>/data/private/`, which is ignored by `.gitignore`. Only commit anonymized/synthetic samples or summarized reports with sensitive coordinates removed/redacted where needed.
