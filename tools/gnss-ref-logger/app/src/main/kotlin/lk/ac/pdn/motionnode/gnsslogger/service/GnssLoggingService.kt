package lk.ac.pdn.motionnode.gnsslogger.service

import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.location.GnssStatus
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.location.OnNmeaMessageListener
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.provider.Settings
import androidx.core.app.NotificationCompat
import java.io.BufferedWriter
import java.io.FileWriter
import java.util.UUID
import java.util.concurrent.atomic.AtomicReference
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import lk.ac.pdn.motionnode.gnsslogger.MainActivity
import lk.ac.pdn.motionnode.gnsslogger.data.BatchFileFormatter
import lk.ac.pdn.motionnode.gnsslogger.data.BatchRepository
import lk.ac.pdn.motionnode.gnsslogger.model.BatchConfig
import lk.ac.pdn.motionnode.gnsslogger.model.Cn0Stats
import lk.ac.pdn.motionnode.gnsslogger.model.GnssSampleRecord
import lk.ac.pdn.motionnode.gnsslogger.model.LiveGnssState

/**
 * Foreground service that logs pure GNSS data strictly from LocationManager.GPS_PROVIDER
 * (never FusedLocationProvider) alongside GnssStatus C/N0 stats and optional raw NMEA.
 */
class GnssLoggingService : Service() {

  private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
  private lateinit var locationManager: LocationManager
  private lateinit var repository: BatchRepository
  private var wakeLock: PowerManager.WakeLock? = null
  private var tickerJob: Job? = null

  private var batchWriter: BufferedWriter? = null
  private var nmeaWriter: BufferedWriter? = null
  private val writeLock = Any()

  private var activeFileName: String? = null
  private var targetDurationSec: Int = 0
  private var batchStartElapsedMs: Long = 0L
  private var sampleSeq: Int = 0
  private var ttffMs: Long? = null
  private var listenersRegistered = false

  private val latestLocation = AtomicReference<Location?>(null)
  private val latestLocationReceivedMs = AtomicReference<Long>(0L)
  private val latestSatsInView = AtomicReference<Int?>(null)
  private val latestSatsUsed = AtomicReference<Int?>(null)
  private val latestCn0 = AtomicReference(Cn0Stats(null, null, null))

  private val mainHandler = Handler(Looper.getMainLooper())

  private val locationListener =
    object : LocationListener {
      override fun onLocationChanged(location: Location) {
        if (location.provider != LocationManager.GPS_PROVIDER) return
        latestLocation.set(location)
        latestLocationReceivedMs.set(SystemClock.elapsedRealtime())
        if (ttffMs == null) {
          ttffMs = (SystemClock.elapsedRealtime() - batchStartElapsedMs).coerceAtLeast(0L)
        }
      }

      override fun onProviderDisabled(provider: String) {
        if (provider == LocationManager.GPS_PROVIDER) {
          _liveState.value = _liveState.value.copy(statusMessage = "GPS provider disabled")
        }
      }
    }

  private val gnssStatusCallback =
    object : GnssStatus.Callback() {
      override fun onSatelliteStatusChanged(status: GnssStatus) {
        val count = status.satelliteCount
        var used = 0
        val cn0Values = ArrayList<Double>(count)
        for (i in 0 until count) {
          if (status.usedInFix(i)) used++
          val cn0 = status.getCn0DbHz(i).toDouble()
          if (cn0 > 0.0) cn0Values.add(cn0)
        }
        latestSatsInView.set(count)
        latestSatsUsed.set(used)
        latestCn0.set(BatchFileFormatter.computeCn0Stats(cn0Values))
      }
    }

  private val nmeaListener = OnNmeaMessageListener { message, _ ->
    val cleaned = message.trim()
    if (cleaned.isEmpty()) return@OnNmeaMessageListener
    synchronized(writeLock) {
      nmeaWriter?.apply {
        write(cleaned)
        newLine()
        flush()
      }
    }
  }

  override fun onCreate() {
    super.onCreate()
    locationManager = getSystemService(Context.LOCATION_SERVICE) as LocationManager
    repository = BatchRepository(this)
    createNotificationChannel()
  }

  override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
    when (intent?.action) {
      ACTION_STOP -> {
        stopBatch("Stopped by user")
        stopSelf()
      }
      ACTION_START -> {
        if (_liveState.value.isRecording) return START_NOT_STICKY
        val config =
          BatchConfig(
            location = intent.getStringExtra(EXTRA_LOCATION) ?: "outdoor_clear",
            cover = intent.getStringExtra(EXTRA_COVER) ?: "open",
            supplyVoltageV = intent.getStringExtra(EXTRA_VOLTAGE) ?: "3.7V",
            startMode = intent.getStringExtra(EXTRA_START_MODE) ?: "tracking",
            targetDurationSec = intent.getIntExtra(EXTRA_DURATION_SEC, 120),
            logRawNmea = intent.getBooleanExtra(EXTRA_LOG_NMEA, true),
            notes = intent.getStringExtra(EXTRA_NOTES) ?: "",
          )
        startBatch(config)
      }
    }
    return START_NOT_STICKY
  }

  @SuppressLint("MissingPermission")
  private fun startBatch(config: BatchConfig) {
    val notification = buildNotification("Starting pure-GNSS batch...")
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
      startForeground(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION)
    } else {
      startForeground(NOTIFICATION_ID, notification)
    }

    val startedWallMs = System.currentTimeMillis()
    val startedUtc = BatchFileFormatter.formatIsoUtc(startedWallMs)
    val batchId = UUID.randomUUID().toString()
    val baseName =
      BatchFileFormatter.buildBaseFileName(
        startedEpochMs = startedWallMs,
        source = "phone_gps",
        location = config.location,
        cover = config.cover,
        supplyVoltageV = config.supplyVoltageV,
        startMode = config.startMode,
        batchId = batchId,
      )
    val fileName = "$baseName.txt"
    val nmeaFileName = "${baseName}_nmea.txt"

    val airplaneMode =
      Settings.Global.getInt(contentResolver, Settings.Global.AIRPLANE_MODE_ON, 0) != 0
    val deviceModel = "${Build.MANUFACTURER} ${Build.MODEL} (Android ${Build.VERSION.RELEASE})"

    synchronized(writeLock) {
      batchWriter =
        BufferedWriter(FileWriter(repository.batchFile(fileName), false)).apply {
          write(
            BatchFileFormatter.formatHeader(
              batchId = batchId,
              source = "phone_gps",
              deviceModel = deviceModel,
              location = config.location,
              cover = config.cover,
              supplyVoltageV = config.supplyVoltageV,
              startMode = config.startMode,
              provider = LocationManager.GPS_PROVIDER,
              airplaneMode = airplaneMode,
              startedUtc = startedUtc,
              targetDurationSec = config.targetDurationSec,
              notes = config.notes,
            )
          )
          flush()
        }
      nmeaWriter =
        if (config.logRawNmea) {
          BufferedWriter(FileWriter(repository.batchFile(nmeaFileName), false))
        } else {
          null
        }
    }

    activeFileName = fileName
    targetDurationSec = config.targetDurationSec
    batchStartElapsedMs = SystemClock.elapsedRealtime()
    sampleSeq = 0
    ttffMs = null
    latestLocation.set(null)
    latestLocationReceivedMs.set(0L)
    latestSatsInView.set(null)
    latestSatsUsed.set(null)
    latestCn0.set(Cn0Stats(null, null, null))

    acquireWakeLock()

    try {
      locationManager.requestLocationUpdates(
        LocationManager.GPS_PROVIDER,
        1000L,
        0f,
        locationListener,
        Looper.getMainLooper(),
      )
      if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
        locationManager.registerGnssStatusCallback(mainExecutor, gnssStatusCallback)
        if (config.logRawNmea) {
          locationManager.addNmeaListener(mainExecutor, nmeaListener)
        }
      } else {
        @Suppress("DEPRECATION")
        locationManager.registerGnssStatusCallback(gnssStatusCallback, mainHandler)
        if (config.logRawNmea) {
          @Suppress("DEPRECATION")
          locationManager.addNmeaListener(nmeaListener, mainHandler)
        }
      }
      listenersRegistered = true
    } catch (e: SecurityException) {
      stopBatch("Location permission denied")
      stopSelf()
      return
    }

    _liveState.value =
      LiveGnssState(
        isRecording = true,
        activeFileName = fileName,
        targetDurationSec = targetDurationSec,
        statusMessage = "Recording ($fileName)",
      )

    tickerJob =
      scope.launch {
        while (isActive) {
          delay(1000L)
          val elapsedMs = (SystemClock.elapsedRealtime() - batchStartElapsedMs).coerceAtLeast(0L)
          emitSampleRow(elapsedMs)
          if (targetDurationSec > 0 && elapsedMs >= targetDurationSec * 1000L) {
            stopBatch("Completed ${targetDurationSec}s batch")
            stopSelf()
            break
          }
        }
      }
  }

  private fun emitSampleRow(elapsedMs: Long) {
    val nowElapsed = SystemClock.elapsedRealtime()
    val loc = latestLocation.get()
    val locAgeMs = nowElapsed - latestLocationReceivedMs.get()
    // Treat GPS fix as stale if no update arrived within the last 3.5 s.
    val hasFreshFix = loc != null && latestLocationReceivedMs.get() > 0L && locAgeMs <= 3500L
    val cn0 = latestCn0.get()

    val record =
      GnssSampleRecord(
        sampleSeq = sampleSeq,
        utcIso = if (hasFreshFix) BatchFileFormatter.formatIsoUtc(loc!!.time) else null,
        unixMs = if (hasFreshFix) loc!!.time else null,
        elapsedMs = elapsedMs,
        hasFix = hasFreshFix,
        fixQuality = if (hasFreshFix) 1 else 0,
        latDeg = if (hasFreshFix) loc!!.latitude else null,
        lonDeg = if (hasFreshFix) loc!!.longitude else null,
        altM = if (hasFreshFix && loc!!.hasAltitude()) loc.altitude else null,
        accuracyM = if (hasFreshFix && loc!!.hasAccuracy()) loc.accuracy else null,
        hdop = null,
        speedMS = if (hasFreshFix && loc!!.hasSpeed()) loc.speed else null,
        satsInView = latestSatsInView.get(),
        satsUsed = latestSatsUsed.get(),
        top4MeanCn0DbHz = cn0.top4MeanDbHz,
        meanCn0DbHz = cn0.meanDbHz,
        maxCn0DbHz = cn0.maxDbHz,
      )

    synchronized(writeLock) {
      batchWriter?.apply {
        write(BatchFileFormatter.formatRow(record))
        flush()
      }
    }

    sampleSeq++
    val state =
      LiveGnssState(
        isRecording = true,
        activeFileName = activeFileName,
        elapsedMs = elapsedMs,
        targetDurationSec = targetDurationSec,
        sampleCount = sampleSeq,
        ttffMs = ttffMs,
        hasFix = hasFreshFix,
        latDeg = record.latDeg,
        lonDeg = record.lonDeg,
        altM = record.altM,
        accuracyM = record.accuracyM,
        speedMS = record.speedMS,
        satsInView = record.satsInView,
        satsUsed = record.satsUsed,
        top4MeanCn0DbHz = cn0.top4MeanDbHz,
        meanCn0DbHz = cn0.meanDbHz,
        maxCn0DbHz = cn0.maxDbHz,
        statusMessage = if (hasFreshFix) "FIX acquired" else "Searching satellites...",
      )
    _liveState.value = state

    val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    nm.notify(
      NOTIFICATION_ID,
      buildNotification(
        "${if (hasFreshFix) "FIX" else "NO FIX"} | $sampleSeq samples | " +
          "top4 C/N0=${cn0.top4MeanDbHz?.let { "%.1f".format(it) } ?: "-"}"
      ),
    )
  }

  private fun stopBatch(reason: String) {
    tickerJob?.cancel()
    tickerJob = null

    if (listenersRegistered) {
      try {
        locationManager.removeUpdates(locationListener)
      } catch (_: Exception) {}
      try {
        locationManager.unregisterGnssStatusCallback(gnssStatusCallback)
      } catch (_: Exception) {}
      try {
        locationManager.removeNmeaListener(nmeaListener)
      } catch (_: Exception) {}
      listenersRegistered = false
    }

    synchronized(writeLock) {
      try {
        batchWriter?.flush()
        batchWriter?.close()
      } catch (_: Exception) {}
      batchWriter = null
      try {
        nmeaWriter?.flush()
        nmeaWriter?.close()
      } catch (_: Exception) {}
      nmeaWriter = null
    }

    releaseWakeLock()

    _liveState.value =
      _liveState.value.copy(
        isRecording = false,
        statusMessage = reason,
      )
  }

  private fun acquireWakeLock() {
    val pm = getSystemService(Context.POWER_SERVICE) as PowerManager
    wakeLock =
      pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "MotionNodeGnssLogger::BatchLock").apply {
        setReferenceCounted(false)
        acquire(60L * 60L * 1000L) // safety cap: 1 hour
      }
  }

  private fun releaseWakeLock() {
    wakeLock?.let { wl ->
      if (wl.isHeld) {
        wl.release()
      }
    }
    wakeLock = null
  }

  private fun createNotificationChannel() {
    val channel =
      NotificationChannel(
        CHANNEL_ID,
        "GNSS Batch Logging",
        NotificationManager.IMPORTANCE_LOW,
      )
    val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    nm.createNotificationChannel(channel)
  }

  private fun buildNotification(text: String): Notification {
    val openIntent =
      PendingIntent.getActivity(
        this,
        0,
        Intent(this, MainActivity::class.java),
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
      )
    return NotificationCompat.Builder(this, CHANNEL_ID)
      .setContentTitle("MotionNode GNSS Logger")
      .setContentText(text)
      .setSmallIcon(android.R.drawable.ic_menu_mylocation)
      .setContentIntent(openIntent)
      .setOngoing(true)
      .build()
  }

  override fun onDestroy() {
    stopBatch("Service stopped")
    scope.cancel()
    super.onDestroy()
  }

  override fun onBind(intent: Intent?): IBinder? = null

  companion object {
    const val ACTION_START = "lk.ac.pdn.motionnode.gnsslogger.START"
    const val ACTION_STOP = "lk.ac.pdn.motionnode.gnsslogger.STOP"
    const val EXTRA_LOCATION = "location"
    const val EXTRA_COVER = "cover"
    const val EXTRA_VOLTAGE = "voltage"
    const val EXTRA_START_MODE = "start_mode"
    const val EXTRA_DURATION_SEC = "duration_sec"
    const val EXTRA_LOG_NMEA = "log_nmea"
    const val EXTRA_NOTES = "notes"

    private const val CHANNEL_ID = "gnss_logging_channel"
    private const val NOTIFICATION_ID = 1001

    private val _liveState = MutableStateFlow(LiveGnssState())
    val liveState: StateFlow<LiveGnssState> = _liveState.asStateFlow()

    fun buildStartIntent(context: Context, config: BatchConfig): Intent =
      Intent(context, GnssLoggingService::class.java).apply {
        action = ACTION_START
        putExtra(EXTRA_LOCATION, config.location)
        putExtra(EXTRA_COVER, config.cover)
        putExtra(EXTRA_VOLTAGE, config.supplyVoltageV)
        putExtra(EXTRA_START_MODE, config.startMode)
        putExtra(EXTRA_DURATION_SEC, config.targetDurationSec)
        putExtra(EXTRA_LOG_NMEA, config.logRawNmea)
        putExtra(EXTRA_NOTES, config.notes)
      }

    fun buildStopIntent(context: Context): Intent =
      Intent(context, GnssLoggingService::class.java).apply { action = ACTION_STOP }
  }
}
