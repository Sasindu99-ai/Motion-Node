package lk.ac.pdn.motionnode.gnsslogger.data

import java.time.Instant
import lk.ac.pdn.motionnode.gnsslogger.model.GnssSampleRecord
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class BatchFileFormatterTest {

  @Test
  fun buildBaseFileName_sanitizesTokensAndUsesUtcTimestamp() {
    val epochMs = Instant.parse("2027-01-01T14:30:12Z").toEpochMilli()
    val name =
      BatchFileFormatter.buildBaseFileName(
        startedEpochMs = epochMs,
        source = "phone gps",
        location = "building f2!",
        cover = "thick plastic",
        supplyVoltageV = "3.7V",
        startMode = "cold_start",
        batchId = "12345678-abcd-ef01-2345-67890abcdef0",
      )
    assertEquals(
      "20270101_143012Z__phone_gps__building_f2__thick_plastic__3.7V__cold_start__12345678",
      name,
    )
  }

  @Test
  fun formatHeader_containsUnifiedV1KeysAndCsvHeader() {
    val header =
      BatchFileFormatter.formatHeader(
        batchId = "batch-1",
        source = "phone_gps",
        deviceModel = "Test Phone",
        location = "outdoor_clear",
        cover = "open",
        supplyVoltageV = "3.7V",
        startMode = "tracking",
        provider = "gps",
        airplaneMode = true,
        startedUtc = "2027-01-01T10:00:00.000Z",
        targetDurationSec = 120,
        notes = "line1\nline2",
      )
    assertTrue(header.contains("# format_version: 1"))
    assertTrue(header.contains("# provider: gps"))
    assertTrue(header.contains("# airplane_mode: true"))
    assertTrue(header.contains("# notes: line1 line2"))
    assertTrue(header.trimEnd().endsWith(BatchFileFormatter.CSV_HEADER))
  }

  @Test
  fun formatRow_handlesFixAndNoFixRows() {
    val noFix =
      GnssSampleRecord(
        sampleSeq = 0,
        utcIso = null,
        unixMs = null,
        elapsedMs = 1000L,
        hasFix = false,
        fixQuality = 0,
        latDeg = null,
        lonDeg = null,
        altM = null,
        accuracyM = null,
        hdop = null,
        speedMS = null,
        satsInView = 6,
        satsUsed = 0,
        top4MeanCn0DbHz = 24.5,
        meanCn0DbHz = 20.0,
        maxCn0DbHz = 27.0,
      )
    assertEquals("0,,,1000,0,0,,,,,,,6,0,24.50,20.00,27.00\n", BatchFileFormatter.formatRow(noFix))

    val fix =
      noFix.copy(
        sampleSeq = 1,
        utcIso = "2027-01-01T10:00:02.000Z",
        unixMs = 1798797602000L,
        elapsedMs = 2000L,
        hasFix = true,
        fixQuality = 1,
        latDeg = 7.254321,
        lonDeg = 80.5912345,
        altM = 500.5,
        accuracyM = 3.2f,
        hdop = 1.1,
        speedMS = 0.25f,
        satsInView = 10,
        satsUsed = 8,
        top4MeanCn0DbHz = 38.75,
        meanCn0DbHz = 33.25,
        maxCn0DbHz = 41.0,
      )
    assertEquals(
      "1,2027-01-01T10:00:02.000Z,1798797602000,2000,1,1,7.2543210,80.5912345,500.50,3.20,1.10,0.250,10,8,38.75,33.25,41.00\n",
      BatchFileFormatter.formatRow(fix),
    )
  }

  @Test
  fun computeCn0Stats_handlesEmptySmallAndLargeLists() {
    val empty = BatchFileFormatter.computeCn0Stats(emptyList())
    assertNull(empty.top4MeanDbHz)
    assertNull(empty.meanDbHz)
    assertNull(empty.maxDbHz)

    val small = BatchFileFormatter.computeCn0Stats(listOf(0.0, 30.0, 20.0))
    assertEquals(25.0, small.top4MeanDbHz!!, 1e-6)
    assertEquals(25.0, small.meanDbHz!!, 1e-6)
    assertEquals(30.0, small.maxDbHz!!, 1e-6)

    val large = BatchFileFormatter.computeCn0Stats(listOf(10.0, 40.0, 35.0, 38.0, 37.0, 20.0))
    assertEquals(37.5, large.top4MeanDbHz!!, 1e-6)
    assertEquals(40.0, large.maxDbHz!!, 1e-6)
    assertEquals(30.0, large.meanDbHz!!, 1e-6)
  }
}
