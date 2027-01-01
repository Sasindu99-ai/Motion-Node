# MotionNode Firmware (`ESP32-C6 SuperMini` — ESP-IDF v5.x)

Reusable service-oriented firmware baseline targeting **ESP32-C6 SuperMini** (`CONFIG_IDF_TARGET="esp32c6"`) with **ESP-IDF v5.x**. See [ADR-0001](../docs/architecture/adr/0001-esp32-c6-supermini-and-service-firmware-layout.md).

## Architecture Layout

```text
firmware/
├── CMakeLists.txt
├── sdkconfig.defaults
├── main/                           # Thin ESP-IDF entry shim -> motionnode_app_main()
├── src/                            # Shared ESP-IDF component (used by app AND test_apps)
│   ├── CMakeLists.txt
│   ├── main.c                      # Production entry point (wires services + controllers)
│   ├── config/board_pins.h         # ESP32-C6 SuperMini pin definitions (no secrets)
│   ├── models/telemetry_types.h    # Contract-aligned C structs (telemetry-contract.md v1)
│   ├── services/
│   │   └── gnss/
│   │       ├── nmea_parser.{h,c}   # Pure ISO C11 NMEA parser (zero ESP-IDF deps, host-tested)
│   │       └── gnss_service.{h,c}  # ESP-IDF UART1 driver, monotonic timestamps, diagnostics
│   └── controllers/                # Stubs for provisioning, session & HTTPS telemetry upload
├── test_apps/
│   └── gnss_unit_test/             # On-device GNSS test runner (streams NDJSON over USB-C)
└── tests/
    └── host/                       # Pure-C host unit tests (CMake + CTest in CI)
```

## Wiring: `ESP32-C6 SuperMini` ↔ `u-blox NEO-6M`

| ESP32-C6 SuperMini | u-blox NEO-6M | Notes |
|---|---|---|
| `GPIO16` (`TX`, UART1) | `RX` | Non-strapping pin; `3.3 V` logic |
| `GPIO17` (`RX`, UART1) | `TX` | Non-strapping pin; confirm NEO-6M TX `<= 3.3 V` |
| `GND` | `GND` | Common ground with supply |
| External PSU / `3V3` / `5V` | `VCC` | **Check LDO first** — see `hardware-tests/unit/gnss/test-plan.md` |
| USB-C (`GPIO12`/`GPIO13`) | Laptop | Native USB Serial/JTAG console @ `115200 bps` |

Avoid connecting peripherals to ESP32-C6 strapping pins: `GPIO4`, `GPIO5`, `GPIO8`, `GPIO9` (BOOT button), and `GPIO15`.

## Build & Flash Commands (requires ESP-IDF v5.x)

### 1. GNSS Unit-Test Runner (`test_apps/gnss_unit_test`)

```powershell
cd firmware\test_apps\gnss_unit_test
idf.py set-target esp32c6
idf.py build
idf.py -p COM5 flash
```

Once flashed, do **not** keep `idf.py monitor` open while capturing — run the laptop capture script instead:

```powershell
cd ..\..\..\hardware-tests
uv run python unit/gnss/scripts/capture_gnss_batch.py --port COM5 --location outdoor_clear --cover open --voltage 3.7V --start-mode tracking --duration 120
```

### 2. Production Firmware Skeleton (`firmware/`)

```powershell
cd firmware
idf.py set-target esp32c6
idf.py build
idf.py -p COM5 flash monitor
```

### 3. Host Pure-C Unit Tests (no ESP32 hardware required)

```powershell
cmake -S firmware/tests/host -B build-host-tests -DCMAKE_BUILD_TYPE=Debug
cmake --build build-host-tests
ctest --test-dir build-host-tests --output-on-failure
```
