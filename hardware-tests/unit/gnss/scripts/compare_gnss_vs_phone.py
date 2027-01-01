"""Compare a NEO-6M batch .txt log against an Android pure-GNSS reference batch .txt log."""

from __future__ import annotations

import argparse
import math
import statistics
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from unit.gnss.scripts.batch_format import BatchMetadata, GnssSampleRow, parse_batch_file

_EARTH_RADIUS_M = 6_371_000.0


@dataclass(frozen=True)
class ReceiverStats:
    total_rows: int
    fix_rows: int
    fix_rate_pct: float
    ttff_s: float | None
    mean_top4_cn0_dbhz: float | None
    mean_hdop: float | None
    mean_sats_used: float | None
    mean_sats_in_view: float | None
    scatter_cep50_m: float | None
    scatter_cep95_m: float | None


@dataclass(frozen=True)
class ComparisonSummary:
    gnss_meta: BatchMetadata
    phone_meta: BatchMetadata
    gnss_stats: ReceiverStats
    phone_stats: ReceiverStats
    aligned_pairs: int
    horiz_cep50_m: float | None
    horiz_cep95_m: float | None
    horiz_rms_m: float | None
    horiz_max_m: float | None
    alt_diff_mean_m: float | None
    alt_diff_median_m: float | None
    alt_diff_std_m: float | None
    top4_cn0_delta_dbhz: float | None
    gnss_benchmark_cep50_m: float | None
    phone_benchmark_cep50_m: float | None


def haversine_m(lat1_deg: float, lon1_deg: float, lat2_deg: float, lon2_deg: float) -> float:
    """Great-circle distance in meters between two WGS84 lat/lon points."""
    phi1 = math.radians(lat1_deg)
    phi2 = math.radians(lat2_deg)
    dphi = math.radians(lat2_deg - lat1_deg)
    dlambda = math.radians(lon2_deg - lon1_deg)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return _EARTH_RADIUS_M * c


def percentile(values: list[float], pct: float) -> float | None:
    """Linear-interpolated percentile over a non-empty list."""
    if not values:
        return None
    sorted_vals = sorted(values)
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    rank = (pct / 100.0) * (len(sorted_vals) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    frac = rank - lo
    return sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])


def _mean_opt(values: list[float]) -> float | None:
    return None if not values else sum(values) / len(values)


def compute_receiver_stats(rows: list[GnssSampleRow]) -> ReceiverStats:
    """Compute per-receiver TTFF, fix rate, C/N0, HDOP, and static horizontal scatter."""
    total = len(rows)
    fix_rows = [r for r in rows if r.has_fix and r.lat_deg is not None and r.lon_deg is not None]
    fix_rate_pct = 0.0 if total == 0 else (len(fix_rows) / total) * 100.0
    ttff_s = min((r.elapsed_ms / 1000.0 for r in fix_rows), default=None)

    cn0_vals = [r.top4_mean_cn0_dbhz for r in rows if r.top4_mean_cn0_dbhz is not None]
    hdop_vals = [r.hdop for r in fix_rows if r.hdop is not None]
    sats_used = [float(r.sats_used) for r in rows if r.sats_used is not None]
    sats_view = [float(r.sats_in_view) for r in rows if r.sats_in_view is not None]

    scatter_cep50: float | None = None
    scatter_cep95: float | None = None
    if fix_rows:
        med_lat = statistics.median(r.lat_deg for r in fix_rows if r.lat_deg is not None)
        med_lon = statistics.median(r.lon_deg for r in fix_rows if r.lon_deg is not None)
        dists = [
            haversine_m(r.lat_deg, r.lon_deg, med_lat, med_lon)
            for r in fix_rows
            if r.lat_deg is not None and r.lon_deg is not None
        ]
        scatter_cep50 = percentile(dists, 50.0)
        scatter_cep95 = percentile(dists, 95.0)

    return ReceiverStats(
        total_rows=total,
        fix_rows=len(fix_rows),
        fix_rate_pct=fix_rate_pct,
        ttff_s=ttff_s,
        mean_top4_cn0_dbhz=_mean_opt(cn0_vals),
        mean_hdop=_mean_opt(hdop_vals),
        mean_sats_used=_mean_opt(sats_used),
        mean_sats_in_view=_mean_opt(sats_view),
        scatter_cep50_m=scatter_cep50,
        scatter_cep95_m=scatter_cep95,
    )


def align_rows_by_utc(
    gnss_rows: list[GnssSampleRow],
    phone_rows: list[GnssSampleRow],
    *,
    max_delta_ms: int = 1500,
) -> list[tuple[GnssSampleRow, GnssSampleRow]]:
    """Pair valid-fix rows by nearest UTC unix_ms within max_delta_ms."""
    phone_timed = sorted(
        (
            r
            for r in phone_rows
            if r.has_fix and r.unix_ms is not None and r.lat_deg is not None and r.lon_deg is not None
        ),
        key=lambda r: r.unix_ms or 0,
    )
    pairs: list[tuple[GnssSampleRow, GnssSampleRow]] = []
    for g in gnss_rows:
        if not (g.has_fix and g.unix_ms is not None and g.lat_deg is not None and g.lon_deg is not None):
            continue
        best: GnssSampleRow | None = None
        best_delta = max_delta_ms + 1
        for p in phone_timed:
            assert p.unix_ms is not None
            delta = abs(g.unix_ms - p.unix_ms)
            if delta < best_delta:
                best_delta = delta
                best = p
        if best is not None and best_delta <= max_delta_ms:
            pairs.append((g, best))
    return pairs


def compare_batches(
    gnss_meta: BatchMetadata,
    gnss_rows: list[GnssSampleRow],
    phone_meta: BatchMetadata,
    phone_rows: list[GnssSampleRow],
    *,
    max_delta_ms: int = 1500,
    benchmark_lat: float | None = None,
    benchmark_lon: float | None = None,
) -> ComparisonSummary:
    """Compute receiver stats and paired GNSS-vs-phone error summary."""
    gnss_stats = compute_receiver_stats(gnss_rows)
    phone_stats = compute_receiver_stats(phone_rows)
    pairs = align_rows_by_utc(gnss_rows, phone_rows, max_delta_ms=max_delta_ms)

    horiz_errors = [
        haversine_m(g.lat_deg, g.lon_deg, p.lat_deg, p.lon_deg)
        for g, p in pairs
        if g.lat_deg is not None and g.lon_deg is not None and p.lat_deg is not None and p.lon_deg is not None
    ]
    alt_diffs = [g.alt_m - p.alt_m for g, p in pairs if g.alt_m is not None and p.alt_m is not None]

    rms_m = math.sqrt(sum(e * e for e in horiz_errors) / len(horiz_errors)) if horiz_errors else None
    cn0_delta = (
        gnss_stats.mean_top4_cn0_dbhz - phone_stats.mean_top4_cn0_dbhz
        if gnss_stats.mean_top4_cn0_dbhz is not None and phone_stats.mean_top4_cn0_dbhz is not None
        else None
    )

    gnss_bm_cep50: float | None = None
    phone_bm_cep50: float | None = None
    if benchmark_lat is not None and benchmark_lon is not None:
        g_bm = [
            haversine_m(r.lat_deg, r.lon_deg, benchmark_lat, benchmark_lon)
            for r in gnss_rows
            if r.has_fix and r.lat_deg is not None and r.lon_deg is not None
        ]
        p_bm = [
            haversine_m(r.lat_deg, r.lon_deg, benchmark_lat, benchmark_lon)
            for r in phone_rows
            if r.has_fix and r.lat_deg is not None and r.lon_deg is not None
        ]
        gnss_bm_cep50 = percentile(g_bm, 50.0)
        phone_bm_cep50 = percentile(p_bm, 50.0)

    return ComparisonSummary(
        gnss_meta=gnss_meta,
        phone_meta=phone_meta,
        gnss_stats=gnss_stats,
        phone_stats=phone_stats,
        aligned_pairs=len(pairs),
        horiz_cep50_m=percentile(horiz_errors, 50.0),
        horiz_cep95_m=percentile(horiz_errors, 95.0),
        horiz_rms_m=rms_m,
        horiz_max_m=max(horiz_errors) if horiz_errors else None,
        alt_diff_mean_m=_mean_opt(alt_diffs),
        alt_diff_median_m=statistics.median(alt_diffs) if alt_diffs else None,
        alt_diff_std_m=statistics.stdev(alt_diffs) if len(alt_diffs) >= 2 else None,
        top4_cn0_delta_dbhz=cn0_delta,
        gnss_benchmark_cep50_m=gnss_bm_cep50,
        phone_benchmark_cep50_m=phone_bm_cep50,
    )


def _fmt(val: float | None, unit: str = "", decimals: int = 2) -> str:
    if val is None:
        return "n/a"
    return f"{val:.{decimals}f}{unit}"


def render_markdown_report(
    summary: ComparisonSummary,
    *,
    test_id: str,
    gnss_file: str,
    phone_file: str,
) -> str:
    """Render an SRS §8.3-compatible Markdown comparison report."""
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    gm = summary.gnss_meta
    pm = summary.phone_meta
    gs = summary.gnss_stats
    ps = summary.phone_stats
    lines = [
        f"# {test_id}: GNSS vs. Phone Reference Comparison",
        "",
        f"- **Date (UTC):** {today}",
        f"- **DUT Setup:** {gm.device_model} | Location: `{gm.location}` | Cover: `{gm.cover}` | "
        f"Supply: `{gm.supply_voltage_v}` | Start mode: `{gm.start_mode}`",
        f"- **Reference Instrument:** {pm.device_model} | Provider: `{pm.provider}` | "
        f"Airplane Mode: `{pm.airplane_mode}`",
        f"- **Evidence Files:** `{gnss_file}` (DUT), `{phone_file}` (Phone)",
        "- **Procedure:** See `hardware-tests/unit/gnss/test-plan.md`",
        "",
        "## Per-Receiver Summary",
        "",
        "| Metric | NEO-6M (DUT) | Phone Reference |",
        "|---|---:|---:|",
        f"| Total / Fix samples | {gs.total_rows} / {gs.fix_rows} | {ps.total_rows} / {ps.fix_rows} |",
        f"| Fix rate | {_fmt(gs.fix_rate_pct, '%', 1)} | {_fmt(ps.fix_rate_pct, '%', 1)} |",
        f"| TTFF | {_fmt(gs.ttff_s, ' s', 1)} | {_fmt(ps.ttff_s, ' s', 1)} |",
        f"| Mean top-4 C/N0 | {_fmt(gs.mean_top4_cn0_dbhz, ' dB-Hz', 2)} | "
        f"{_fmt(ps.mean_top4_cn0_dbhz, ' dB-Hz', 2)} |",
        f"| Mean HDOP | {_fmt(gs.mean_hdop, '', 2)} | {_fmt(ps.mean_hdop, '', 2)} |",
        f"| Mean sats (used / view) | {_fmt(gs.mean_sats_used, '', 1)} / "
        f"{_fmt(gs.mean_sats_in_view, '', 1)} | "
        f"{_fmt(ps.mean_sats_used, '', 1)} / {_fmt(ps.mean_sats_in_view, '', 1)} |",
        f"| Static scatter CEP50 / CEP95 | {_fmt(gs.scatter_cep50_m, ' m')} / "
        f"{_fmt(gs.scatter_cep95_m, ' m')} | "
        f"{_fmt(ps.scatter_cep50_m, ' m')} / {_fmt(ps.scatter_cep95_m, ' m')} |",
        "",
        "## Aligned Comparison (NEO-6M minus Phone)",
        "",
        f"- **Aligned UTC pairs:** {summary.aligned_pairs}",
        f"- **Horizontal CEP50 / CEP95:** {_fmt(summary.horiz_cep50_m, ' m')} / "
        f"{_fmt(summary.horiz_cep95_m, ' m')}",
        f"- **Horizontal RMS / Max:** {_fmt(summary.horiz_rms_m, ' m')} / {_fmt(summary.horiz_max_m, ' m')}",
        f"- **Altitude diff (mean / median / std):** {_fmt(summary.alt_diff_mean_m, ' m')} / "
        f"{_fmt(summary.alt_diff_median_m, ' m')} / {_fmt(summary.alt_diff_std_m, ' m')}",
        f"- **Top-4 C/N0 delta (DUT - Phone):** {_fmt(summary.top4_cn0_delta_dbhz, ' dB-Hz')}",
    ]
    if summary.gnss_benchmark_cep50_m is not None or summary.phone_benchmark_cep50_m is not None:
        lines.extend(
            [
                f"- **Benchmark CEP50 (DUT / Phone):** {_fmt(summary.gnss_benchmark_cep50_m, ' m')} / "
                f"{_fmt(summary.phone_benchmark_cep50_m, ' m')}",
            ]
        )
    lines.extend(
        [
            "",
            "- **Outcome:** _TBD (fill in after reviewing field conditions)_",
            f"- **DUT Notes:** {gm.notes or '—'}",
            f"- **Phone Notes:** {pm.notes or '—'}",
        ]
    )
    return "\n".join(lines) + "\n"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare NEO-6M vs Android pure-GNSS reference batch.")
    parser.add_argument("--gnss", type=Path, required=True, help="Path to NEO-6M batch .txt file.")
    parser.add_argument("--phone", type=Path, required=True, help="Path to Android phone batch .txt file.")
    parser.add_argument("--max-delta-ms", type=int, default=1500, help="Max UTC pairing tolerance in ms.")
    parser.add_argument("--benchmark-lat", type=float, default=None, help="Optional benchmark latitude deg.")
    parser.add_argument("--benchmark-lon", type=float, default=None, help="Optional benchmark longitude deg.")
    parser.add_argument("--test-id", default="MN-HT-GNSS-XXX", help="Test ID for Markdown report.")
    parser.add_argument("--report-out", type=Path, default=None, help="Optional Markdown report output path.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    gnss_meta, gnss_rows = parse_batch_file(args.gnss)
    phone_meta, phone_rows = parse_batch_file(args.phone)
    summary = compare_batches(
        gnss_meta,
        gnss_rows,
        phone_meta,
        phone_rows,
        max_delta_ms=args.max_delta_ms,
        benchmark_lat=args.benchmark_lat,
        benchmark_lon=args.benchmark_lon,
    )
    report = render_markdown_report(
        summary,
        test_id=args.test_id,
        gnss_file=args.gnss.name,
        phone_file=args.phone.name,
    )
    print(report)
    if args.report_out is not None:
        args.report_out.parent.mkdir(parents=True, exist_ok=True)
        args.report_out.write_text(report, encoding="utf-8")
        print(f"Wrote report to {args.report_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
