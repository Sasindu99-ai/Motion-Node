package lk.ac.pdn.motionnode.gnsslogger.ui

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.location.LocationManager
import android.os.Build
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Switch
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import java.util.Locale
import kotlinx.coroutines.launch
import lk.ac.pdn.motionnode.gnsslogger.data.BatchRepository
import lk.ac.pdn.motionnode.gnsslogger.model.BatchConfig
import lk.ac.pdn.motionnode.gnsslogger.model.BatchSummary
import lk.ac.pdn.motionnode.gnsslogger.model.LiveGnssState
import lk.ac.pdn.motionnode.gnsslogger.service.GnssLoggingService

private val LOCATION_PRESETS =
  listOf(
    "outdoor_clear",
    "outdoor_covered",
    "building_f1",
    "building_f2",
    "building_f3",
    "building_f4",
  )
private val COVER_PRESETS = listOf("open", "thick_plastic", "thick_wood")
private val VOLTAGE_PRESETS = listOf("3.0V", "3.3V", "3.5V", "3.7V", "4.2V", "5.0V")
private val START_MODE_PRESETS = listOf("tracking", "cold_start", "warm_start", "hot_start")
private val DURATION_PRESETS = listOf(60 to "60s", 120 to "120s", 180 to "180s", 0 to "Manual")

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GnssLoggerApp() {
  val context = LocalContext.current
  val lifecycleOwner = LocalLifecycleOwner.current
  val repository = remember { BatchRepository(context) }
  val snackbarHostState = remember { SnackbarHostState() }
  val scope = rememberCoroutineScope()

  val liveState by GnssLoggingService.liveState.collectAsState()
  var selectedTab by remember { mutableIntStateOf(0) }
  var savedBatches by remember { mutableStateOf(repository.listBatches()) }

  var hasLocationPermission by remember { mutableStateOf(checkLocationPermission(context)) }
  var gpsEnabled by remember { mutableStateOf(checkGpsEnabled(context)) }
  var airplaneModeOn by remember { mutableStateOf(checkAirplaneMode(context)) }

  var pendingSafFileName by remember { mutableStateOf<String?>(null) }

  val permissionLauncher =
    rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
      hasLocationPermission = checkLocationPermission(context)
      gpsEnabled = checkGpsEnabled(context)
      airplaneModeOn = checkAirplaneMode(context)
    }

  val saveAsLauncher =
    rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("text/plain")) { uri ->
      val fileName = pendingSafFileName
      pendingSafFileName = null
      if (uri != null && fileName != null) {
        val result = repository.copyBatchToUri(fileName, uri)
        scope.launch {
          snackbarHostState.showSnackbar(
            if (result.isSuccess) "Saved $fileName" else "Save failed: ${result.exceptionOrNull()?.message}"
          )
        }
      }
    }

  DisposableEffect(lifecycleOwner) {
    val observer = LifecycleEventObserver { _, event ->
      if (event == Lifecycle.Event.ON_RESUME) {
        hasLocationPermission = checkLocationPermission(context)
        gpsEnabled = checkGpsEnabled(context)
        airplaneModeOn = checkAirplaneMode(context)
        savedBatches = repository.listBatches()
      }
    }
    lifecycleOwner.lifecycle.addObserver(observer)
    onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
  }

  // Refresh saved list whenever recording stops.
  LaunchedEffect(liveState.isRecording) {
    if (!liveState.isRecording) {
      savedBatches = repository.listBatches()
    }
  }

  Scaffold(
    topBar = { TopAppBar(title = { Text("MotionNode GNSS Logger") }) },
    snackbarHost = { SnackbarHost(snackbarHostState) },
  ) { innerPadding ->
    Column(modifier = Modifier.fillMaxSize().padding(innerPadding)) {
      StatusBanner(
        hasLocationPermission = hasLocationPermission,
        gpsEnabled = gpsEnabled,
        airplaneModeOn = airplaneModeOn,
        onRequestPermission = {
          val perms = buildList {
            add(Manifest.permission.ACCESS_FINE_LOCATION)
            add(Manifest.permission.ACCESS_COARSE_LOCATION)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
              add(Manifest.permission.POST_NOTIFICATIONS)
            }
          }
          permissionLauncher.launch(perms.toTypedArray())
        },
        onOpenLocationSettings = {
          context.startActivity(Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS))
        },
      )

      TabRow(selectedTabIndex = selectedTab) {
        Tab(selected = selectedTab == 0, onClick = { selectedTab = 0 }, text = { Text("Record") })
        Tab(
          selected = selectedTab == 1,
          onClick = {
            savedBatches = repository.listBatches()
            selectedTab = 1
          },
          text = { Text("Saved (${savedBatches.size})") },
        )
      }

      if (selectedTab == 0) {
        RecordTab(
          liveState = liveState,
          canStart = hasLocationPermission && gpsEnabled,
          onStart = { config ->
            val intent = GnssLoggingService.buildStartIntent(context, config)
            ContextCompat.startForegroundService(context, intent)
          },
          onStop = { context.startService(GnssLoggingService.buildStopIntent(context)) },
        )
      } else {
        SavedBatchesTab(
          batches = savedBatches,
          onExportAll = {
            val (ok, fail) = repository.exportAllToDownloads()
            scope.launch {
              snackbarHostState.showSnackbar(
                "Exported $ok file(s) to Downloads/${BatchRepository.EXPORT_FOLDER_NAME}" +
                  if (fail > 0) " ($fail failed)" else ""
              )
            }
          },
          onExportOne = { summary ->
            val mainResult = repository.exportToDownloads(summary.fileName)
            val nmeaResult = summary.companionNmeaFileName?.let { repository.exportToDownloads(it) }
            scope.launch {
              val msg =
                if (mainResult.isSuccess && (nmeaResult == null || nmeaResult.isSuccess)) {
                  "Exported to Downloads/${BatchRepository.EXPORT_FOLDER_NAME}"
                } else {
                  "Export failed: ${mainResult.exceptionOrNull()?.message ?: nmeaResult?.exceptionOrNull()?.message}"
                }
              snackbarHostState.showSnackbar(msg)
            }
          },
          onSaveAs = { fileName ->
            pendingSafFileName = fileName
            saveAsLauncher.launch(fileName)
          },
          onShare = { fileName ->
            val uri = repository.shareUriFor(fileName)
            val shareIntent =
              Intent(Intent.ACTION_SEND).apply {
                type = "text/plain"
                putExtra(Intent.EXTRA_STREAM, uri)
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
              }
            context.startActivity(Intent.createChooser(shareIntent, "Share GNSS batch"))
          },
          onDelete = { summary ->
            repository.deleteBatch(summary)
            savedBatches = repository.listBatches()
            scope.launch { snackbarHostState.showSnackbar("Deleted ${summary.fileName}") }
          },
        )
      }
    }
  }
}

@Composable
private fun StatusBanner(
  hasLocationPermission: Boolean,
  gpsEnabled: Boolean,
  airplaneModeOn: Boolean,
  onRequestPermission: () -> Unit,
  onOpenLocationSettings: () -> Unit,
) {
  val isIdeal = hasLocationPermission && gpsEnabled && airplaneModeOn
  val containerColor =
    if (isIdeal) MaterialTheme.colorScheme.secondaryContainer
    else MaterialTheme.colorScheme.errorContainer

  Card(
    modifier = Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp),
    colors = CardDefaults.cardColors(containerColor = containerColor),
  ) {
    Column(modifier = Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
      Text(
        text =
          "Provider: GPS_ONLY | Perm: ${if (hasLocationPermission) "OK" else "MISSING"} | " +
            "GPS: ${if (gpsEnabled) "ON" else "OFF"} | " +
            "Airplane: ${if (airplaneModeOn) "ON" else "OFF (turn ON!)"}",
        style = MaterialTheme.typography.labelMedium,
        fontWeight = FontWeight.SemiBold,
      )
      if (!airplaneModeOn) {
        Text(
          text = "Enable Airplane Mode + keep GPS ON to avoid Wi-Fi/cell assistance.",
          style = MaterialTheme.typography.bodySmall,
        )
      }
      Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        if (!hasLocationPermission) {
          TextButton(onClick = onRequestPermission) { Text("Grant Permission") }
        }
        if (!gpsEnabled) {
          TextButton(onClick = onOpenLocationSettings) { Text("Enable GPS") }
        }
      }
    }
  }
}

@Composable
private fun RecordTab(
  liveState: LiveGnssState,
  canStart: Boolean,
  onStart: (BatchConfig) -> Unit,
  onStop: () -> Unit,
) {
  var location by remember { mutableStateOf("outdoor_clear") }
  var cover by remember { mutableStateOf("open") }
  var voltage by remember { mutableStateOf("3.7V") }
  var startMode by remember { mutableStateOf("tracking") }
  var durationSec by remember { mutableIntStateOf(120) }
  var logRawNmea by remember { mutableStateOf(true) }
  var notes by remember { mutableStateOf("") }

  Column(
    modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(12.dp),
    verticalArrangement = Arrangement.spacedBy(10.dp),
  ) {
    LiveTelemetryCard(liveState)

    if (liveState.isRecording) {
      Button(
        onClick = onStop,
        modifier = Modifier.fillMaxWidth().height(50.dp),
        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error),
      ) {
        Text("Stop Batch")
      }
    } else {
      Button(
        onClick = {
          onStart(
            BatchConfig(
              location = location,
              cover = cover,
              supplyVoltageV = voltage,
              startMode = startMode,
              targetDurationSec = durationSec,
              logRawNmea = logRawNmea,
              notes = notes,
            )
          )
        },
        enabled = canStart,
        modifier = Modifier.fillMaxWidth().height(50.dp),
      ) {
        Text("Start Pure-GNSS Batch")
      }
    }

    HorizontalDivider()

    ChipSelector("Location", LOCATION_PRESETS, location, enabled = !liveState.isRecording) {
      location = it
    }
    OutlinedTextField(
      value = location,
      onValueChange = { location = it },
      label = { Text("Custom / active location tag") },
      singleLine = true,
      enabled = !liveState.isRecording,
      modifier = Modifier.fillMaxWidth(),
    )

    ChipSelector("Antenna Cover", COVER_PRESETS, cover, enabled = !liveState.isRecording) {
      cover = it
    }
    OutlinedTextField(
      value = cover,
      onValueChange = { cover = it },
      label = { Text("Cover tag (e.g. open, thick_plastic, thick_wood)") },
      singleLine = true,
      enabled = !liveState.isRecording,
      modifier = Modifier.fillMaxWidth(),
    )

    ChipSelector("Supply Voltage", VOLTAGE_PRESETS, voltage, enabled = !liveState.isRecording) {
      voltage = it
    }
    OutlinedTextField(
      value = voltage,
      onValueChange = { voltage = it },
      label = { Text("Voltage label (match NEO-6M DUT run)") },
      singleLine = true,
      enabled = !liveState.isRecording,
      modifier = Modifier.fillMaxWidth(),
    )

    ChipSelector("Start Mode", START_MODE_PRESETS, startMode, enabled = !liveState.isRecording) {
      startMode = it
    }

    Text("Duration", style = MaterialTheme.typography.labelLarge)
    Row(
      modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
      horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
      DURATION_PRESETS.forEach { (sec, label) ->
        FilterChip(
          selected = durationSec == sec,
          onClick = { durationSec = sec },
          enabled = !liveState.isRecording,
          label = { Text(label) },
        )
      }
    }

    Row(
      modifier = Modifier.fillMaxWidth(),
      verticalAlignment = Alignment.CenterVertically,
      horizontalArrangement = Arrangement.SpaceBetween,
    ) {
      Text("Log raw NMEA (*_nmea.txt)", style = MaterialTheme.typography.bodyMedium)
      Switch(
        checked = logRawNmea,
        onCheckedChange = { logRawNmea = it },
        enabled = !liveState.isRecording,
      )
    }

    OutlinedTextField(
      value = notes,
      onValueChange = { notes = it },
      label = { Text("Notes (cover thickness mm, spacing, weather)") },
      enabled = !liveState.isRecording,
      modifier = Modifier.fillMaxWidth(),
      maxLines = 3,
    )

    Spacer(modifier = Modifier.height(16.dp))
  }
}

@Composable
private fun ChipSelector(
  label: String,
  options: List<String>,
  selected: String,
  enabled: Boolean,
  onSelect: (String) -> Unit,
) {
  Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
    Text(label, style = MaterialTheme.typography.labelLarge)
    Row(
      modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
      horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
      options.forEach { option ->
        FilterChip(
          selected = selected == option,
          onClick = { onSelect(option) },
          enabled = enabled,
          label = { Text(option) },
        )
      }
    }
  }
}

@Composable
private fun LiveTelemetryCard(state: LiveGnssState) {
  fun fmt(v: Double?, dec: Int) =
    if (v == null) "—" else String.format(Locale.US, "%.${dec}f", v)

  Card(modifier = Modifier.fillMaxWidth()) {
    Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
      Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
      ) {
        Text(
          text = if (state.hasFix) "FIX ACQUIRED" else if (state.isRecording) "SEARCHING" else "IDLE",
          style = MaterialTheme.typography.titleMedium,
          fontWeight = FontWeight.Bold,
        )
        Text(
          text =
            "${state.elapsedMs / 1000}s" +
              if (state.targetDurationSec > 0) " / ${state.targetDurationSec}s" else "",
          style = MaterialTheme.typography.labelLarge,
          fontFamily = FontFamily.Monospace,
        )
      }
      Text(text = state.statusMessage, style = MaterialTheme.typography.bodySmall)
      Text(
        text = "Lat: ${fmt(state.latDeg, 7)}   Lon: ${fmt(state.lonDeg, 7)}",
        fontFamily = FontFamily.Monospace,
        style = MaterialTheme.typography.bodyMedium,
      )
      Text(
        text =
          "Alt: ${fmt(state.altM, 2)} m   Acc: ${state.accuracyM?.let { String.format(Locale.US, "%.1f m", it) } ?: "—"}   " +
            "TTFF: ${state.ttffMs?.let { String.format(Locale.US, "%.1f s", it / 1000.0) } ?: "—"}",
        fontFamily = FontFamily.Monospace,
        style = MaterialTheme.typography.bodySmall,
      )
      Text(
        text =
          "Sats: ${state.satsUsed ?: "—"}/${state.satsInView ?: "—"}   " +
            "Top4 C/N0: ${fmt(state.top4MeanCn0DbHz, 1)}   " +
            "Mean: ${fmt(state.meanCn0DbHz, 1)}   Max: ${fmt(state.maxCn0DbHz, 1)} dB-Hz",
        fontFamily = FontFamily.Monospace,
        style = MaterialTheme.typography.bodySmall,
      )
      Text(
        text = "Samples written: ${state.sampleCount}",
        style = MaterialTheme.typography.labelMedium,
      )
    }
  }
}

@Composable
private fun SavedBatchesTab(
  batches: List<BatchSummary>,
  onExportAll: () -> Unit,
  onExportOne: (BatchSummary) -> Unit,
  onSaveAs: (String) -> Unit,
  onShare: (String) -> Unit,
  onDelete: (BatchSummary) -> Unit,
) {
  Column(modifier = Modifier.fillMaxSize().padding(12.dp)) {
    Button(
      onClick = onExportAll,
      enabled = batches.isNotEmpty(),
      modifier = Modifier.fillMaxWidth(),
    ) {
      Text("Export All to Downloads/${BatchRepository.EXPORT_FOLDER_NAME}")
    }
    Spacer(modifier = Modifier.height(8.dp))

    if (batches.isEmpty()) {
      Text(
        text = "No saved batches yet. Record a batch on the Record tab.",
        style = MaterialTheme.typography.bodyMedium,
        modifier = Modifier.padding(top = 24.dp),
      )
    } else {
      LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        items(batches, key = { it.fileName }) { summary ->
          Card(modifier = Modifier.fillMaxWidth()) {
            Column(
              modifier = Modifier.padding(10.dp),
              verticalArrangement = Arrangement.spacedBy(4.dp),
            ) {
              Text(
                text = "${summary.location} | ${summary.cover} | ${summary.supplyVoltageV} | ${summary.startMode}",
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold,
              )
              Text(
                text = summary.fileName,
                style = MaterialTheme.typography.bodySmall,
                fontFamily = FontFamily.Monospace,
              )
              Text(
                text =
                  "${summary.sampleCount} rows | ${summary.sizeBytes} bytes" +
                    if (summary.companionNmeaFileName != null) " | +NMEA" else "",
                style = MaterialTheme.typography.labelSmall,
              )
              Row(
                modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
              ) {
                OutlinedButton(onClick = { onExportOne(summary) }) { Text("Downloads") }
                OutlinedButton(onClick = { onSaveAs(summary.fileName) }) { Text("Save As") }
                OutlinedButton(onClick = { onShare(summary.fileName) }) { Text("Share") }
                TextButton(
                  onClick = { onDelete(summary) },
                  colors = ButtonDefaults.textButtonColors(contentColor = MaterialTheme.colorScheme.error),
                ) {
                  Text("Delete")
                }
              }
            }
          }
        }
      }
    }
  }
}

private fun checkLocationPermission(context: Context): Boolean =
  ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) ==
    PackageManager.PERMISSION_GRANTED

private fun checkGpsEnabled(context: Context): Boolean {
  val lm = context.getSystemService(Context.LOCATION_SERVICE) as LocationManager
  return lm.isProviderEnabled(LocationManager.GPS_PROVIDER)
}

private fun checkAirplaneMode(context: Context): Boolean =
  Settings.Global.getInt(context.contentResolver, Settings.Global.AIRPLANE_MODE_ON, 0) != 0
