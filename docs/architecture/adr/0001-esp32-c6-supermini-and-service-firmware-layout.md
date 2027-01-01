# ADR-0001: ESP32-C6 SuperMini Target and Service-Oriented Firmware Layout

- **Status:** Accepted
- **Date:** 2027-01-01
- **Context:** MotionNode physical hardware bring-up (Issue `12.`, Plan `007`)

## Context

Earlier planning drafts provisionally targeted an ESP32-C3 SuperMini development board with sensor breakout models marked TBD. Physical hardware bring-up has now started with:

- **MCU board:** **ESP32-C6 SuperMini** (RISC-V SoC with native USB-C Serial/JTAG, Wi-Fi 6, BLE 5.3, Zigbee/Thread)
- **GNSS module:** **u-blox NEO-6M** breakout (9600 bps UART NMEA default)

During hardware characterization, we want unit tests on the physical node to exercise the **exact same production hardware service modules** (e.g., `gnss`, and later `sd`, `imu`, `environment`, `power`) rather than throwaway test sketches that would later be rewritten for production firmware. We also need a clean separation between hardware drivers (`services/`), network/API/session orchestration (`controllers/`), pure parsing logic (testable in host CI without hardware), physical test records (`hardware-tests/`), and standalone companion utilities (`tools/`).

## Decision

1. **Target ESP32-C6 SuperMini using ESP-IDF v5.x.**
   - Default target configuration: `CONFIG_IDF_TARGET="esp32c6"`.
   - Use **native USB-C Serial/JTAG** (`GPIO12`/`GPIO13`, `CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG=y`) for laptop debug logs, flashing console, and direct batch capture during bench/field tests.
   - Assign **UART1** to non-strapping header pins **GPIO16 (`TX`) / GPIO17 (`RX`)** for the NEO-6M module (matching the board's `TX`/`RX` labels), keeping strapping pins (`GPIO4`, `GPIO5`, `GPIO8`, `GPIO9`, `GPIO15`) clear for safe boot and flashing.
   - Pin assignments remain centralized in `firmware/src/config/board_pins.h` with zero credentials or secrets.

2. **Organize reusable production code under `firmware/src/` as an ESP-IDF component.**
   ```text
   firmware/
   ├── CMakeLists.txt
   ├── sdkconfig.defaults
   ├── main/                 # Thin ESP-IDF entry shim calling motionnode_app_main()
   ├── src/                  # Shared ESP-IDF component (used by app AND test_apps)
   │   ├── CMakeLists.txt
   │   ├── main.c            # Production entry point wiring services + controllers
   │   ├── config/           # Pin maps and non-secret hardware constants
   │   ├── models/           # Typed telemetry structs matching telemetry-contract.md
   │   ├── services/         # One module per hardware peripheral (gnss/, sd/, imu/, ...)
   │   └── controllers/      # SoftAP provisioning, session state machine, HTTPS telemetry sync
   ├── test_apps/            # Thin on-device hardware unit-test runners importing ../../src
   └── tests/host/           # Pure-C host unit tests built with CMake + CTest (CI)
   ```

3. **Separate pure protocol parsers from ESP-IDF peripheral drivers.**
   - Pure parsing/math logic (starting with `firmware/src/services/gnss/nmea_parser.{h,c}`) uses **ISO C11 only** with zero ESP-IDF headers and no dynamic heap allocation (`malloc`). This enables deterministic host unit tests in GitHub Actions CI (`gcc` + `cmake` + `ctest`).
   - Hardware I/O modules (starting with `gnss_service.{h,c}`) wrap ESP-IDF drivers (`driver/uart.h`, `esp_timer.h`), produce contract-aligned structs (`mn_gnss_sample_t`), and track diagnostics (`ttff_ms`, `checksum_errors`, `uart_rx_bytes`, `C/N0` summary).

4. **Place physical verification artifacts and companion tools outside `firmware/`.**
   - `hardware-tests/unit/<subsystem>/` and `hardware-tests/system/` hold test plans, Python capture/analysis scripts, sanitized/private datasets, and SRS §8.3 test records.
   - `tools/` holds standalone companion utilities, starting with `tools/gnss-ref-logger/` (Kotlin Android 10+ pure-GNSS reference batch logger app).

## Consequences

- **Positive:**
  - Zero duplicated driver code between unit tests and production firmware.
  - Pure C parsers run in fast host CI without requiring ESP32 hardware or QEMU.
  - `services/` vs. `controllers/` keeps sampling decoupled from Wi-Fi/HTTPS networking (aligned with `NFR-07`).
  - Future modules (`sd`, `imu`, `environment`, `power`) follow the exact same pattern.
  - If a different build wrapper (e.g., PlatformIO with `framework = espidf`) is ever adopted later, `src/` and its pure-C parsers move without redesigning module boundaries.
- **Trade-offs / Risks:**
  - ESP-IDF v5.x must be installed locally (`idf.py`) to build and flash ESP32-C6 binaries; host C unit tests still run independently with `gcc` and `cmake`.
  - Exact NEO-6M breakout LDO presence and power/current characteristics remain provisional until verified on the bench (see `hardware-tests/unit/gnss/test-plan.md`).
