package lk.ac.pdn.motionnode.gnsslogger.model

data class BatchConfig(
  val location: String = "outdoor_clear",
  val cover: String = "open",
  val supplyVoltageV: String = "3.7V",
  val startMode: String = "tracking",
  val targetDurationSec: Int = 120,
  val logRawNmea: Boolean = true,
  val notes: String = "",
)

data class GnssSampleRecord(
  val sampleSeq: Int,
  val utcIso: String?,
  val unixMs: Long?,
  val elapsedMs: Long,
  val hasFix: Boolean,
  val fixQuality: Int,
  val latDeg: Double?,
  val lonDeg: Double?,
  val altM: Double?,
  val accuracyM: Float?,
  val hdop: Double?,
  val speedMS: Float?,
  val satsInView: Int?,
  val satsUsed: Int?,
  val top4MeanCn0DbHz: Double?,
  val meanCn0DbHz: Double?,
  val maxCn0DbHz: Double?,
)

data class Cn0Stats(
  val top4MeanDbHz: Double?,
  val meanDbHz: Double?,
  val maxDbHz: Double?,
)

data class BatchSummary(
  val fileName: String,
  val companionNmeaFileName: String?,
  val sizeBytes: Long,
  val sampleCount: Int,
  val location: String,
  val cover: String,
  val supplyVoltageV: String,
  val startMode: String,
  val startedUtc: String,
  val lastModifiedMs: Long,
)

data class LiveGnssState(
  val isRecording: Boolean = false,
  val activeFileName: String? = null,
  val elapsedMs: Long = 0L,
  val targetDurationSec: Int = 0,
  val sampleCount: Int = 0,
  val ttffMs: Long? = null,
  val hasFix: Boolean = false,
  val latDeg: Double? = null,
  val lonDeg: Double? = null,
  val altM: Double? = null,
  val accuracyM: Float? = null,
  val speedMS: Float? = null,
  val satsInView: Int? = null,
  val satsUsed: Int? = null,
  val top4MeanCn0DbHz: Double? = null,
  val meanCn0DbHz: Double? = null,
  val maxCn0DbHz: Double? = null,
  val statusMessage: String = "Idle",
)
