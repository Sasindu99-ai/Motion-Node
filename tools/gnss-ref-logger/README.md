# MotionNode GNSS Logger (Kotlin Android 10+)

Standalone companion Android app for controlled **pure-GNSS** reference batch logging during MotionNode hardware unit tests (`hardware-tests/unit/gnss/test-plan.md`).

## Key Guarantees
- **Pure GNSS only:** uses `LocationManager.GPS_PROVIDER` exclusively (never `FusedLocationProvider` / Wi-Fi / cell blending).
- **Signal attenuation metrics:** logs `GnssStatus` satellite counts (in-view / used) and **`C/N0` (`top4_mean_cn0_dbhz`, `mean_cn0_dbhz`, `max_cn0_dbhz`)**, plus optional raw NMEA (`*_nmea.txt`).
- **Crash-safe unified `.txt` batches (v1):** writes identical format to `hardware-tests/unit/gnss/scripts/capture_gnss_batch.py`, flushed line-by-line, including `has_fix=0` rows for exact TTFF and fix-rate math.
- **Screen-off safe:** runs inside a location Foreground Service with a partial wake lock.
- **Mobile storage export:** one-tap export (single batch or **Export All**) to **`Downloads/MotionNode-GNSS-Tests/`** via `MediaStore` (Android 10+, no legacy storage permissions), plus **Save As (SAF)** and **Share**.

## Build Debug APK & Run Unit Tests

```powershell
cd tools\gnss-ref-logger
.\gradlew.bat testDebugUnitTest assembleDebug
```

Output APK (gitignored — do not commit):
`tools\gnss-ref-logger\app\build\outputs\apk\debug\app-debug.apk`

## Install on Android 10+ Phone

```powershell
adb install -r app\build\outputs\apk\debug\app-debug.apk
```

Or copy `app-debug.apk` over USB and sideload on the phone.

## Field-Test Checklist (Every Run)

1. Turn **Airplane Mode ON** (disables Wi-Fi & cellular assistance).
2. Turn **Location / GPS ON** (confirm the app's status banner shows `Airplane: ON`, `GPS: ON`, `Perm: OK`).
3. Keep the phone **30–50 cm away** from the NEO-6M ceramic patch antenna.
4. Match the **Location**, **Cover**, **Supply Voltage**, **Start Mode**, and **Duration** tags with the laptop `capture_gnss_batch.py` run.
5. After testing, open the **Saved** tab -> tap **Export All to Downloads** (files appear in `Downloads/MotionNode-GNSS-Tests/`), copy them into `hardware-tests/unit/gnss/data/private/`, and run `compare_gnss_vs_phone.py`.
