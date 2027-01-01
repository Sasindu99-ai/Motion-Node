#include "nmea_parser.h"

#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MN_NMEA_MAX_FIELDS 24
#define MN_NMEA_BODY_MAX   128
#define MN_KNOTS_TO_MPS    0.514444

void mn_nmea_init(mn_nmea_state_t *state)
{
    if (state == NULL) {
        return;
    }
    memset(state, 0, sizeof(*state));
}

static int hex_digit_value(char ch)
{
    if (ch >= '0' && ch <= '9') {
        return ch - '0';
    }
    if (ch >= 'A' && ch <= 'F') {
        return 10 + (ch - 'A');
    }
    if (ch >= 'a' && ch <= 'f') {
        return 10 + (ch - 'a');
    }
    return -1;
}

bool mn_nmea_verify_checksum(const char *sentence)
{
    if (sentence == NULL || sentence[0] != '$') {
        return false;
    }

    uint8_t computed = 0;
    const char *p = sentence + 1;
    while (*p != '\0' && *p != '*') {
        if (*p == '\r' || *p == '\n') {
            return false;
        }
        computed ^= (uint8_t)(*p);
        p++;
    }

    if (*p != '*' || p[1] == '\0' || p[2] == '\0') {
        return false;
    }

    int hi = hex_digit_value(p[1]);
    int lo = hex_digit_value(p[2]);
    if (hi < 0 || lo < 0) {
        return false;
    }

    uint8_t expected = (uint8_t)((hi << 4) | lo);
    return computed == expected;
}

/* Split mutable NMEA body on ',' while preserving empty fields (no strtok). */
static size_t split_fields(char *body, char *fields[MN_NMEA_MAX_FIELDS])
{
    size_t count = 0;
    char *p = body;
    while (count < MN_NMEA_MAX_FIELDS) {
        fields[count++] = p;
        char *comma = strchr(p, ',');
        if (comma == NULL) {
            break;
        }
        *comma = '\0';
        p = comma + 1;
    }
    return count;
}

static bool parse_double_field(const char *field, double *out)
{
    if (field == NULL || field[0] == '\0') {
        return false;
    }
    char *endptr = NULL;
    double val = strtod(field, &endptr);
    if (endptr == field || *endptr != '\0') {
        return false;
    }
    *out = val;
    return true;
}

static bool parse_uint_field(const char *field, uint32_t *out)
{
    if (field == NULL || field[0] == '\0') {
        return false;
    }
    char *endptr = NULL;
    unsigned long val = strtoul(field, &endptr, 10);
    if (endptr == field || *endptr != '\0') {
        return false;
    }
    *out = (uint32_t)val;
    return true;
}

static bool parse_dm_coord(const char *dm, const char *hemi, bool is_lon, double *out_deg)
{
    if (dm == NULL || hemi == NULL || dm[0] == '\0' || hemi[0] == '\0') {
        return false;
    }
    size_t deg_digits = is_lon ? 3U : 2U;
    if (strlen(dm) < deg_digits + 3U) {
        return false;
    }

    int degrees = 0;
    for (size_t i = 0; i < deg_digits; i++) {
        if (!isdigit((unsigned char)dm[i])) {
            return false;
        }
        degrees = degrees * 10 + (dm[i] - '0');
    }

    double minutes = 0.0;
    if (!parse_double_field(dm + deg_digits, &minutes)) {
        return false;
    }

    double decimal = (double)degrees + (minutes / 60.0);
    if (hemi[0] == 'S' || hemi[0] == 'W') {
        decimal = -decimal;
    } else if (hemi[0] != 'N' && hemi[0] != 'E') {
        return false;
    }

    *out_deg = decimal;
    return true;
}

static bool parse_two_digits(const char *s, int *out)
{
    if (!isdigit((unsigned char)s[0]) || !isdigit((unsigned char)s[1])) {
        return false;
    }
    *out = (s[0] - '0') * 10 + (s[1] - '0');
    return true;
}

static void update_utc_iso(mn_nmea_state_t *state)
{
    if (strlen(state->_last_time_hms) < 6U || strlen(state->_last_date_dmy) != 6U) {
        return;
    }

    int hh = 0, mm = 0, dd = 0, mo = 0, yy = 0;
    double ss_raw = 0.0;
    if (!parse_two_digits(state->_last_time_hms, &hh) ||
        !parse_two_digits(state->_last_time_hms + 2, &mm) ||
        !parse_double_field(state->_last_time_hms + 4, &ss_raw) ||
        !parse_two_digits(state->_last_date_dmy, &dd) ||
        !parse_two_digits(state->_last_date_dmy + 2, &mo) ||
        !parse_two_digits(state->_last_date_dmy + 4, &yy)) {
        return;
    }

    int ss = (int)ss_raw;
    int ms = (int)((ss_raw - (double)ss) * 1000.0 + 0.5);
    if (ms >= 1000) {
        ms = 999;
    }

    int year = 2000 + yy;
    int written = snprintf(
        state->utc_iso,
        sizeof(state->utc_iso),
        "%04d-%02d-%02dT%02d:%02d:%02d.%03dZ",
        year,
        mo,
        dd,
        hh,
        mm,
        ss,
        ms
    );
    state->has_utc = (written > 0 && (size_t)written < sizeof(state->utc_iso));
}

static void copy_short_str(char *dst, size_t dst_size, const char *src)
{
    if (src == NULL || src[0] == '\0' || dst_size == 0U) {
        return;
    }
    size_t len = strlen(src);
    if (len >= dst_size) {
        len = dst_size - 1U;
    }
    memcpy(dst, src, len);
    dst[len] = '\0';
}

static void finalize_gsv_cn0(mn_nmea_state_t *state)
{
    if (state->_gsv_cn0_count == 0U) {
        state->has_cn0 = false;
        state->top4_mean_cn0_dbhz = 0.0;
        state->mean_cn0_dbhz = 0.0;
        state->max_cn0_dbhz = 0.0;
        return;
    }

    /* Simple descending insertion sort (max 64 elements, zero heap). */
    double sorted[MN_NMEA_MAX_SAT_TRACK];
    size_t n = state->_gsv_cn0_count;
    for (size_t i = 0; i < n; i++) {
        sorted[i] = state->_gsv_cn0_pending[i];
    }
    for (size_t i = 1; i < n; i++) {
        double key = sorted[i];
        size_t j = i;
        while (j > 0 && sorted[j - 1] < key) {
            sorted[j] = sorted[j - 1];
            j--;
        }
        sorted[j] = key;
    }

    double sum_all = 0.0;
    for (size_t i = 0; i < n; i++) {
        sum_all += sorted[i];
    }
    size_t top_n = n < 4U ? n : 4U;
    double sum_top = 0.0;
    for (size_t i = 0; i < top_n; i++) {
        sum_top += sorted[i];
    }

    state->has_cn0 = true;
    state->top4_mean_cn0_dbhz = sum_top / (double)top_n;
    state->mean_cn0_dbhz = sum_all / (double)n;
    state->max_cn0_dbhz = sorted[0];
}

static void parse_gga(mn_nmea_state_t *state, char *fields[MN_NMEA_MAX_FIELDS], size_t count)
{
    if (count < 10U) {
        return;
    }
    if (fields[1][0] != '\0') {
        copy_short_str(state->_last_time_hms, sizeof(state->_last_time_hms), fields[1]);
        update_utc_iso(state);
    }

    uint32_t quality = 0;
    if (parse_uint_field(fields[6], &quality)) {
        state->fix_quality = (uint8_t)quality;
        state->has_fix = (quality > 0U);
    }

    if (state->has_fix) {
        double lat = 0.0, lon = 0.0;
        if (parse_dm_coord(fields[2], fields[3], false, &lat) &&
            parse_dm_coord(fields[4], fields[5], true, &lon)) {
            state->lat_deg = lat;
            state->lon_deg = lon;
            state->has_position = true;
        }
        double alt = 0.0;
        if (parse_double_field(fields[9], &alt)) {
            state->alt_m = alt;
            state->has_alt = true;
        }
    } else {
        state->has_position = false;
        state->has_alt = false;
    }

    uint32_t sats_used = 0;
    if (parse_uint_field(fields[7], &sats_used)) {
        state->satellites_used = (uint8_t)(sats_used > 255U ? 255U : sats_used);
    }

    double hdop = 0.0;
    if (parse_double_field(fields[8], &hdop)) {
        state->hdop = hdop;
        state->has_hdop = true;
    }
}

static void parse_gsa(mn_nmea_state_t *state, char *fields[MN_NMEA_MAX_FIELDS], size_t count)
{
    if (count < 18U) {
        return;
    }
    double pdop = 0.0, hdop = 0.0, vdop = 0.0;
    if (parse_double_field(fields[15], &pdop)) {
        state->pdop = pdop;
        state->has_pdop = true;
    }
    if (parse_double_field(fields[16], &hdop)) {
        state->hdop = hdop;
        state->has_hdop = true;
    }
    if (parse_double_field(fields[17], &vdop)) {
        state->vdop = vdop;
        state->has_vdop = true;
    }
}

static void parse_gsv(mn_nmea_state_t *state, char *fields[MN_NMEA_MAX_FIELDS], size_t count)
{
    if (count < 4U) {
        return;
    }
    uint32_t total_msgs = 0, msg_num = 0, sats_view = 0;
    if (!parse_uint_field(fields[1], &total_msgs) || !parse_uint_field(fields[2], &msg_num)) {
        return;
    }
    if (parse_uint_field(fields[3], &sats_view)) {
        state->satellites_in_view = (uint8_t)(sats_view > 255U ? 255U : sats_view);
    }

    if (msg_num == 1U) {
        state->_gsv_cn0_count = 0U;
    }

    for (size_t idx = 4U; idx + 3U < count; idx += 4U) {
        double snr = 0.0;
        if (parse_double_field(fields[idx + 3U], &snr) && snr > 0.0) {
            if (state->_gsv_cn0_count < MN_NMEA_MAX_SAT_TRACK) {
                state->_gsv_cn0_pending[state->_gsv_cn0_count++] = snr;
            }
        }
    }

    if (total_msgs > 0U && msg_num == total_msgs) {
        finalize_gsv_cn0(state);
    }
}

static void parse_rmc(mn_nmea_state_t *state, char *fields[MN_NMEA_MAX_FIELDS], size_t count)
{
    if (count < 10U) {
        return;
    }
    if (fields[1][0] != '\0') {
        copy_short_str(state->_last_time_hms, sizeof(state->_last_time_hms), fields[1]);
    }
    if (fields[9][0] != '\0') {
        copy_short_str(state->_last_date_dmy, sizeof(state->_last_date_dmy), fields[9]);
    }
    update_utc_iso(state);

    if (fields[2][0] == 'A') {
        state->has_fix = true;
        double lat = 0.0, lon = 0.0;
        if (parse_dm_coord(fields[3], fields[4], false, &lat) &&
            parse_dm_coord(fields[5], fields[6], true, &lon)) {
            state->lat_deg = lat;
            state->lon_deg = lon;
            state->has_position = true;
        }
        double speed_knots = 0.0;
        if (parse_double_field(fields[7], &speed_knots)) {
            state->speed_m_s = speed_knots * MN_KNOTS_TO_MPS;
            state->has_speed = true;
        }
    } else if (fields[2][0] == 'V') {
        state->has_fix = false;
        state->has_position = false;
        state->has_speed = false;
    }
}

bool mn_nmea_feed_sentence(mn_nmea_state_t *state, const char *sentence)
{
    if (state == NULL || sentence == NULL || sentence[0] == '\0') {
        return false;
    }

    if (!mn_nmea_verify_checksum(sentence)) {
        state->checksum_errors++;
        return false;
    }

    const char *star = strchr(sentence + 1, '*');
    if (star == NULL) {
        state->checksum_errors++;
        return false;
    }

    size_t body_len = (size_t)(star - (sentence + 1));
    if (body_len < 5U || body_len >= MN_NMEA_BODY_MAX) {
        return false;
    }

    char body[MN_NMEA_BODY_MAX];
    memcpy(body, sentence + 1, body_len);
    body[body_len] = '\0';

    char *fields[MN_NMEA_MAX_FIELDS];
    size_t count = split_fields(body, fields);
    if (count == 0U || strlen(fields[0]) < 5U) {
        return false;
    }

    /* Talker-agnostic 3-character sentence ID (e.g., GGA, GSA, GSV, RMC). */
    const char *msg_type = fields[0] + strlen(fields[0]) - 3U;
    state->sentences_ok++;

    if (strcmp(msg_type, "GGA") == 0) {
        parse_gga(state, fields, count);
    } else if (strcmp(msg_type, "GSA") == 0) {
        parse_gsa(state, fields, count);
    } else if (strcmp(msg_type, "GSV") == 0) {
        parse_gsv(state, fields, count);
    } else if (strcmp(msg_type, "RMC") == 0) {
        parse_rmc(state, fields, count);
    }

    return true;
}
