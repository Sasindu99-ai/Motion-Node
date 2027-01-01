# GNSS Unit Test Plan (`u-blox NEO-6M` + `ESP32-C6 SuperMini`)

**Test Series ID:** `MN-HT-GNSS`  
**Version:** 1.0  
**Date:** 2027-01-01  
**Related Requirements:** `FR-15`, `FR-28`, `FR-34`, `NFR-08`, `SRS §8.3`, `TBD-01`

---

## 1. Objective

Characterize the **u-blox NEO-6M** GNSS module driven by the reusable production firmware service (`firmware/src/services/gnss/`) on the **ESP32-C6 SuperMini** across:
1. Supply voltage stability / dropout behavior.
2. Sky-view environments (clear outdoor, covered outdoor, and 4 floors of a building).
3. Potential enclosure materials (open air, thick plastic, thick wood).

A smartphone running `tools/gnss-ref-logger/` serves as a **controlled relative GNSS reference** (not surveyed ground truth).

---

## 2. Test Hardware & Wiring

| Item | Details |
|---|---|
| Device Under Test (DUT) | **ESP32-C6 SuperMini** running `firmware/test_apps/gnss_unit_test/` |
| GNSS Module | **u-blox NEO-6M** breakout with ceramic patch antenna |
| UART Link | `ESP32-C6 GPIO16 (TX)` -> `NEO-6M RX`; `ESP32-C6 GPIO17 (RX)` <- `NEO-6M TX` (`9600 bps`, 8N1) |
| Ground | Common `GND` between bench PSU / supply, NEO-6M, and ESP32-C6 |
| Laptop Capture Link | Native USB-C Serial/JTAG (`115200 bps`) -> `capture_gnss_batch.py` |
| Reference Receiver | Android 10+ phone running **MotionNode GNSS Logger** (`LocationManager.GPS_PROVIDER` ONLY) |

---

## 3. Mandatory Electrical Safety Checklist (Complete Before Phase A)

- [ ] **Inspect the NEO-6M breakout board for an onboard 3.3 V LDO** (typically a 3-pin or 5-pin SOT-23 regulator marked `662K` / `RT9193` / `KB33` / `MIC5205` near `VCC`).
  - **If LDO is present:** `VCC` is typically rated `3.3 V – 5.0 V`. **Never exceed `5.0 V`.** Expect LDO dropout around `~3.4–3.5 V` depending on regulator.
  - **If bare NEO-6M module (NO LDO):** `VCC` is strictly **`2.7 V – 3.6 V` max.** Do **NOT** apply `3.7 V`, `4.2 V`, or `5.0 V`.
- [ ] **UART Logic Safety:** ESP32-C6 GPIOs are **`3.3 V` max (not 5 V tolerant).** Verify NEO-6M `TX` idles at `<= 3.3 V` before connecting `GPIO17 (RX)`.
- [ ] **Bench Supply Current Limit:** Set current limit to `150–200 mA` during voltage sweeps and log measured actual voltage at the module `VCC` pin and current draw (`mA`).
- [ ] **No short circuits:** Confirm `VCC`/`GND` polarity with a multimeter before powering on.

---

## 4. Reference Receiver Rules (Pure GNSS — No Wi-Fi/Cell Blending)

1. Turn **Airplane Mode ON** on the Android test phone.
2. Turn **Location / GPS ON** (keep Wi-Fi and Mobile Data **OFF**; confirm Wi-Fi Scanning & Bluetooth Scanning in Location Services are **OFF** if your device allows).
3. Use the **MotionNode GNSS Logger** app (`tools/gnss-ref-logger/`), which queries **`LocationManager.GPS_PROVIDER` strictly** (never `FusedLocationProvider`).
4. Verify the app's status banner shows:
   - `GPS Provider: ENABLED`
   - `Location Permission: GRANTED`
   - `Airplane Mode: ON`

---

## 5. Experimental Controls

- **Antenna Separation:** Keep the phone **30–50 cm** away from the NEO-6M ceramic patch antenna so the phone body/RF does not detune the small ceramic patch.
- **Antenna Orientation:** Place the ceramic patch face **flat and skyward** on a non-metallic surface in every test. Keep orientation identical across covers.
- **Start Mode Control** (record exact mode in every batch):
  - `cold_start`: power disconnected long enough to lose ephemeris/time (or backup battery drained/disconnected), or wait after reset before testing acquisition sensitivity (~-146 dBm).
  - `warm_start`: recent almanac/time retained, new ephemeris fetch.
  - `hot_start`: brief power cycle with valid ephemeris retained.
  - `tracking`: carry an already-locked receiver to the test spot (measures tracking sensitivity, ~-160 dBm — **never mix with cold-start acquisition runs**).
- **Batch Duration:** Consistent **1 Hz for 120 s** (or **60 s** minimum once locked; **180 s timeout** for weak/indoor acquisition runs). Keep `has_fix=0` rows logged so TTFF and fix rate are exact.
- **Cover Characterization:** Record the exact material and thickness (e.g., `thick_plastic: 5 mm ABS sheet`, `thick_wood: 18 mm plywood`) in the batch `--notes` field.
- **Outdoor Fixed Benchmark:** Before starting outdoor runs at a clear spot, collect one **15–20 min open-sky static average** (or record a known physical landmark coordinate) so both NEO-6M and phone can be compared against a stable reference.
- **4-Story Building Vertical Alignment Trick:** Select spots on `building_f1`, `building_f2`, `building_f3`, and `building_f4` **directly vertically above each other** (same stairwell/balcony/corridor edge). True `(lat, lon)` is identical across all four floors, and altitude increments by floor height (~3.0–3.5 m/floor), allowing horizontal scatter and altitude-bias checks even when indoor fixes degrade.

---

## 6. Two-Phase Test Matrix (Avoids 72-Run Explosion)

Running every combination blindly (`6 locations × 3 covers × 4 voltages = 72 runs`, ~4+ hours) wastes time. Execute in **two phases**:

### Phase A — Supply Voltage Sweep (Find Stable & Dropout Voltages)

Run at **1–2 controlled locations** (`outdoor_covered` and/or near-window weak signal) with **`open`** cover (`tracking` or consistent `cold_start` — keep identical across voltages):

| Test ID | Location | Cover | Supply Voltage | Measure |
|---|---|---|---|---|
| `MN-HT-GNSS-001` | `outdoor_covered` | `open` | `5.0V` *(only if LDO confirmed)* | V_pin, I_mA, TTFF, fix %, top-4 C/N0, HDOP |
| `MN-HT-GNSS-002` | `outdoor_covered` | `open` | `4.2V` *(only if LDO confirmed)* | V_pin, I_mA, TTFF, fix %, top-4 C/N0, HDOP |
| `MN-HT-GNSS-003` | `outdoor_covered` | `open` | `3.7V` *(only if LDO confirmed)* | V_pin, I_mA, TTFF, fix %, top-4 C/N0, HDOP |
| `MN-HT-GNSS-004` | `outdoor_covered` | `open` | `3.5V` | V_pin, I_mA, TTFF, fix %, top-4 C/N0, HDOP |
| `MN-HT-GNSS-005` | `outdoor_covered` | `open` | `3.3V` | V_pin, I_mA, TTFF, fix %, top-4 C/N0, HDOP |
| `MN-HT-GNSS-006` | `outdoor_covered` | `open` | `3.0V` *(low-battery edge)* | V_pin, I_mA, TTFF, fix %, top-4 C/N0, HDOP |

From Phase A, pick two voltages for Phase B:
1. **`V_nom`** (nominal operating voltage, e.g., `3.7V` or `3.3V`).
2. **`V_low`** (lowest stable edge voltage before brownout/reset/severe C/N0 drop).

### Phase B — Full Location × Antenna Cover Matrix

Run at **`V_nom`** first, then repeat key spots (or all) at **`V_low`**:

| Location tag | Description | Covers to test |
|---|---|---|
| `outdoor_clear` | Open sky, minimal obstruction | `open`, `thick_plastic`, `thick_wood` |
| `outdoor_covered` | Roof/awning/porch overhang | `open`, `thick_plastic`, `thick_wood` |
| `building_f1` | Floor 1 (vertically aligned column) | `open`, `thick_plastic`, `thick_wood` |
| `building_f2` | Floor 2 (vertically aligned column) | `open`, `thick_plastic`, `thick_wood` |
| `building_f3` | Floor 3 (vertically aligned column) | `open`, `thick_plastic`, `thick_wood` |
| `building_f4` | Floor 4 (vertically aligned column) | `open`, `thick_plastic`, `thick_wood` |

*(18 runs at `V_nom` + targeted `V_low` runs; ~60–90 minutes total.)*

---

## 7. Metrics Evaluated (Do Not Rely on Lat/Lon Alone)

- **Top-4 mean `C/N0` (dB-Hz)**, mean `C/N0`, max `C/N0` — primary indicator of **enclosure RF attenuation** (`open` vs. `thick_plastic` vs. `thick_wood` delta in dB-Hz).
- **TTFF (s)** — time from batch start to first valid fix (`has_fix=1`).
- **Fix Rate (%)** — percentage of 1 Hz samples with `has_fix=1`.
- **HDOP** & **Satellites (in-view / used)** — geometry and lock quality.
- **CEP50 / CEP95 / RMS / Max horizontal error (m)** — relative to UTC-aligned phone reference (and absolute vs. outdoor benchmark if provided).
- **Altitude difference (m)** — mean, median, and std dev (useful for 4-story vertical consistency).
- **Static horizontal scatter (m)** — CEP50/CEP95 of each receiver around its own median.

---

## 8. Unified Batch `.txt` File Format (v1)

Both `capture_gnss_batch.py` (laptop) and `MotionNode GNSS Logger` (Android) write identical v1 `.txt` files:

- **Filename:** `YYYYMMDD_HHMMSSZ__<source>__<location>__<cover>__<voltage>__<start_mode>__<batch_id_short>.txt`
- **Companion NMEA file:** same base name ending in `_nmea.txt`
- **Metadata header lines:** `# key: value`
  - `format_version`, `batch_id`, `source`, `device_model`, `location`, `cover`, `supply_voltage_v`, `start_mode`, `provider`, `airplane_mode`, `started_utc`, `target_duration_s`, `notes`
- **CSV columns:**
  `sample_seq,utc_iso,unix_ms,elapsed_ms,has_fix,fix_quality,lat_deg,lon_deg,alt_m,accuracy_m,hdop,speed_m_s,sats_in_view,sats_used,top4_mean_cn0_dbhz,mean_cn0_dbhz,max_cn0_dbhz`

Missing fields are written as empty strings. **Never delete `has_fix=0` rows.**

---

## 9. Capture & Comparison Commands (Laptop)

```powershell
cd hardware-tests

# 1. List available serial ports
uv run python unit/gnss/scripts/capture_gnss_batch.py --list-ports

# 2. Capture a 120 s batch from ESP32-C6 SuperMini (USB-C Serial/JTAG @ 115200)
uv run python unit/gnss/scripts/capture_gnss_batch.py `
  --port COM5 `
  --location outdoor_clear `
  --cover open `
  --voltage 3.7V `
  --start-mode tracking `
  --duration 120 `
  --notes "patch facing skyward, 40 cm from phone, I=42mA"

# 3. Direct USB-TTL NEO-6M fallback (no ESP32 in path)
uv run python unit/gnss/scripts/capture_gnss_batch.py `
  --port COM6 --baud 9600 --raw-nmea-direct `
  --location outdoor_clear --cover open --voltage 3.3V --start-mode cold_start --duration 180

# 4. Compare NEO-6M batch vs. exported Android phone batch & emit SRS §8.3 report
uv run python unit/gnss/scripts/compare_gnss_vs_phone.py `
  --gnss unit/gnss/data/private/<neo6m_batch>.txt `
  --phone unit/gnss/data/private/<phone_batch>.txt `
  --test-id MN-HT-GNSS-010 `
  --report-out unit/gnss/reports/MN-HT-GNSS-010.md
```

> **Privacy reminder:** Save raw captures under `unit/gnss/data/private/` (gitignored). Inspect any generated Markdown report before committing to ensure no private home coordinates are published.
