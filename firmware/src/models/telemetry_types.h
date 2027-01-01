#ifndef MOTIONNODE_TELEMETRY_TYPES_H
#define MOTIONNODE_TELEMETRY_TYPES_H

#include <stdbool.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Contract-aligned telemetry structs matching docs/device/telemetry-contract.md (v1).
 */

#define MN_TELEMETRY_SCHEMA_VERSION 1
#define MN_UTC_ISO_BUF_LEN          28

typedef struct {
    uint32_t sequence;
    int64_t time_monotonic_us;
    bool has_time_utc;
    char time_utc[MN_UTC_ISO_BUF_LEN];
    double lat_deg;
    double lon_deg;
    double alt_m;
    uint8_t fix_quality;
    uint8_t satellites;
} mn_gnss_sample_t;

typedef struct {
    uint8_t satellites_in_view;
    uint8_t satellites_used;
    bool has_hdop;
    double hdop;
    bool has_vdop;
    double vdop;
    bool has_pdop;
    double pdop;
    bool has_speed;
    double speed_m_s;
    bool has_cn0;
    double top4_mean_cn0_dbhz;
    double mean_cn0_dbhz;
    double max_cn0_dbhz;
    bool has_ttff;
    int64_t ttff_ms;
    uint32_t sentences_ok;
    uint32_t checksum_errors;
    uint32_t uart_rx_bytes;
} mn_gnss_diagnostics_t;

typedef struct {
    bool has_fix;
    mn_gnss_sample_t sample;
    mn_gnss_diagnostics_t diag;
} mn_gnss_snapshot_t;

/* Forward-looking placeholders for upcoming services (Plan 009+). */
typedef struct {
    uint32_t sequence;
    int64_t time_monotonic_us;
    bool has_time_utc;
    char time_utc[MN_UTC_ISO_BUF_LEN];
    float accel_m_s2[3];
    float gyro_rad_s[3];
    float mag_uT[3];
    float quat_wxyz[4];
} mn_imu_sample_t;

typedef struct {
    uint32_t sequence;
    int64_t time_monotonic_us;
    bool has_time_utc;
    char time_utc[MN_UTC_ISO_BUF_LEN];
    float pressure_pa;
    float temperature_c;
    bool has_humidity;
    float relative_humidity_pct;
} mn_env_sample_t;

#ifdef __cplusplus
}
#endif

#endif /* MOTIONNODE_TELEMETRY_TYPES_H */
