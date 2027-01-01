#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "nmea_parser.h"

static void make_sentence(const char *body, char *out, size_t out_size)
{
    unsigned char chk = 0;
    for (const char *p = body; *p != '\0'; p++) {
        chk ^= (unsigned char)(*p);
    }
    int n = snprintf(out, out_size, "$%s*%02X", body, (unsigned int)chk);
    assert(n > 0 && (size_t)n < out_size);
}

static void test_valid_neo6m_cycle(void)
{
    mn_nmea_state_t st;
    mn_nmea_init(&st);

    char line[128];
    make_sentence("GPGGA,100002.00,0715.2592,N,08035.4741,E,1,07,1.15,501.2,M,-94.0,M,,", line, sizeof(line));
    assert(mn_nmea_feed_sentence(&st, line));

    make_sentence("GPGSA,A,3,01,03,06,11,14,17,22,,,,,,2.10,1.15,1.76", line, sizeof(line));
    assert(mn_nmea_feed_sentence(&st, line));

    make_sentence("GPGSV,2,1,05,01,60,040,42,03,45,120,38,06,30,210,36,11,25,300,34", line, sizeof(line));
    assert(mn_nmea_feed_sentence(&st, line));

    make_sentence("GPGSV,2,2,05,14,15,080,20", line, sizeof(line));
    assert(mn_nmea_feed_sentence(&st, line));

    make_sentence("GPRMC,100002.00,A,0715.2592,N,08035.4741,E,1.944,0.0,010127,,,A", line, sizeof(line));
    assert(mn_nmea_feed_sentence(&st, line));

    assert(st.has_fix);
    assert(st.has_position);
    assert(st.fix_quality == 1U);
    assert(st.satellites_used == 7U);
    assert(st.satellites_in_view == 5U);
    assert(fabs(st.lat_deg - 7.25432) < 1e-4);
    assert(fabs(st.lon_deg - 80.591235) < 1e-4);
    assert(fabs(st.alt_m - 501.2) < 1e-3);
    assert(st.has_hdop && fabs(st.hdop - 1.15) < 1e-3);
    assert(st.has_pdop && fabs(st.pdop - 2.10) < 1e-3);
    assert(st.has_vdop && fabs(st.vdop - 1.76) < 1e-3);
    assert(st.has_speed && fabs(st.speed_m_s - 1.0) < 0.01);
    assert(st.has_cn0);
    assert(fabs(st.top4_mean_cn0_dbhz - 37.5) < 1e-3);
    assert(fabs(st.mean_cn0_dbhz - 34.0) < 1e-3);
    assert(fabs(st.max_cn0_dbhz - 42.0) < 1e-3);
    assert(st.has_utc);
    assert(strcmp(st.utc_iso, "2027-01-01T10:00:02.000Z") == 0);
    assert(st.sentences_ok == 5U);
    assert(st.checksum_errors == 0U);
}

static void test_multi_constellation_and_hemispheres(void)
{
    mn_nmea_state_t st;
    mn_nmea_init(&st);

    char line[128];
    make_sentence("GNGGA,123456.50,3352.1280,S,15112.5580,W,2,09,0.9,45.5,M,0.0,M,,", line, sizeof(line));
    assert(mn_nmea_feed_sentence(&st, line));
    assert(st.has_fix && st.has_position);
    assert(st.lat_deg < 0.0);
    assert(st.lon_deg < 0.0);
    assert(st.fix_quality == 2U);

    make_sentence("GNRMC,123456.50,A,3352.1280,S,15112.5580,W,0.0,0.0,150627,,,D", line, sizeof(line));
    assert(mn_nmea_feed_sentence(&st, line));
    assert(st.has_utc);
    assert(strcmp(st.utc_iso, "2027-06-15T12:34:56.500Z") == 0);
}

static void test_bad_checksum_and_nofix_empty_fields(void)
{
    mn_nmea_state_t st;
    mn_nmea_init(&st);

    assert(!mn_nmea_feed_sentence(&st, "$GPGGA,100002.00,0715.2592,N,08035.4741,E,1,07,1.15,501.2,M,-94.0,M,,*00"));
    assert(st.checksum_errors == 1U);
    assert(st.sentences_ok == 0U);

    char line[128];
    make_sentence("GPGGA,,,,,,0,00,99.99,,,,,,", line, sizeof(line));
    assert(mn_nmea_feed_sentence(&st, line));
    assert(!st.has_fix);
    assert(!st.has_position);
    assert(st.satellites_used == 0U);
    assert(st.has_hdop && fabs(st.hdop - 99.99) < 1e-3);
}

int main(void)
{
    test_valid_neo6m_cycle();
    test_multi_constellation_and_hemispheres();
    test_bad_checksum_and_nofix_empty_fields();
    printf("All nmea_parser host unit tests PASSED.\n");
    return 0;
}
