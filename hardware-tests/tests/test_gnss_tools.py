"""Unit tests for GNSS capture, unified batch formatting, and comparison scripts."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from unit.gnss.scripts.batch_format import (
    BatchMetadata,
    DirectNmeaState,
    GnssSampleRow,
    build_batch_base_name,
    compute_cn0_stats,
    format_metadata_header,
    format_sample_row,
    parse_batch_file,
    verify_nmea_checksum,
)
from unit.gnss.scripts.capture_gnss_batch import decode_esp32_ndjson_line
from unit.gnss.scripts.compare_gnss_vs_phone import (
    compare_batches,
    haversine_m,
    render_markdown_report,
)


def _with_checksum(body: str) -> str:
    chk = 0
    for ch in body:
        chk ^= ord(ch)
    return f"${body}*{chk:02X}"


def test_build_batch_base_name_sanitizes_tokens() -> None:
    name = build_batch_base_name(
        started_utc=datetime(2027, 1, 1, 14, 30, 12, tzinfo=UTC),
        source="esp32c6 neo6m",
        location="building f3!",
        cover="thick plastic",
        supply_voltage_v="3.7V",
        start_mode="cold_start",
        batch_id="12345678-abcd-ef01-2345-67890abcdef0",
    )
    assert name == "20270101_143012Z__esp32c6_neo6m__building_f3__thick_plastic__3.7V__cold_start__12345678"


def test_batch_file_roundtrip_with_fix_and_nofix_rows(tmp_path: Path) -> None:
    meta = BatchMetadata(
        batch_id="b1",
        source="esp32c6_neo6m",
        device_model="ESP32-C6 SuperMini + u-blox NEO-6M",
        location="outdoor_clear",
        cover="open",
        supply_voltage_v="3.7V",
        start_mode="cold_start",
        provider="uart1_nmea",
        airplane_mode="n/a",
        started_utc="2027-01-01T10:00:00.000Z",
        target_duration_s="60",
        notes="test note",
    )
    rows = [
        GnssSampleRow(
            sample_seq=0,
            elapsed_ms=1000,
            has_fix=False,
            fix_quality=0,
            sats_in_view=5,
            sats_used=0,
            top4_mean_cn0_dbhz=22.5,
            mean_cn0_dbhz=20.1,
            max_cn0_dbhz=26.0,
        ),
        GnssSampleRow(
            sample_seq=1,
            utc_iso="2027-01-01T10:00:02.000Z",
            unix_ms=1798797602000,
            elapsed_ms=2000,
            has_fix=True,
            fix_quality=1,
            lat_deg=7.254321,
            lon_deg=80.5912345,
            alt_m=501.25,
            accuracy_m=3.4,
            hdop=1.15,
            speed_m_s=0.123,
            sats_in_view=9,
            sats_used=7,
            top4_mean_cn0_dbhz=37.25,
            mean_cn0_dbhz=32.5,
            max_cn0_dbhz=40.0,
        ),
    ]
    out_file = tmp_path / "batch.txt"
    out_file.write_text(
        format_metadata_header(meta) + "".join(format_sample_row(r) for r in rows),
        encoding="utf-8",
    )
    parsed_meta, parsed_rows = parse_batch_file(out_file)
    assert parsed_meta == meta
    assert len(parsed_rows) == 2
    assert parsed_rows[0].has_fix is False
    assert parsed_rows[0].lat_deg is None
    assert parsed_rows[0].top4_mean_cn0_dbhz == 22.5
    assert parsed_rows[1].has_fix is True
    assert parsed_rows[1].lat_deg == 7.254321
    assert parsed_rows[1].lon_deg == 80.5912345
    assert parsed_rows[1].hdop == 1.15


def test_compute_cn0_stats_selects_top4() -> None:
    stats = compute_cn0_stats([0.0, 20.0, 40.0, 35.0, 38.0, 30.0, 37.0])
    assert stats.top4_mean_dbhz == (40.0 + 38.0 + 37.0 + 35.0) / 4.0
    assert stats.max_dbhz == 40.0
    assert stats.mean_dbhz is not None
    assert abs(stats.mean_dbhz - (20 + 40 + 35 + 38 + 30 + 37) / 6.0) < 1e-9

    empty = compute_cn0_stats([])
    assert empty.top4_mean_dbhz is None


def test_direct_nmea_parser_and_checksum() -> None:
    state = DirectNmeaState()
    gga = _with_checksum("GPGGA,100002.00,0715.2592,N,08035.4741,E,1,07,1.15,501.2,M,-94.0,M,,")
    gsa = _with_checksum("GPGSA,A,3,01,03,06,11,14,17,22,,,,,,2.10,1.15,1.76")
    gsv1 = _with_checksum("GPGSV,2,1,05,01,60,040,42,03,45,120,38,06,30,210,36,11,25,300,34")
    gsv2 = _with_checksum("GPGSV,2,2,05,14,15,080,20")
    rmc = _with_checksum("GPRMC,100002.00,A,0715.2592,N,08035.4741,E,1.944,0.0,010127,,,A")

    assert verify_nmea_checksum(gga) is True
    assert verify_nmea_checksum(gga[:-1] + "0") is False
    assert state.feed(gga[:-1] + "0") is False
    assert state.checksum_errors == 1

    assert state.feed(gga) is True
    assert state.feed(gsa) is True
    assert state.feed(gsv1) is True
    assert state.feed(gsv2) is True
    assert state.feed(rmc) is True

    row = state.to_sample_row(sample_seq=3, elapsed_ms=3000)
    assert row.has_fix is True
    assert row.sats_used == 7
    assert row.sats_in_view == 5
    assert row.top4_mean_cn0_dbhz == (42.0 + 38.0 + 36.0 + 34.0) / 4.0
    assert row.utc_iso == "2027-01-01T10:00:02.000Z"
    assert row.lat_deg is not None and abs(row.lat_deg - 7.25432) < 1e-4
    assert row.lon_deg is not None and abs(row.lon_deg - 80.591235) < 1e-4
    assert row.speed_m_s is not None and abs(row.speed_m_s - 1.0) < 0.01


def test_decode_esp32_ndjson_line() -> None:
    nmea_line = json.dumps({"type": "nmea", "sentence": "$GPGGA,..."})
    sample_line = json.dumps(
        {
            "type": "gnss_sample",
            "seq": 5,
            "elapsed_ms": 5000,
            "utc_iso": "2027-01-01T10:00:05.000Z",
            "has_fix": True,
            "fix_quality": 1,
            "lat_deg": 7.25,
            "lon_deg": 80.59,
            "alt_m": 500.0,
            "hdop": 1.2,
            "sats_in_view": 8,
            "sats_used": 6,
            "top4_mean_cn0_dbhz": 36.5,
        }
    )
    decoded_nmea = decode_esp32_ndjson_line(nmea_line)
    assert decoded_nmea == ("nmea", "$GPGGA,...")

    decoded_sample = decode_esp32_ndjson_line(sample_line)
    assert decoded_sample is not None
    kind, row = decoded_sample
    assert kind == "sample"
    assert isinstance(row, GnssSampleRow)
    assert row.sample_seq == 5
    assert row.has_fix is True
    assert row.unix_ms is not None
    assert decode_esp32_ndjson_line("I (1234) gnss: starting uart") is None


def test_haversine_and_compare_batches_and_report() -> None:
    # ~111.19 m per 0.001 deg latitude
    dist = haversine_m(7.250000, 80.590000, 7.251000, 80.590000)
    assert 110.5 < dist < 112.0

    gnss_meta = BatchMetadata(
        source="esp32c6_neo6m",
        device_model="NEO-6M",
        location="outdoor_clear",
        cover="open",
        supply_voltage_v="3.7V",
        start_mode="tracking",
    )
    phone_meta = BatchMetadata(
        source="phone_gps", device_model="Android Phone", provider="gps", airplane_mode="true"
    )
    gnss_rows = [
        GnssSampleRow(sample_seq=0, elapsed_ms=1000, has_fix=False, top4_mean_cn0_dbhz=25.0),
        GnssSampleRow(
            sample_seq=1,
            utc_iso="2027-01-01T10:00:02.000Z",
            unix_ms=1_798_797_602_000,
            elapsed_ms=2000,
            has_fix=True,
            fix_quality=1,
            lat_deg=7.25005,
            lon_deg=80.59000,
            alt_m=503.0,
            hdop=1.2,
            sats_in_view=8,
            sats_used=6,
            top4_mean_cn0_dbhz=35.0,
        ),
        GnssSampleRow(
            sample_seq=2,
            utc_iso="2027-01-01T10:00:03.000Z",
            unix_ms=1_798_797_603_000,
            elapsed_ms=3000,
            has_fix=True,
            fix_quality=1,
            lat_deg=7.25000,
            lon_deg=80.59000,
            alt_m=502.0,
            hdop=1.1,
            sats_in_view=9,
            sats_used=7,
            top4_mean_cn0_dbhz=37.0,
        ),
    ]
    phone_rows = [
        GnssSampleRow(
            sample_seq=0,
            utc_iso="2027-01-01T10:00:02.100Z",
            unix_ms=1_798_797_602_100,
            elapsed_ms=1000,
            has_fix=True,
            fix_quality=1,
            lat_deg=7.25000,
            lon_deg=80.59000,
            alt_m=500.0,
            sats_in_view=12,
            sats_used=10,
            top4_mean_cn0_dbhz=40.0,
        ),
        GnssSampleRow(
            sample_seq=1,
            utc_iso="2027-01-01T10:00:03.100Z",
            unix_ms=1_798_797_603_100,
            elapsed_ms=2000,
            has_fix=True,
            fix_quality=1,
            lat_deg=7.25000,
            lon_deg=80.59000,
            alt_m=500.0,
            sats_in_view=12,
            sats_used=10,
            top4_mean_cn0_dbhz=40.0,
        ),
    ]

    summary = compare_batches(
        gnss_meta,
        gnss_rows,
        phone_meta,
        phone_rows,
        benchmark_lat=7.25000,
        benchmark_lon=80.59000,
    )
    assert summary.aligned_pairs == 2
    assert summary.gnss_stats.ttff_s == 2.0
    assert abs(summary.gnss_stats.fix_rate_pct - (2 / 3) * 100.0) < 0.01
    assert summary.alt_diff_mean_m == 2.5
    assert summary.top4_cn0_delta_dbhz is not None
    assert summary.gnss_benchmark_cep50_m is not None

    md = render_markdown_report(
        summary, test_id="MN-HT-GNSS-010", gnss_file="dut.txt", phone_file="phone.txt"
    )
    assert "# MN-HT-GNSS-010: GNSS vs. Phone Reference Comparison" in md
    assert "Aligned UTC pairs:** 2" in md
