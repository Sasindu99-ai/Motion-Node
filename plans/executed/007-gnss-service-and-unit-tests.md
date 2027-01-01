# Plan 007 — Hardware Verification Structure, ESP32-C6 GNSS Service Baseline & Kotlin GPS Reference Logger

**Status:** Executed  
**Repo:** `Motion-Node` (`feature/gnss-service-and-unit-tests`)

## 1. Objective

Establish the physical hardware verification folder structure (`hardware-tests/unit/` + `hardware-tests/system/`), build the reusable **ESP32-C6 SuperMini** firmware service architecture starting with `src/services/gnss` and `test_apps/gnss_unit_test` (with direct USB-C laptop batch capture and comparison scripts), and deliver a **Kotlin Android 10+** pure-GNSS reference batch logger app (`tools/gnss-ref-logger/`) with mobile storage export.

This slice ensures physical hardware unit tests directly exercise the production firmware services (avoiding throwaway sketches) while producing traceable SRS §8.3 verification evidence against a controlled smartphone GNSS reference.

## 2. Scope

**In scope (`Motion-Node` — `feature/gnss-service-and-unit-tests`)**

1. **Workspace hygiene & CI (`.gitignore`, `.github/workflows/ci.yml`, `README.md`):**
   - Add Android build/signing artifacts (`tools/gnss-ref-logger/.gradle/`, `tools/gnss-ref-logger/local.properties`, `*.apk`, `*.aab`, `*.jks`, `*.keystore`), `hardware-tests/.venv/`, and `hardware-tests/**/data/private/` (raw private GPS coordinates) to root `.gitignore`.
   - Extend `.github/workflows/ci.yml` with two new jobs:
     - `hardware-tests-checks`: Python quality gate (`uv sync --locked`, `uv run ruff format --check .`, `uv run ruff check .`, `uv run mypy .`, `uv run pytest -v`).
     - `firmware-host-tests`: host C unit tests (`cmake` + `ctest` on `firmware/tests/host/` using `gcc`).
   - Update `README.md` repository layout section to document `hardware-tests/` and `tools/`.

2. **Hardware Verification Workspace & GNSS Python Tooling (`hardware-tests/` — Issue `12.1.`):**
   - `hardware-tests/README.md`: test taxonomy (`unit/` vs `system/`), Test ID convention (`MN-HT-<SUBSYSTEM>-NNN`, `MN-ST-NNN`), SRS §8.3 test record template, and public-repo privacy rules for GPS data.
   - Directory scaffolding with concise placeholder `README.md` / `.gitkeep`:
     - `hardware-tests/unit/{gnss,imu,environment,power,enclosure}/`
     - `hardware-tests/system/{hil,field-trials,reports}/`
   - `hardware-tests/unit/gnss/test-plan.md`: full GNSS characterization plan covering:
     - Pure GNSS phone reference protocol (`LocationManager.GPS_PROVIDER` only, Airplane Mode ON + Location/GPS ON).
     - NEO-6M electrical safety checklist (verify onboard 3.3 V LDO before sweeping `VCC > 3.6 V`; never exceed `5.0 V` on breakout `VCC`; never exceed `3.3 V` on ESP32-C6 UART pins; record actual supply voltage and current).
     - Two-phase test matrix to avoid a 72-run explosion:
       - **Phase A (Voltage Sweep):** 1–2 controlled locations (`outdoor_covered` / near-window) × `open` cover across candidate supply voltages to identify stable vs. dropout/brownout voltages.
       - **Phase B (Location × Cover Matrix):** 6 locations (`outdoor_clear`, `outdoor_covered`, `building_f1`–`building_f4` vertically aligned) × 3 covers (`open`, `thick_plastic`, `thick_wood`, logging exact material & thickness in mm) at **nominal voltage** (e.g., `3.7 V` or `3.3 V`) and **low-battery edge voltage** from Phase A.
     - Experimental controls: separate `cold_start`, `warm_start`, `hot_start`, and `tracking` runs; consistent 1 Hz 60–120 s batch duration (or 180 s acquisition timeout if no fix); 30–50 cm separation between phone and GNSS patch antenna; patch antenna facing skyward; outdoor fixed benchmark averaging procedure; 4-story vertical alignment check.
     - Metrics: TTFF (s), Fix Rate (%), CEP50 / CEP95 / RMS / max horizontal error (m), altitude diff (m), top-4 mean `C/N0` (dB-Hz) & enclosure attenuation delta, HDOP.
   - **Unified Batch `.txt` File Contract (v1)** — shared verbatim by both laptop capture script and Kotlin Android app:
     - Filename: `YYYYMMDD_HHMMSSZ__<source>__<location>__<cover>__<voltage>__<start_mode>__<batch_id_short>.txt` (and optional `*_nmea.txt`).
     - Header lines prefixed with `# `: `format_version`, `batch_id`, `source`, `device_model`, `location`, `cover`, `supply_voltage_v`, `start_mode`, `provider`, `airplane_mode`, `started_utc`, `target_duration_s`, `notes`.
     - CSV columns: `sample_seq,utc_iso,unix_ms,elapsed_ms,has_fix,fix_quality,lat_deg,lon_deg,alt_m,accuracy_m,hdop,speed_m_s,sats_in_view,sats_used,top4_mean_cn0_dbhz,mean_cn0_dbhz,max_cn0_dbhz` (empty strings for missing values; emit 1 Hz rows even when `has_fix=0` so TTFF and fix rate remain exact).
   - `hardware-tests/pyproject.toml` + `uv.lock` (`pyserial` runtime; `pytest`, `ruff`, `mypy` dev).
   - `hardware-tests/unit/gnss/scripts/capture_gnss_batch.py`: connects to ESP32-C6 USB-C serial (115200 bps), supports `--list-ports`, tags batch metadata, parses ESP32 NDJSON (`gnss_sample` + `nmea`) plus `--raw-nmea-direct` fallback (for direct USB-TTL NEO-6M capture), flushes line-by-line to unified `.txt` + `*_nmea.txt`, and prints live terminal status (elapsed, fix, sats, top-4 `C/N0`, HDOP, TTFF).
   - `hardware-tests/unit/gnss/scripts/compare_gnss_vs_phone.py`: pure-Python UTC timestamp alignment (`<= 1500 ms` tolerance), computes Haversine CEP50/CEP95/RMS/max error, altitude diff, top-4 `C/N0` attenuation delta, TTFF, fix rate (%), optional absolute error against `--benchmark-lat` / `--benchmark-lon` / `--benchmark-alt`, and optional `--report-out` SRS §8.3 Markdown test record.
   - `hardware-tests/tests/test_gnss_tools.py`: unit tests covering batch parsing, NDJSON decoding, direct NMEA parsing, Haversine/CEP math, TTFF, `C/N0` stats, UTC pairing, and Markdown report generation.

3. **ESP32-C6 Firmware Service Baseline (`firmware/` — Issue `12.2.`):**
   - **ESP-IDF v5.x** targeting `esp32c6` (`CONFIG_IDF_TARGET="esp32c6"`, `CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG=y`).
   - `firmware/README.md`: ESP-IDF setup, wiring table (`ESP32-C6 SuperMini` <-> `u-blox NEO-6M`: `GPIO16 TX -> NEO-6M RX`, `GPIO17 RX <- NEO-6M TX`, `GND <-> GND`, `VCC` per LDO safety check), and build/flash commands for both `firmware/test_apps/gnss_unit_test/` and production `firmware/`.
   - `firmware/CMakeLists.txt`, `firmware/sdkconfig.defaults`, `firmware/main/{CMakeLists.txt,app_main.c}` (thin shim calling `motionnode_app_main()` in `firmware/src/main.c`).
   - `firmware/src/CMakeLists.txt` (registers `src` component exposing `config/`, `models/`, `services/gnss/`, `controllers/`).
   - `firmware/src/config/board_pins.h`: `ESP32-C6 SuperMini` pin definitions (`MN_GNSS_UART_PORT=UART_NUM_1`, `MN_GNSS_UART_TX_GPIO=16`, `MN_GNSS_UART_RX_GPIO=17`, `MN_GNSS_UART_BAUD=9600`) with explicit strapping-pin (`GPIO4`, `GPIO5`, `GPIO8`, `GPIO9`, `GPIO15`) and native USB (`GPIO12`, `GPIO13`) comments.
   - `firmware/src/models/telemetry_types.h`: `mn_gnss_sample_t` (aligned with `docs/device/telemetry-contract.md` v1), `mn_gnss_diagnostics_t` (`satellites_in_view`, `satellites_used`, `hdop`, `vdop`, `pdop`, `speed_m_s`, `top4_mean_cn0_dbhz`, `mean_cn0_dbhz`, `max_cn0_dbhz`, `ttff_ms`, `sentences_ok`, `checksum_errors`, `uart_rx_bytes`), and forward-looking `mn_imu_sample_t` / `mn_env_sample_t` structs.
   - `firmware/src/services/gnss/nmea_parser.{h,c}`: pure ISO C11 (zero ESP-IDF includes, zero `malloc`), strict XOR `*HH` checksum validation, talker-agnostic `GGA` / `GSA` / `GSV` / `RMC` parsing (safe empty-field scanner, no `strtok`), and `top4_mean_cn0_dbhz` / `mean_cn0_dbhz` / `max_cn0_dbhz` across complete `GSV` cycles.
   - `firmware/src/services/gnss/gnss_service.{h,c}`: ESP-IDF UART1 driver, line framing, optional raw NMEA callback, `esp_timer_get_time()` monotonic microsecond timestamps, TTFF tracking, monotonic sequence counter, and thread-safe snapshot API (`gnss_service_init`, `gnss_service_start`, `gnss_service_poll`, `gnss_service_get_latest`, `gnss_service_deinit`).
   - `firmware/src/controllers/`: interface header stubs (`provisioning_controller.h`, `session_controller.h`, `telemetry_controller.h`) and `README.md` establishing the service-vs-controller boundary.
   - `firmware/src/main.c`: minimal production entry point initializing logging and `gnss_service` (ready for subsequent `sd`, `imu`, `environment`, and `controllers` slices).
   - `firmware/test_apps/gnss_unit_test/`: standalone ESP-IDF project importing `../../src` via `EXTRA_COMPONENT_DIRS`, emitting 1 Hz NDJSON `gnss_sample` frames + raw `nmea` lines over USB-C Serial/JTAG (`115200` bps) directly consumable by `capture_gnss_batch.py`.
   - `firmware/tests/host/{CMakeLists.txt,test_nmea_parser.c}`: host C unit tests covering NEO-6M `$GP*` frames, multi-constellation `$GN*` frames, bad checksums, empty/no-fix frames, S/W hemispheres, and `C/N0` top-4 statistics.

4. **Kotlin Android 10+ GPS Reference Batch Logger App (`tools/gnss-ref-logger/` — Issue `12.3.`):**
   - Scaffold with `android create empty-activity --name="MotionNode GNSS Logger" --application-id="lk.ac.pdn.motionnode.gnsslogger" --namespace="lk.ac.pdn.motionnode.gnsslogger" --min-sdk=29 --output=d:\Dev\Python\Motion-Node\tools\gnss-ref-logger`.
   - Package structure:
     - `model/`: `BatchConfig`, `GnssSampleRecord`, `BatchSummary`, `LiveGnssState`.
     - `data/`: `BatchFileFormatter` (implements Unified Batch `.txt` File Contract v1), `BatchRepository` (app-private crash-safe line-flushed storage + `MediaStore.Downloads` export to `Downloads/MotionNode-GNSS-Tests/` + `FileProvider` Share + SAF Save-As).
     - `service/`: `GnssLoggingService` foreground service (`foregroundServiceType="location"`, `PARTIAL_WAKE_LOCK`, `LocationManager.GPS_PROVIDER` **only** — never `FusedLocationProvider` — `GnssStatus.Callback` for `C/N0` and satellite counts, optional `OnNmeaMessageListener`, 1 Hz ticker logging no-fix rows + TTFF + auto-stop timer).
     - `ui/`: Material 3 Compose `Record` + `Saved Batches` tabs featuring Airplane Mode / GPS / Permission status banner, tag selectors (location, cover, voltage, start mode, duration, notes), live telemetry card, and one-tap Export / Export All / Save-As / Share / Delete actions.
   - JVM unit tests (`BatchFileFormatterTest.kt`) verifying filename sanitization, `# ` metadata headers, CSV formatting with nulls/no-fix rows, and `top4_mean_cn0_dbhz` / `mean_cn0_dbhz` / `max_cn0_dbhz` statistics.
   - `tools/gnss-ref-logger/README.md`: build commands, APK path, `adb install` / sideload guide, and field-test checklist (Airplane Mode ON + GPS ON).

**Out of scope** (later plans)
- Production VPS setup, Dockerfiles, reverse proxy, and `prod` CD pipelines (Plan `008`, Backlog).
- Firmware `sd`, `imu` (BNO085), `environment`, and `power` services and their unit-test runners (Plan `009+`).
- Firmware SoftAP Wi-Fi provisioning, NVS credential storage, offline queue sync, and HTTPS telemetry uploader (`controllers/` implementation, Plan `009+`).
- Integrated multi-sensor HIL and mechanical/structural field trials (`hardware-tests/system/`, Plan `009+`).

## 3. Issues & Branches

| No. | Issue title | Repo | Parent | Priority | Size | Branch |
|---|---|---|---|---|---|---|
| 12. | Hardware verification structure, ESP32-C6 GNSS firmware service baseline, and Kotlin GPS reference logger | `Motion-Node` | — | Major | L | `feature/gnss-service-and-unit-tests` |
| 12.1. | Hardware verification structure (unit + system), GNSS test plan, laptop serial capture & comparison scripts | `Motion-Node` | 12. | Major | S | `feature/gnss-service-and-unit-tests` |
| 12.2. | ESP32-C6 firmware service architecture (`src/services/gnss`) and GNSS unit-test runner | `Motion-Node` | 12. | Major | M | `feature/gnss-service-and-unit-tests` |
| 12.3. | Kotlin Android (10+) GPS reference batch logger app with mobile storage export | `Motion-Node` | 12. | Major | M | `feature/gnss-service-and-unit-tests` |

## 4. SRS Traceability

| Requirement | Satisfied by |
|---|---|
| FR-15 (acquire and timestamp samples from installed sensors) | `gnss_service` (`esp_timer_get_time()` monotonic µs timestamps + UTC when valid) |
| FR-28 (record software/device test evidence and validation results) | `hardware-tests/` structure, SRS §8.3 test record template, and `compare_gnss_vs_phone.py --report-out` |
| FR-34 (new — reusable-service unit-test runners, paired pure-GNSS reference logging, and traceable hardware-test artifacts) | `firmware/src/services/gnss`, `firmware/test_apps/gnss_unit_test`, `capture_gnss_batch.py`, `tools/gnss-ref-logger/`, `hardware-tests/unit/gnss/` |
| NFR-08 (expose sensor/upload/disconnect diagnostics) | `mn_gnss_diagnostics_t` (`ttff_ms`, `checksum_errors`, `uart_rx_bytes`, `C/N0`, HDOP, satellite counts) |
| NFR-18 (automated CI on PRs and pushes to `dev`/`main`) | New `hardware-tests-checks` and `firmware-host-tests` jobs in `.github/workflows/ci.yml` |
| SRS §8.2 & §8.3 (firmware + HIL verification) | Host C parser unit tests + on-device GNSS unit-test runner + field-test matrix plan |
| TBD-01 (exact hardware models) | Updated to confirm **ESP32-C6 SuperMini** and **u-blox NEO-6M** (BNO085 breakout & environmental module still TBD) |

## 5. Decisions

| ID | Decision | Selected choice | Rationale |
|---|---|---|---|
| D-01 | Firmware toolchain | **ESP-IDF v5.x (`idf.py`)** targeting `esp32c6` | Matches `AGENTS.md` default and provides native ESP32-C6 Wi-Fi 6, FreeRTOS, SoftAP, and NVS security APIs. See [ADR-0001](../docs/architecture/adr/0001-esp32-c6-supermini-and-service-firmware-layout.md). |
| D-02 | MCU & UART pinout | **ESP32-C6 SuperMini**: native USB-C Serial/JTAG (`GPIO12`/`GPIO13`) for laptop console; **UART1 on GPIO16 (`TX`) / GPIO17 (`RX`) @ 9600 bps** for NEO-6M | Keeps strapping pins (`GPIO4`, `GPIO5`, `GPIO8`, `GPIO9`, `GPIO15`) clear and leaves USB-C dedicated to direct laptop batch capture. |
| D-03 | Unified batch `.txt` format (v1) | `# ` metadata header + fixed CSV columns, emitting 1 Hz rows even when `has_fix=0` | Exact parity between Android phone batches and laptop ESP32 captures simplifies alignment, TTFF, and fix-rate math. |
| D-04 | Android reference provider | **Android 10+ (`minSdk = 29`)**, **`LocationManager.GPS_PROVIDER` only** + `GnssStatus.Callback` (`C/N0`) + Airplane Mode reminder | Avoids `FusedLocationProvider` Wi-Fi/cell fallback indoors so comparisons stay strictly GNSS-to-GNSS. |
| D-05 | GNSS field-test sequence | **Two-phase matrix** (Phase A voltage sweep -> Phase B Location × Cover at nominal + low-battery edge voltage) + NEO-6M LDO safety check | Prevents 72-run test explosion and protects the NEO-6M module and 3.3 V ESP32-C6 UART pins. |
| D-06 | Public-repo privacy | Gitignore `hardware-tests/**/data/private/`, `*.apk`, `*.aab`, `*.jks`, `*.keystore`, `local.properties` | Prevents committing private home GPS coordinates, build binaries, or signing keys. |

## 6. Preconditions

- Remote branch `origin/feature/gnss-service-and-unit-tests` created from `dev` (`51f7ee9`, verified).
- Local tooling observed: `uv 0.11.14`, Java 17, `android` CLI (`1.0.15857036`), `ANDROID_HOME=C:\Users\ASUS\AppData\Local\Android\sdk`, `cmake`.
- ESP-IDF (`idf.py`) and host `gcc` are not currently installed on this workstation; host C unit tests run in GitHub Actions CI (`firmware-host-tests`), and `idf.py build` runs once ESP-IDF v5.x is installed locally.

## 7. Implementation Steps (`Motion-Node` — `feature/gnss-service-and-unit-tests`)

1. **Branch checkout & workspace hygiene:**
   - Check out `feature/gnss-service-and-unit-tests`.
   - Update `.gitignore`, `.github/workflows/ci.yml`, and `README.md`.
2. **Hardware verification structure & Python GNSS tooling (`hardware-tests/`):**
   - Create `hardware-tests/README.md` and `unit/` + `system/` scaffolding directories.
   - Write `hardware-tests/unit/gnss/test-plan.md` incorporating the two-phase matrix, NEO-6M LDO safety check, Airplane Mode / pure-GNSS rules, controls, and unified batch `.txt` format v1.
   - Create `hardware-tests/pyproject.toml` (+ `uv lock`), `hardware-tests/unit/gnss/scripts/capture_gnss_batch.py`, `hardware-tests/unit/gnss/scripts/compare_gnss_vs_phone.py`, and `hardware-tests/tests/test_gnss_tools.py`.
3. **ESP32-C6 firmware service baseline (`firmware/`):**
   - Create `firmware/README.md`, `CMakeLists.txt`, `sdkconfig.defaults`, `main/{CMakeLists.txt,app_main.c}`.
   - Create `firmware/src/` component (`CMakeLists.txt`, `main.c`, `config/board_pins.h`, `models/telemetry_types.h`, `services/gnss/nmea_parser.{h,c}`, `services/gnss/gnss_service.{h,c}`, `controllers/` header stubs + `README.md`).
   - Create `firmware/test_apps/gnss_unit_test/` (`CMakeLists.txt`, `sdkconfig.defaults`, `main/{CMakeLists.txt,test_main.c}`).
   - Create `firmware/tests/host/` (`CMakeLists.txt`, `test_nmea_parser.c`).
4. **Kotlin Android 10+ GPS reference batch logger (`tools/gnss-ref-logger/`):**
   - Scaffold with `android create empty-activity --min-sdk=29`.
   - Implement `model/`, `data/` (`BatchFileFormatter`, `BatchRepository`), `service/` (`GnssLoggingService`), `ui/` (Material 3 Compose `Record` + `Saved Batches`), `AndroidManifest.xml`, `FileProvider` config, and `README.md`.
   - Add JVM unit tests (`BatchFileFormatterTest.kt`).

## 8. Quality Gate (must be observed green during execution)

- **`hardware-tests/`:**
  - `uv sync`
  - `uv run ruff format --check .`
  - `uv run ruff check .`
  - `uv run mypy .`
  - `uv run pytest -v`
- **`tools/gnss-ref-logger/`:**
  - `.\gradlew.bat testDebugUnitTest assembleDebug` (confirming unit tests pass and `app-debug.apk` builds cleanly)
- **`firmware/`:**
  - Host C unit tests (`cmake` + `ctest` on `firmware/tests/host/`): run locally if `gcc` is available; otherwise confirm CI job syntax and explicitly report `idf.py build` / host-C local tool status as pending installation.
- **Workspace hygiene:**
  - `docker compose config -q && docker compose --profile simulator config -q`
  - Tracked-secret check (no `.env`, `*.pem`, `*.key`, `*.crt`, `*.jks`, `*.keystore`, `*.apk`, or `data/private/` files tracked)
  - `git status -uall -s`

## 9. Post-Execution Manual Steps

1. Commit and push `feature/gnss-service-and-unit-tests` in `Motion-Node`.
2. Open PR `feature/gnss-service-and-unit-tests` -> `dev` with `Closes #12` (and sub-issue `Closes #...` lines if created).
3. Observe GitHub Actions CI (`workspace-checks`, `simulator-checks`, `hardware-tests-checks`, `firmware-host-tests`) pass before merging.
4. Sideload `app-debug.apk` onto an Android 10+ phone, install ESP-IDF v5.x on the workstation, flash `firmware/test_apps/gnss_unit_test/`, and execute `hardware-tests/unit/gnss/test-plan.md`.
