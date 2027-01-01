#include "main.h"

#include "esp_err.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "board_pins.h"
#include "gnss_service.h"

static const char *TAG = "motionnode_main";

void motionnode_app_main(void)
{
    ESP_LOGI(TAG, "Starting MotionNode firmware baseline on %s", MN_BOARD_NAME);

    gnss_service_config_t gnss_cfg = {
        .uart_port = MN_GNSS_UART_PORT,
        .tx_gpio = MN_GNSS_UART_TX_GPIO,
        .rx_gpio = MN_GNSS_UART_RX_GPIO,
        .baud_rate = MN_GNSS_UART_BAUD,
        .rx_buffer_size = MN_GNSS_UART_RX_BUF_SIZE,
        .raw_nmea_cb = NULL,
        .raw_nmea_ctx = NULL,
    };

    esp_err_t err = gnss_service_init(&gnss_cfg);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "gnss_service_init failed: %s", esp_err_to_name(err));
        return;
    }

    int64_t next_log_us = 0;
    while (1) {
        gnss_service_poll(100);

        mn_gnss_snapshot_t snap;
        if (gnss_service_get_latest(&snap) == ESP_OK &&
            snap.sample.time_monotonic_us >= next_log_us) {
            ESP_LOGI(
                TAG,
                "GNSS fix=%d q=%u sats=%u/%u top4_cn0=%.1f hdop=%.2f ttff_ms=%lld errs=%lu",
                snap.has_fix ? 1 : 0,
                (unsigned)snap.sample.fix_quality,
                (unsigned)snap.sample.satellites,
                (unsigned)snap.diag.satellites_in_view,
                snap.diag.has_cn0 ? snap.diag.top4_mean_cn0_dbhz : -1.0,
                snap.diag.has_hdop ? snap.diag.hdop : -1.0,
                (long long)snap.diag.ttff_ms,
                (unsigned long)snap.diag.checksum_errors
            );
            next_log_us = snap.sample.time_monotonic_us + 2000000LL;
        }
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}
