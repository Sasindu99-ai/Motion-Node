"""Capture GNSS batch logs from ESP32-C6 SuperMini (USB-C) or direct USB-TTL NEO-6M.

Writes crash-safe, line-flushed unified v1 `.txt` batch files plus optional `*_nmea.txt`.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import serial
from serial.tools import list_ports

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from unit.gnss.scripts.batch_format import (
    BatchMetadata,
    DirectNmeaState,
    GnssSampleRow,
    build_batch_base_name,
    format_metadata_header,
    format_sample_row,
)


def _opt_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def _opt_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def _iso_to_unix_ms(utc_iso: str | None) -> int | None:
    if not utc_iso:
        return None
    try:
        dt = datetime.fromisoformat(utc_iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    return int(dt.timestamp() * 1000)


def decode_esp32_ndjson_line(line: str) -> tuple[str, GnssSampleRow | str] | None:
    """Decode one NDJSON line emitted by firmware/test_apps/gnss_unit_test.

    Returns:
        ("nmea", sentence) for raw NMEA records,
        ("sample", GnssSampleRow) for 1 Hz gnss_sample records,
        or None for non-JSON / log lines.
    """
    text = line.strip()
    if not text.startswith("{"):
        return None
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None

    msg_type = payload.get("type")
    if msg_type == "nmea":
        sentence = payload.get("sentence")
        if isinstance(sentence, str):
            return ("nmea", sentence)
        return None

    if msg_type == "gnss_sample":
        utc_raw = payload.get("utc_iso")
        utc_iso = utc_raw if isinstance(utc_raw, str) and utc_raw else None
        unix_ms = _opt_int(payload.get("unix_ms"))
        if unix_ms is None:
            unix_ms = _iso_to_unix_ms(utc_iso)
        row = GnssSampleRow(
            sample_seq=int(payload.get("seq", 0)),
            utc_iso=utc_iso,
            unix_ms=unix_ms,
            elapsed_ms=int(payload.get("elapsed_ms", 0)),
            has_fix=bool(payload.get("has_fix", False)),
            fix_quality=int(payload.get("fix_quality", 0)),
            lat_deg=_opt_float(payload.get("lat_deg")),
            lon_deg=_opt_float(payload.get("lon_deg")),
            alt_m=_opt_float(payload.get("alt_m")),
            accuracy_m=_opt_float(payload.get("accuracy_m")),
            hdop=_opt_float(payload.get("hdop")),
            speed_m_s=_opt_float(payload.get("speed_m_s")),
            sats_in_view=_opt_int(payload.get("sats_in_view")),
            sats_used=_opt_int(payload.get("sats_used")),
            top4_mean_cn0_dbhz=_opt_float(payload.get("top4_mean_cn0_dbhz")),
            mean_cn0_dbhz=_opt_float(payload.get("mean_cn0_dbhz")),
            max_cn0_dbhz=_opt_float(payload.get("max_cn0_dbhz")),
        )
        return ("sample", row)

    return None


def _print_status(row: GnssSampleRow, ttff_s: float | None) -> None:
    fix_str = f"FIX({row.fix_quality})" if row.has_fix else "NO_FIX"
    used_str = "-" if row.sats_used is None else str(row.sats_used)
    view_str = "-" if row.sats_in_view is None else str(row.sats_in_view)
    sats = f"{used_str}/{view_str}"
    cn0 = "-" if row.top4_mean_cn0_dbhz is None else f"{row.top4_mean_cn0_dbhz:.1f}"
    hdop = "-" if row.hdop is None else f"{row.hdop:.2f}"
    ttff = "-" if ttff_s is None else f"{ttff_s:.1f}s"
    lat_lon = (
        f"{row.lat_deg:.6f},{row.lon_deg:.6f}"
        if row.lat_deg is not None and row.lon_deg is not None
        else "-,-"
    )
    print(
        f"[{row.elapsed_ms / 1000.0:6.1f}s] seq={row.sample_seq:<4d} {fix_str:<6s} "
        f"sats={sats:<5s} top4_cn0={cn0:<5s} hdop={hdop:<5s} ttff={ttff:<6s} {lat_lon}",
        flush=True,
    )


def _list_serial_ports() -> int:
    ports = list(list_ports.comports())
    if not ports:
        print("No serial ports found.")
        return 0
    for port in ports:
        print(f"{port.device}: {port.description} [{port.hwid}]")
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Capture GNSS batch logs from ESP32-C6 SuperMini or direct USB-TTL NEO-6M."
    )
    parser.add_argument("--list-ports", action="store_true", help="List available serial ports and exit.")
    parser.add_argument("--port", help="Serial port (e.g. COM5 or /dev/ttyACM0).")
    parser.add_argument(
        "--baud",
        type=int,
        default=None,
        help="Serial baud rate (defaults: 115200 for ESP32-C6, 9600 for --raw-nmea-direct).",
    )
    parser.add_argument(
        "--raw-nmea-direct",
        action="store_true",
        help="Read raw NMEA directly from a USB-TTL NEO-6M instead of ESP32-C6 NDJSON.",
    )
    parser.add_argument("--location", default="unknown", help="Location tag (e.g. outdoor_clear).")
    parser.add_argument("--cover", default="open", help="Cover tag (open, thick_plastic, thick_wood).")
    parser.add_argument("--voltage", default="3.3V", help="Supply voltage tag (e.g. 3.3V, 3.7V).")
    parser.add_argument(
        "--start-mode",
        default="tracking",
        choices=["cold_start", "warm_start", "hot_start", "tracking"],
        help="Acquisition start mode.",
    )
    parser.add_argument(
        "--duration",
        type=int,
        default=120,
        help="Target batch duration in seconds (0 = manual Ctrl+C stop).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("unit/gnss/data/private"),
        help="Output directory for batch .txt files.",
    )
    parser.add_argument(
        "--device-model",
        default=None,
        help="Device model string for metadata header.",
    )
    parser.add_argument("--notes", default="", help="Optional free-form notes (cover mm, I_mA, etc.).")
    parser.add_argument("--no-nmea", action="store_true", help="Do not write companion *_nmea.txt file.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.list_ports:
        return _list_serial_ports()
    if not args.port:
        print("ERROR: --port is required (use --list-ports to inspect available ports).", file=sys.stderr)
        return 2

    baud = args.baud if args.baud is not None else (9600 if args.raw_nmea_direct else 115200)
    source = "neo6m_direct" if args.raw_nmea_direct else "esp32c6_neo6m"
    device_model = args.device_model or (
        "u-blox NEO-6M (USB-TTL)" if args.raw_nmea_direct else "ESP32-C6 SuperMini + u-blox NEO-6M"
    )
    provider = "nmea_direct" if args.raw_nmea_direct else "uart1_nmea"

    started_dt = datetime.now(UTC)
    started_iso = started_dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    batch_id = str(uuid.uuid4())
    base_name = build_batch_base_name(
        started_utc=started_dt,
        source=source,
        location=args.location,
        cover=args.cover,
        supply_voltage_v=args.voltage,
        start_mode=args.start_mode,
        batch_id=batch_id,
    )

    args.out.mkdir(parents=True, exist_ok=True)
    batch_path = args.out / f"{base_name}.txt"
    nmea_path = args.out / f"{base_name}_nmea.txt"

    meta = BatchMetadata(
        batch_id=batch_id,
        source=source,
        device_model=device_model,
        location=args.location,
        cover=args.cover,
        supply_voltage_v=args.voltage,
        start_mode=args.start_mode,
        provider=provider,
        airplane_mode="n/a",
        started_utc=started_iso,
        target_duration_s=str(args.duration),
        notes=args.notes,
    )

    print(f"Opening {args.port} @ {baud} bps -> {batch_path}", flush=True)
    if not args.no_nmea:
        print(f"Raw NMEA companion file -> {nmea_path}", flush=True)

    direct_state = DirectNmeaState()
    start_mono = time.monotonic()
    next_emit_mono = start_mono + 1.0
    seq = 0
    ttff_s: float | None = None

    nmea_ctx: Any = nmea_path.open("w", encoding="utf-8", newline="\n") if not args.no_nmea else _NullWriter()
    with (
        batch_path.open("w", encoding="utf-8", newline="\n") as batch_fh,
        nmea_ctx as nmea_fh,
        serial.Serial(args.port, baudrate=baud, timeout=0.25) as ser,
    ):
        batch_fh.write(format_metadata_header(meta))
        batch_fh.flush()
        try:
            while True:
                now = time.monotonic()
                elapsed_s = now - start_mono
                if args.duration > 0 and elapsed_s >= args.duration:
                    break

                raw_bytes = ser.readline()
                if raw_bytes:
                    line = raw_bytes.decode("ascii", errors="replace").strip()
                    if args.raw_nmea_direct:
                        if line.startswith("$"):
                            nmea_fh.write(line + "\n")
                            nmea_fh.flush()
                            direct_state.feed(line)
                    else:
                        decoded = decode_esp32_ndjson_line(line)
                        if decoded is not None:
                            kind, value = decoded
                            if kind == "nmea" and isinstance(value, str):
                                nmea_fh.write(value + "\n")
                                nmea_fh.flush()
                            elif kind == "sample" and isinstance(value, GnssSampleRow):
                                if ttff_s is None and value.has_fix:
                                    ttff_s = value.elapsed_ms / 1000.0
                                batch_fh.write(format_sample_row(value))
                                batch_fh.flush()
                                seq += 1
                                _print_status(value, ttff_s)

                if args.raw_nmea_direct and now >= next_emit_mono:
                    elapsed_ms = int((now - start_mono) * 1000)
                    row = direct_state.to_sample_row(sample_seq=seq, elapsed_ms=elapsed_ms)
                    if ttff_s is None and row.has_fix:
                        ttff_s = elapsed_ms / 1000.0
                    batch_fh.write(format_sample_row(row))
                    batch_fh.flush()
                    _print_status(row, ttff_s)
                    seq += 1
                    next_emit_mono += 1.0
        except KeyboardInterrupt:
            print("\nCapture stopped by user.", flush=True)

    print(f"Saved {seq} samples to {batch_path}", flush=True)
    return 0


class _NullWriter:
    def __enter__(self) -> _NullWriter:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def write(self, _data: str) -> int:
        return 0

    def flush(self) -> None:
        return None


if __name__ == "__main__":
    raise SystemExit(main())
