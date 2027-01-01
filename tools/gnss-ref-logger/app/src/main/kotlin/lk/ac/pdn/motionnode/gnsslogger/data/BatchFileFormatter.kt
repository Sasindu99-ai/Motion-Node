package lk.ac.pdn.motionnode.gnsslogger.data

import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.util.Locale
import lk.ac.pdn.motionnode.gnsslogger.model.Cn0Stats
import lk.ac.pdn.motionnode.gnsslogger.model.GnssSampleRecord

/**
 * Pure Kotlin formatter implementing Unified Batch .txt File Contract v1.
 * Shared verbatim with hardware-tests/unit/gnss/scripts/batch_format.py.
 */
object BatchFileFormatter {
  const val FORMAT_VERSION = "1"
  const val CSV_HEADER =
    "sample_seq,utc_iso,unix_ms,elapsed_ms,has_fix,fix_quality,lat_deg,lon_deg,alt_m," +
      "accuracy_m,hdop,speed_m_s,sats_in_view,sats_used,top4_mean_cn0_dbhz,mean_cn0_dbhz,max_cn0_dbhz"

  private val SAFE_TOKEN_REGEX = Regex("[^A-Za-z0-9.\\-]+")
  private val FILENAME_TS_FORMAT =
    DateTimeFormatter.ofPattern("yyyyMMdd_HHmmss'Z'").withZone(ZoneOffset.UTC)
  private val ISO_UTC_FORMAT =
    DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'").withZone(ZoneOffset.UTC)

  fun sanitizeToken(value: String, fallback: String = "na"): String {
    val cleaned = value.trim().replace(SAFE_TOKEN_REGEX, "_").trim('_', '.')
    return cleaned.ifEmpty { fallback }
  }

  fun formatIsoUtc(epochMs: Long): String = ISO_UTC_FORMAT.format(Instant.ofEpochMilli(epochMs))

  fun buildBaseFileName(
    startedEpochMs: Long,
    source: String,
    location: String,
    cover: String,
    supplyVoltageV: String,
    startMode: String,
    batchId: String,
  ): String {
    val ts = FILENAME_TS_FORMAT.format(Instant.ofEpochMilli(startedEpochMs))
    val shortId = sanitizeToken(batchId.replace("-", "").take(8), fallback = "batch")
    return listOf(
        ts,
        sanitizeToken(source, "phone_gps"),
        sanitizeToken(location, "unknown"),
        sanitizeToken(cover, "open"),
        sanitizeToken(supplyVoltageV, "na"),
        sanitizeToken(startMode, "unknown"),
        shortId,
      )
      .joinToString("__")
  }

  fun formatHeader(
    batchId: String,
    source: String,
    deviceModel: String,
    location: String,
    cover: String,
    supplyVoltageV: String,
    startMode: String,
    provider: String,
    airplaneMode: Boolean,
    startedUtc: String,
    targetDurationSec: Int,
    notes: String,
  ): String {
    fun clean(s: String) = s.replace('\n', ' ').replace('\r', ' ').trim()
    return buildString {
      appendLine("# format_version: $FORMAT_VERSION")
      appendLine("# batch_id: ${clean(batchId)}")
      appendLine("# source: ${clean(source)}")
      appendLine("# device_model: ${clean(deviceModel)}")
      appendLine("# location: ${clean(location)}")
      appendLine("# cover: ${clean(cover)}")
      appendLine("# supply_voltage_v: ${clean(supplyVoltageV)}")
      appendLine("# start_mode: ${clean(startMode)}")
      appendLine("# provider: ${clean(provider)}")
      appendLine("# airplane_mode: ${if (airplaneMode) "true" else "false"}")
      appendLine("# started_utc: ${clean(startedUtc)}")
      appendLine("# target_duration_s: $targetDurationSec")
      appendLine("# notes: ${clean(notes)}")
      appendLine(CSV_HEADER)
    }
  }

  fun formatRow(record: GnssSampleRecord): String {
    fun fmtDouble(v: Double?, decimals: Int): String =
      if (v == null || !v.isFinite()) "" else String.format(Locale.US, "%.${decimals}f", v)

    fun fmtFloat(v: Float?, decimals: Int): String =
      if (v == null || !v.isFinite()) "" else String.format(Locale.US, "%.${decimals}f", v)

    return listOf(
        record.sampleSeq.toString(),
        record.utcIso ?: "",
        record.unixMs?.toString() ?: "",
        record.elapsedMs.toString(),
        if (record.hasFix) "1" else "0",
        record.fixQuality.toString(),
        fmtDouble(record.latDeg, 7),
        fmtDouble(record.lonDeg, 7),
        fmtDouble(record.altM, 2),
        fmtFloat(record.accuracyM, 2),
        fmtDouble(record.hdop, 2),
        fmtFloat(record.speedMS, 3),
        record.satsInView?.toString() ?: "",
        record.satsUsed?.toString() ?: "",
        fmtDouble(record.top4MeanCn0DbHz, 2),
        fmtDouble(record.meanCn0DbHz, 2),
        fmtDouble(record.maxCn0DbHz, 2),
      )
      .joinToString(",") + "\n"
  }

  fun computeCn0Stats(cn0Values: List<Double>): Cn0Stats {
    val valid = cn0Values.filter { it.isFinite() && it > 0.0 }.sortedDescending()
    if (valid.isEmpty()) {
      return Cn0Stats(top4MeanDbHz = null, meanDbHz = null, maxDbHz = null)
    }
    val top4 = valid.take(4)
    return Cn0Stats(
      top4MeanDbHz = top4.average(),
      meanDbHz = valid.average(),
      maxDbHz = valid.first(),
    )
  }
}
