#ifndef MOTIONNODE_NMEA_PARSER_H
#define MOTIONNODE_NMEA_PARSER_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Pure ISO C11 NMEA-0183 parser (zero ESP-IDF headers, zero heap allocation).
 * Talker-agnostic: accepts $GP*, $GN*, $GL*, $GA*, and $GB* for GGA/GSA/GSV/RMC.
 */

#define MN_NMEA_MAX_SAT_TRACK 64
#define MN_NMEA_UTC_BUF_LEN   28

typedef struct {
    bool has_fix;
    uint8_t fix_quality;
    bool has_position;
    double lat_deg;
    double lon_deg;
    bool has_alt;
    double alt_m;
    bool has_hdop;
    double hdop;
    bool has_vdop;
    double vdop;
    bool has_pdop;
    double pdop;
    bool has_speed;
    double speed_m_s;
    uint8_t satellites_used;
    uint8_t satellites_in_view;
    bool has_cn0;
    double top4_mean_cn0_dbhz;
    double mean_cn0_dbhz;
    double max_cn0_dbhz;
    bool has_utc;
    char utc_iso[MN_NMEA_UTC_BUF_LEN];
    uint32_t sentences_ok;
    uint32_t checksum_errors;

    /* Internal parser state (do not mutate directly). */
    char _last_time_hms[16];
    char _last_date_dmy[8];
    double _gsv_cn0_pending[MN_NMEA_MAX_SAT_TRACK];
    size_t _gsv_cn0_count;
} mn_nmea_state_t;

void mn_nmea_init(mn_nmea_state_t *state);

/**
 * Validate `$...*HH` XOR checksum on a NMEA sentence.
 */
bool mn_nmea_verify_checksum(const char *sentence);

/**
 * Feed one complete NMEA sentence (with or without trailing CR/LF).
 * Returns true if the sentence passed checksum validation and was accepted.
 */
bool mn_nmea_feed_sentence(mn_nmea_state_t *state, const char *sentence);

#ifdef __cplusplus
}
#endif

#endif /* MOTIONNODE_NMEA_PARSER_H */
