#ifndef MOTIONNODE_GNSS_SERVICE_H
#define MOTIONNODE_GNSS_SERVICE_H

#include <stdint.h>

#include "driver/uart.h"
#include "esp_err.h"
#include "telemetry_types.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Callback invoked for each complete raw NMEA sentence received on UART.
 * Keep the callback fast and non-blocking.
 */
typedef void (*mn_gnss_raw_nmea_cb_t)(const char *sentence, void *ctx);

typedef struct {
    uart_port_t uart_port;
    int tx_gpio;
    int rx_gpio;
    int baud_rate;
    int rx_buffer_size;
    mn_gnss_raw_nmea_cb_t raw_nmea_cb;
    void *raw_nmea_ctx;
} gnss_service_config_t;

esp_err_t gnss_service_init(const gnss_service_config_t *config);

/**
 * Read available bytes from UART for up to timeout_ms, frame NMEA lines,
 * invoke raw_nmea_cb if set, and update the parsed snapshot.
 */
esp_err_t gnss_service_poll(uint32_t timeout_ms);

/**
 * Copy the latest thread-safe GNSS snapshot (sample + diagnostics).
 */
esp_err_t gnss_service_get_latest(mn_gnss_snapshot_t *out);

/**
 * Reset TTFF measurement origin (e.g., at the start of a new test batch).
 */
void gnss_service_reset_ttff(void);

esp_err_t gnss_service_deinit(void);

#ifdef __cplusplus
}
#endif

#endif /* MOTIONNODE_GNSS_SERVICE_H */
