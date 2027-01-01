"""Unified v1 batch .txt format, C/N0 helpers, and minimal pure-Python NMEA parser.

Shared verbatim with tools/gnss-ref-logger (Kotlin Android app).
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

FORMAT_VERSION = "1"

CSV_COLUMNS: tuple[str, ...] = (
    "sample_seq",
    "utc_iso",
    "unix_ms",
    "elapsed_ms",
    "has_fix",
    "fix_quality",
    "lat_deg",
    "lon_deg",
    "alt_m",
    "accuracy_m",
    "hdop",
    "speed_m_s",
    "sats_in_view",
    "sats_used",
    "top4_mean_cn0_dbhz",
    "mean_cn0_dbhz",
    "max_cn0_dbhz",
)

HEADER_KEYS: tuple[str, ...] = (
    "format_version",
    "batch_id",
    "source",
    "device_model",
    "location",
    "cover",
    "supply_voltage_v",
    "start_mode",
    "provider",
    "airplane_mode",
    "started_utc",
    "target_duration_s",
    "notes",
)

_SAFE_TOKEN_RE = re.compile(r"[^A-Za-z0-9.\-]+")
_KNOTS_TO_MPS = 0.514444


@dataclass(frozen=True)
class BatchMetadata:
    """Header metadata stored as `# key: value` lines at the top of a batch file."""

    format_version: str = FORMAT_VERSION
    batch_id: str = ""
    source: str = ""
    device_model: str = ""
    location: str = ""
    cover: str = ""
    supply_voltage_v: str = ""
    start_mode: str = ""
    provider: str = ""
    airplane_mode: str = "n/a"
    started_utc: str = ""
    target_duration_s: str = "0"
    notes: str = ""

    def to_dict(self) -> dict[str, str]:
        return {k: str(getattr(self, k)) for k in HEADER_KEYS}

    @classmethod
    def from_dict(cls, raw: dict[str, str]) -> BatchMetadata:
        return cls(
            format_version=raw.get("format_version", FORMAT_VERSION),
            batch_id=raw.get("batch_id", ""),
            source=raw.get("source", ""),
            device_model=raw.get("device_model", ""),
            location=raw.get("location", ""),
            cover=raw.get("cover", ""),
            supply_voltage_v=raw.get("supply_voltage_v", ""),
            start_mode=raw.get("start_mode", ""),
            provider=raw.get("provider", ""),
            airplane_mode=raw.get("airplane_mode", "n/a"),
            started_utc=raw.get("started_utc", ""),
            target_duration_s=raw.get("target_duration_s", "0"),
            notes=raw.get("notes", ""),
        )


@dataclass(frozen=True)
class GnssSampleRow:
    """Single 1 Hz observation row matching CSV_COLUMNS."""

    sample_seq: int
    utc_iso: str | None = None
    unix_ms: int | None = None
    elapsed_ms: int = 0
    has_fix: bool = False
    fix_quality: int = 0
    lat_deg: float | None = None
    lon_deg: float | None = None
    alt_m: float | None = None
    accuracy_m: float | None = None
    hdop: float | None = None
    speed_m_s: float | None = None
    sats_in_view: int | None = None
    sats_used: int | None = None
    top4_mean_cn0_dbhz: float | None = None
    mean_cn0_dbhz: float | None = None
    max_cn0_dbhz: float | None = None


@dataclass(frozen=True)
class Cn0Stats:
    """Satellite carrier-to-noise density summary in dB-Hz."""

    top4_mean_dbhz: float | None
    mean_dbhz: float | None
    max_dbhz: float | None


def sanitize_filename_token(value: str, fallback: str = "na") -> str:
    """Convert an arbitrary tag into a safe filename token."""
    cleaned = _SAFE_TOKEN_RE.sub("_", value.strip()).strip("_.")
    return cleaned if cleaned else fallback


def build_batch_base_name(
    *,
    started_utc: datetime,
    source: str,
    location: str,
    cover: str,
    supply_voltage_v: str,
    start_mode: str,
    batch_id: str,
) -> str:
    """Build unified v1 batch base filename (without .txt or _nmea.txt extension)."""
    ts = started_utc.astimezone(UTC).strftime("%Y%m%d_%H%M%SZ")
    short_id = sanitize_filename_token(batch_id.replace("-", "")[:8], fallback="batch")
    voltage_tok = sanitize_filename_token(supply_voltage_v, fallback="na")
    return "__".join(
        [
            ts,
            sanitize_filename_token(source, "gnss"),
            sanitize_filename_token(location, "unknown"),
            sanitize_filename_token(cover, "open"),
            voltage_tok,
            sanitize_filename_token(start_mode, "unknown"),
            short_id,
        ]
    )


def format_metadata_header(meta: BatchMetadata) -> str:
    """Format `# key: value` metadata block plus trailing CSV header line."""
    lines = [
        f"# {key}: {val.replace(chr(10), ' ').replace(chr(13), ' ')}" for key, val in meta.to_dict().items()
    ]
    lines.append(",".join(CSV_COLUMNS))
    return "\n".join(lines) + "\n"


def _fmt_float(val: float | None, decimals: int) -> str:
    return "" if val is None else f"{val:.{decimals}f}"


def _fmt_int(val: int | None) -> str:
    return "" if val is None else str(val)


def format_sample_row(row: GnssSampleRow) -> str:
    """Serialize one GnssSampleRow into a CSV line (with trailing newline)."""
    fields = [
        str(row.sample_seq),
        row.utc_iso or "",
        _fmt_int(row.unix_ms),
        str(row.elapsed_ms),
        "1" if row.has_fix else "0",
        str(row.fix_quality),
        _fmt_float(row.lat_deg, 7),
        _fmt_float(row.lon_deg, 7),
        _fmt_float(row.alt_m, 2),
        _fmt_float(row.accuracy_m, 2),
        _fmt_float(row.hdop, 2),
        _fmt_float(row.speed_m_s, 3),
        _fmt_int(row.sats_in_view),
        _fmt_int(row.sats_used),
        _fmt_float(row.top4_mean_cn0_dbhz, 2),
        _fmt_float(row.mean_cn0_dbhz, 2),
        _fmt_float(row.max_cn0_dbhz, 2),
    ]
    return ",".join(fields) + "\n"


def _parse_opt_float(val: str) -> float | None:
    text = val.strip()
    return None if not text else float(text)


def _parse_opt_int(val: str) -> int | None:
    text = val.strip()
    return None if not text else int(text)


def parse_batch_file(path: Path) -> tuple[BatchMetadata, list[GnssSampleRow]]:
    """Read a unified v1 batch .txt file into (metadata, rows)."""
    raw_meta: dict[str, str] = {}
    csv_lines: list[str] = []

    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("#"):
                body = stripped[1:].strip()
                if ":" in body:
                    key, val = body.split(":", 1)
                    raw_meta[key.strip()] = val.strip()
            else:
                csv_lines.append(stripped)

    if not csv_lines:
        return BatchMetadata.from_dict(raw_meta), []

    reader = csv.DictReader(io.StringIO("\n".join(csv_lines)))
    rows: list[GnssSampleRow] = []
    for item in reader:
        rows.append(
            GnssSampleRow(
                sample_seq=int(item["sample_seq"]),
                utc_iso=item.get("utc_iso") or None,
                unix_ms=_parse_opt_int(item.get("unix_ms") or ""),
                elapsed_ms=int(item.get("elapsed_ms") or "0"),
                has_fix=(item.get("has_fix") or "0").strip() == "1",
                fix_quality=int(item.get("fix_quality") or "0"),
                lat_deg=_parse_opt_float(item.get("lat_deg") or ""),
                lon_deg=_parse_opt_float(item.get("lon_deg") or ""),
                alt_m=_parse_opt_float(item.get("alt_m") or ""),
                accuracy_m=_parse_opt_float(item.get("accuracy_m") or ""),
                hdop=_parse_opt_float(item.get("hdop") or ""),
                speed_m_s=_parse_opt_float(item.get("speed_m_s") or ""),
                sats_in_view=_parse_opt_int(item.get("sats_in_view") or ""),
                sats_used=_parse_opt_int(item.get("sats_used") or ""),
                top4_mean_cn0_dbhz=_parse_opt_float(item.get("top4_mean_cn0_dbhz") or ""),
                mean_cn0_dbhz=_parse_opt_float(item.get("mean_cn0_dbhz") or ""),
                max_cn0_dbhz=_parse_opt_float(item.get("max_cn0_dbhz") or ""),
            )
        )
    return BatchMetadata.from_dict(raw_meta), rows


def compute_cn0_stats(cn0_values: list[float]) -> Cn0Stats:
    """Compute top-4 mean, overall mean, and max C/N0 over positive readings."""
    valid = sorted((v for v in cn0_values if v > 0.0), reverse=True)
    if not valid:
        return Cn0Stats(top4_mean_dbhz=None, mean_dbhz=None, max_dbhz=None)
    top4 = valid[:4]
    return Cn0Stats(
        top4_mean_dbhz=sum(top4) / len(top4),
        mean_dbhz=sum(valid) / len(valid),
        max_dbhz=valid[0],
    )


def verify_nmea_checksum(sentence: str) -> bool:
    """Validate `$...*HH` XOR checksum on an NMEA sentence."""
    text = sentence.strip()
    if not text.startswith("$") or "*" not in text:
        return False
    body, _, rest = text[1:].partition("*")
    if len(rest) < 2:
        return False
    try:
        expected = int(rest[:2], 16)
    except ValueError:
        return False
    computed = 0
    for ch in body:
        computed ^= ord(ch)
    return computed == expected


def _nmea_dm_to_deg(value: str, hemi: str, *, is_lon: bool) -> float | None:
    if not value or not hemi:
        return None
    deg_digits = 3 if is_lon else 2
    if len(value) < deg_digits + 3:
        return None
    try:
        degrees = int(value[:deg_digits])
        minutes = float(value[deg_digits:])
    except ValueError:
        return None
    decimal = degrees + minutes / 60.0
    if hemi in ("S", "W"):
        decimal = -decimal
    elif hemi not in ("N", "E"):
        return None
    return decimal


@dataclass
class DirectNmeaState:
    """Minimal stateful NMEA decoder for `--raw-nmea-direct` laptop captures."""

    has_fix: bool = False
    fix_quality: int = 0
    lat_deg: float | None = None
    lon_deg: float | None = None
    alt_m: float | None = None
    hdop: float | None = None
    speed_m_s: float | None = None
    sats_in_view: int | None = None
    sats_used: int | None = None
    top4_mean_cn0_dbhz: float | None = None
    mean_cn0_dbhz: float | None = None
    max_cn0_dbhz: float | None = None
    utc_iso: str | None = None
    unix_ms: int | None = None
    sentences_ok: int = 0
    checksum_errors: int = 0
    _last_time_hms: str = ""
    _last_date_dmy: str = ""
    _gsv_pending: list[float] = field(default_factory=list)

    def feed(self, sentence: str) -> bool:
        """Process one raw NMEA sentence. Returns True if checksum passed."""
        text = sentence.strip()
        if not text:
            return False
        if not verify_nmea_checksum(text):
            self.checksum_errors += 1
            return False

        body = text[1:].partition("*")[0]
        parts = body.split(",")
        if not parts or len(parts[0]) < 5:
            return False

        msg_type = parts[0][-3:]
        self.sentences_ok += 1

        if msg_type == "GGA" and len(parts) >= 10:
            self._parse_gga(parts)
        elif msg_type == "GSA" and len(parts) >= 17:
            self._parse_gsa(parts)
        elif msg_type == "GSV" and len(parts) >= 4:
            self._parse_gsv(parts)
        elif msg_type == "RMC" and len(parts) >= 10:
            self._parse_rmc(parts)
        return True

    def _update_utc(self) -> None:
        if len(self._last_time_hms) < 6 or len(self._last_date_dmy) != 6:
            return
        try:
            hh = int(self._last_time_hms[0:2])
            mm = int(self._last_time_hms[2:4])
            ss_float = float(self._last_time_hms[4:])
            ss = int(ss_float)
            ms = round((ss_float - ss) * 1000.0)
            dd = int(self._last_date_dmy[0:2])
            mo = int(self._last_date_dmy[2:4])
            yy = 2000 + int(self._last_date_dmy[4:6])
            dt = datetime(yy, mo, dd, hh, mm, ss, ms * 1000, tzinfo=UTC)
        except ValueError:
            return
        self.utc_iso = dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ms:03d}Z"
        self.unix_ms = int(dt.timestamp() * 1000)

    def _parse_gga(self, parts: list[str]) -> None:
        if parts[1]:
            self._last_time_hms = parts[1]
            self._update_utc()
        quality = _parse_opt_int(parts[6]) or 0
        self.fix_quality = quality
        self.has_fix = quality > 0
        if self.has_fix:
            self.lat_deg = _nmea_dm_to_deg(parts[2], parts[3], is_lon=False)
            self.lon_deg = _nmea_dm_to_deg(parts[4], parts[5], is_lon=True)
            self.alt_m = _parse_opt_float(parts[9])
        else:
            self.lat_deg = None
            self.lon_deg = None
            self.alt_m = None
        self.sats_used = _parse_opt_int(parts[7])
        self.hdop = _parse_opt_float(parts[8])

    def _parse_gsa(self, parts: list[str]) -> None:
        if parts[16]:
            self.hdop = _parse_opt_float(parts[16])

    def _parse_gsv(self, parts: list[str]) -> None:
        total_msgs = _parse_opt_int(parts[1]) or 0
        msg_num = _parse_opt_int(parts[2]) or 0
        sats_in_view = _parse_opt_int(parts[3])
        if sats_in_view is not None:
            self.sats_in_view = sats_in_view
        if msg_num == 1:
            self._gsv_pending.clear()
        idx = 4
        while idx + 3 < len(parts):
            snr = _parse_opt_float(parts[idx + 3])
            if snr is not None and snr > 0.0:
                self._gsv_pending.append(snr)
            idx += 4
        if total_msgs > 0 and msg_num == total_msgs:
            stats = compute_cn0_stats(self._gsv_pending)
            self.top4_mean_cn0_dbhz = stats.top4_mean_dbhz
            self.mean_cn0_dbhz = stats.mean_dbhz
            self.max_cn0_dbhz = stats.max_dbhz

    def _parse_rmc(self, parts: list[str]) -> None:
        if parts[1]:
            self._last_time_hms = parts[1]
        if parts[9]:
            self._last_date_dmy = parts[9]
        self._update_utc()
        if parts[2] == "A":
            self.has_fix = True
            self.lat_deg = _nmea_dm_to_deg(parts[3], parts[4], is_lon=False)
            self.lon_deg = _nmea_dm_to_deg(parts[5], parts[6], is_lon=True)
            speed_knots = _parse_opt_float(parts[7])
            self.speed_m_s = None if speed_knots is None else speed_knots * _KNOTS_TO_MPS
        elif parts[2] == "V":
            self.has_fix = False
            self.speed_m_s = None

    def to_sample_row(self, *, sample_seq: int, elapsed_ms: int) -> GnssSampleRow:
        return GnssSampleRow(
            sample_seq=sample_seq,
            utc_iso=self.utc_iso,
            unix_ms=self.unix_ms,
            elapsed_ms=elapsed_ms,
            has_fix=self.has_fix,
            fix_quality=self.fix_quality,
            lat_deg=self.lat_deg,
            lon_deg=self.lon_deg,
            alt_m=self.alt_m,
            accuracy_m=None,
            hdop=self.hdop,
            speed_m_s=self.speed_m_s,
            sats_in_view=self.sats_in_view,
            sats_used=self.sats_used,
            top4_mean_cn0_dbhz=self.top4_mean_cn0_dbhz,
            mean_cn0_dbhz=self.mean_cn0_dbhz,
            max_cn0_dbhz=self.max_cn0_dbhz,
        )
