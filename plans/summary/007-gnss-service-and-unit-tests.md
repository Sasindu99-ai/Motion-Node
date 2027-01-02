# Summary — Plan 007: Hardware Verification Structure, ESP32-C6 GNSS Service Baseline & Kotlin GPS Reference Logger

**Plan:** [executed/007-gnss-service-and-unit-tests.md](../executed/007-gnss-service-and-unit-tests.md)  
**Repo:** `Motion-Node` (`feature/gnss-service-and-unit-tests`)  
**Issues:** `12.` (parent), `12.1.`, `12.2.`, `12.3.`  
**Date:** 2027-01-01

## What Was Delivered

### 1. Architecture Decision, Docs & CI (`Motion-Node`)
- Created [ADR-0001](../../docs/architecture/adr/0001-esp32-c6-supermini-and-service-firmware-layout.md) documenting the **ESP32-C6 SuperMini** target (`CONFIG_IDF_TARGET="esp32c6"`, native USB-C Serial/JTAG, **UART1 on GPIO16 TX / GPIO17 RX @ 9600 bps**), shared `firmware/src/` component layout, and pure-C parser separation.
- Updated [docs/SRS.md](../../docs/SRS.md): updated prototype references to **ESP32-C6 SuperMini**, added **`FR-34`**, and updated **`TBD-01`** to confirm **ESP32-C6 SuperMini** and **u-blox NEO-6M**.
- Updated [README.md](../../README.md), [.gitignore](../../.gitignore) (Android build/signing keys + `hardware-tests/**/data/private/`), and [plans/MASTER_PLAN.md](../MASTER_PLAN.md).
- Extended [.github/workflows/ci.yml](../../.github/workflows/ci.yml):
  - Expanded secret hygiene regex (`*.jks`, `*.keystore`, `*.apk`, `*.aab`).
  - Added `hardware-tests-checks` (`uv sync --locked`, Ruff format/lint, Mypy, Pytest).
  - Added `firmware-host-tests` (`cmake` + `ctest` on `firmware/tests/host/`).
  - Added `android-logger-checks` (JDK 17, `./gradlew testDebugUnitTest assembleDebug`, uploads `motionnode-gnss-logger-debug-apk` artifact).

### 2. Hardware Verification Workspace & Python GNSS Tooling (Issue `12.1.`)
- `hardware-tests/README.md` (Test ID scheme `MN-HT-*` / `MN-ST-*`, SRS §8.3 test record template, public-repo privacy rules).
- Scaffolding directories: `hardware-tests/unit/{gnss,imu,environment,power,enclosure}/` and `hardware-tests/system/{hil,field-trials,reports}/`.
- `hardware-tests/unit/gnss/test-plan.md`: NEO-6M LDO safety checklist, Airplane Mode / pure-GNSS protocol, two-phase test matrix (Phase A voltage sweep -> Phase B Location × Cover matrix at `V_nom` & `V_low`), experimental controls (`cold_start`/`warm_start`/`hot_start`/`tracking`, 30–50 cm spacing, skyward patch antenna, outdoor benchmark, 4-story vertical alignment), and Unified Batch `.txt` File Contract v1.
- `hardware-tests/pyproject.toml`, `hardware-tests/uv.lock`, `hardware-tests/unit/__init__.py`, `hardware-tests/unit/gnss/__init__.py`.
- `hardware-tests/unit/gnss/scripts/{__init__.py,batch_format.py,capture_gnss_batch.py,compare_gnss_vs_phone.py}`.
- `hardware-tests/tests/test_gnss_tools.py` (6 unit tests).

### 3. ESP32-C6 Firmware Service Baseline (Issue `12.2.`)
- `firmware/README.md`, `firmware/CMakeLists.txt`, `firmware/sdkconfig.defaults`, `firmware/main/{CMakeLists.txt,app_main.c}`.
- Shared ESP-IDF component `firmware/src/`:
  - `CMakeLists.txt`, `main.h`, `main.c`
  - `config/board_pins.h` (`ESP32-C6-SuperMini`, UART1 `GPIO16`/`GPIO17` @ `9600 bps`)
  - `models/telemetry_types.h` (`mn_gnss_sample_t`, `mn_gnss_diagnostics_t`, `mn_gnss_snapshot_t`, forward stubs `mn_imu_sample_t`, `mn_env_sample_t`)
  - `services/gnss/nmea_parser.{h,c}` (pure ISO C11, zero ESP-IDF deps, zero heap, strict checksum, talker-agnostic `GGA`/`GSA`/`GSV`/`RMC`, `top4_mean_cn0_dbhz`)
  - `services/gnss/gnss_service.{h,c}` (ESP-IDF UART1 driver, raw NMEA callback, `esp_timer_get_time()` monotonic µs timestamps, TTFF tracking, mutex-protected snapshot API)
  - `controllers/{README.md,provisioning_controller.h,session_controller.h,telemetry_controller.h}` (interface stubs)
- `firmware/test_apps/gnss_unit_test/{CMakeLists.txt,sdkconfig.defaults,main/CMakeLists.txt,main/test_main.c}` (imports `../../src`, emits 1 Hz NDJSON `gnss_sample` + raw `nmea` lines over USB-C Serial/JTAG).
- `firmware/tests/host/{CMakeLists.txt,test_nmea_parser.c}` (pure-C host tests).

### 4. Kotlin Android 10+ Pure-GNSS Reference Logger (Issue `12.3.`)
- Scaffolded `tools/gnss-ref-logger/` (`minSdk = 29`, `compileSdk = 37`, `targetSdk = 37`, package `lk.ac.pdn.motionnode.gnsslogger`, zero `FusedLocationProvider` dependency).
- `model/BatchModels.kt`, `data/BatchFileFormatter.kt` (fixed Kotlin `Regex.replace` call; matches Unified Batch `.txt` v1 contract), `data/BatchRepository.kt` (crash-safe line-flushed storage + `MediaStore.Downloads` export to `Downloads/MotionNode-GNSS-Tests/` + SAF Save-As + `FileProvider` Share).
- `service/GnssLoggingService.kt` (location Foreground Service, partial wake lock, **`LocationManager.GPS_PROVIDER` ONLY**, `GnssStatus.Callback` for `C/N0` & satellite counts, optional `OnNmeaMessageListener`, 1 Hz ticker logging `has_fix=0` rows).
- `ui/GnssLoggerApp.kt` & `MainActivity.kt` (Material 3 Compose `Record` + `Saved` tabs, Airplane Mode / GPS / permission status banner, preset + custom tags, live telemetry card, Export All / Downloads / Save As / Share / Delete).
- `app/src/test/kotlin/lk/ac/pdn/motionnode/gnsslogger/data/BatchFileFormatterTest.kt` and `tools/gnss-ref-logger/README.md`.

## Quality Gate Results (Observed)

| Check | Result | Notes |
|---|---|---|
| `hardware-tests`: `uv run ruff format --check .` | **PASS** | `16 files already formatted` (re-run at archive) |
| `hardware-tests`: `uv run ruff check .` | **PASS** | `All checks passed!` |
| `hardware-tests`: `uv run mypy .` | **PASS** | `Success: no issues found in 7 source files` |
| `hardware-tests`: `uv run pytest -v` | **PASS** | `6 passed` |
| Workspace: `docker compose config -q` + `--profile simulator` | **PASS** | `COMPOSE_EXIT=0` |
| Workspace: tracked-secret hygiene scan | **PASS** | Zero `.env`, `*.pem`, `*.key`, `*.crt`, `*.jks`, `*.keystore`, `*.apk`, `*.aab` tracked |
| `firmware`: host C unit tests (`cmake` + `ctest`, MSVC 14.44 `/W4 /WX`) | **PASS** | `1/1 Test #1: test_nmea_parser ... Passed 0.05 sec` (`100% tests passed`) |
| `firmware/test_apps/gnss_unit_test`: `idf.py set-target esp32c6 && idf.py build` | **PASS** | Built cleanly with ESP-IDF `v5.5.7` (`C:\esp\esp-idf`), `gnss_unit_test.bin` (`197,232` bytes) |
| `firmware`: `idf.py set-target esp32c6 && idf.py build` | **PASS** | Built cleanly with ESP-IDF `v5.5.7`, `motionnode_firmware.bin` (`195,856` bytes, 81% free) |
| `tools/gnss-ref-logger`: `.\gradlew.bat testDebugUnitTest assembleDebug` | **BLOCKED (network)** | `platforms/android-37.0` (`2.0.0`) is installed, but `dl.google.com` and `services.gradle.org` timed out / reset connections (`curl` exit 28/35, 0 bytes), blocking `build-tools/37.0.0`, `platform-tools` (`adb`), and local `gradle-9.1.0`. Wired into CI job `android-logger-checks` (builds & uploads `motionnode-gnss-logger-debug-apk` artifact on PR). |

## Follow-Ups / Next Steps
1. Push `feature/gnss-service-and-unit-tests`, open PR -> `dev`, and verify all 5 GitHub Actions CI jobs pass (`workspace-checks`, `simulator-checks`, `hardware-tests-checks`, `firmware-host-tests`, `android-logger-checks`).
2. Download `motionnode-gnss-logger-debug-apk` from the CI run artifact (or finish installing `build-tools/37.0.0` / open `tools/gnss-ref-logger/` in Android Studio) and install on an Android 10+ phone.
3. Install ESP-IDF v5.x locally, verify NEO-6M breakout LDO per `hardware-tests/unit/gnss/test-plan.md`, flash `firmware/test_apps/gnss_unit_test/` onto the ESP32-C6 SuperMini, and execute Phase A (voltage sweep) and Phase B (Location × Cover matrix).
