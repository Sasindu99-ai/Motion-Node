package lk.ac.pdn.motionnode.gnsslogger.data

import android.content.ContentValues
import android.content.Context
import android.net.Uri
import android.os.Environment
import android.provider.MediaStore
import androidx.core.content.FileProvider
import java.io.File
import lk.ac.pdn.motionnode.gnsslogger.model.BatchSummary

/**
 * Manages crash-safe app-private batch .txt files and exports to mobile storage:
 *  - MediaStore.Downloads -> Downloads/MotionNode-GNSS-Tests/ (Android 10+, no storage perm)
 *  - Storage Access Framework (SAF) user-picked URI
 *  - FileProvider share sheet URI
 */
class BatchRepository(private val context: Context) {

  val batchesDir: File
    get() = File(context.filesDir, "batches").apply { mkdirs() }

  fun batchFile(fileName: String): File = File(batchesDir, fileName)

  fun listBatches(): List<BatchSummary> {
    val files =
      batchesDir
        .listFiles { file ->
          file.isFile && file.name.endsWith(".txt") && !file.name.endsWith("_nmea.txt")
        }
        ?.sortedByDescending { it.lastModified() }
        ?: return emptyList()

    return files.map { file ->
      val meta = mutableMapOf<String, String>()
      var sampleCount = 0
      file.useLines { lines ->
        lines.forEach { line ->
          when {
            line.startsWith("#") -> {
              val body = line.removePrefix("#").trim()
              val sep = body.indexOf(':')
              if (sep > 0) {
                meta[body.substring(0, sep).trim()] = body.substring(sep + 1).trim()
              }
            }
            line.isNotBlank() && !line.startsWith("sample_seq,") -> sampleCount++
          }
        }
      }
      val nmeaName = file.name.removeSuffix(".txt") + "_nmea.txt"
      val hasNmea = File(batchesDir, nmeaName).exists()
      BatchSummary(
        fileName = file.name,
        companionNmeaFileName = if (hasNmea) nmeaName else null,
        sizeBytes = file.length(),
        sampleCount = sampleCount,
        location = meta["location"] ?: "unknown",
        cover = meta["cover"] ?: "open",
        supplyVoltageV = meta["supply_voltage_v"] ?: "na",
        startMode = meta["start_mode"] ?: "unknown",
        startedUtc = meta["started_utc"] ?: "",
        lastModifiedMs = file.lastModified(),
      )
    }
  }

  fun deleteBatch(summary: BatchSummary): Boolean {
    val mainDeleted = batchFile(summary.fileName).delete()
    summary.companionNmeaFileName?.let { batchFile(it).delete() }
    return mainDeleted
  }

  fun shareUriFor(fileName: String): Uri =
    FileProvider.getUriForFile(
      context,
      "${context.packageName}.fileprovider",
      batchFile(fileName),
    )

  fun copyBatchToUri(fileName: String, destinationUri: Uri): Result<Unit> = runCatching {
    val source = batchFile(fileName)
    require(source.exists()) { "Batch file not found: $fileName" }
    context.contentResolver.openOutputStream(destinationUri)?.use { out ->
      source.inputStream().use { input -> input.copyTo(out) }
    } ?: error("Unable to open destination URI")
  }

  fun exportToDownloads(fileName: String): Result<String> = runCatching {
    val source = batchFile(fileName)
    require(source.exists()) { "Batch file not found: $fileName" }
    val resolver = context.contentResolver
    val relativePath = "${Environment.DIRECTORY_DOWNLOADS}/$EXPORT_FOLDER_NAME"
    val values =
      ContentValues().apply {
        put(MediaStore.MediaColumns.DISPLAY_NAME, fileName)
        put(MediaStore.MediaColumns.MIME_TYPE, "text/plain")
        put(MediaStore.MediaColumns.RELATIVE_PATH, relativePath)
        put(MediaStore.MediaColumns.IS_PENDING, 1)
      }
    val itemUri =
      resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
        ?: error("Failed to create entry in Downloads/$EXPORT_FOLDER_NAME")

    try {
      resolver.openOutputStream(itemUri)?.use { out ->
        source.inputStream().use { input -> input.copyTo(out) }
      } ?: error("Failed to open output stream for $fileName")
      values.clear()
      values.put(MediaStore.MediaColumns.IS_PENDING, 0)
      resolver.update(itemUri, values, null, null)
    } catch (e: Exception) {
      resolver.delete(itemUri, null, null)
      throw e
    }
    "Downloads/$EXPORT_FOLDER_NAME/$fileName"
  }

  fun exportAllToDownloads(): Pair<Int, Int> {
    var exported = 0
    var failed = 0
    listBatches().forEach { summary ->
      if (exportToDownloads(summary.fileName).isSuccess) exported++ else failed++
      summary.companionNmeaFileName?.let { nmea ->
        if (exportToDownloads(nmea).isSuccess) exported++ else failed++
      }
    }
    return exported to failed
  }

  companion object {
    const val EXPORT_FOLDER_NAME = "MotionNode-GNSS-Tests"
  }
}
