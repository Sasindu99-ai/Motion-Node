#include <stdio.h>

#include "esp_err.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "board_pins.h"
#include "gnss_service.h"

static void emit_json_escaped(const char *s)
{
    for (const char *p = s; *p != '\0'; p++) {
        if (*p == '"' || *p == '\\') {
            putchar('\\');
            putchar(*p);
        } else if ((unsigned char)*p >= 0x20U) {
            putchar(*p);
        }
    }
}

static void on_raw_nmea(const char *sentence, void *ctx)
{
    (void)ctx;
    fputs("{\"type\":\"nmea\",\"sentence\":\"", stdout);
    emit_json_escaped(sentence);
    fputs("\"}\n", stdout);
    fflush(stdout);
}

static void emit_sample_ndjson(const mn_gnss_snapshot_t *snap, int64_t elapsed_ms)
{
    printf(
        "{\"type\":\"gnss_sample\",\"seq\":%lu,\"elapsed_ms\":%lld,\"time_monotonic_us\":%lld,",
        (unsigned long)snap->sample.sequence,
        (long long)elapsed_ms,
        (long long)snap->sample.time_monotonic_us
    );

    if (snap->sample.has_time_utc) {
        printf("\"utc_iso\":\"%s\",", snap->sample.time_utc);
    } else {
        fputs("\"utc_iso\":null,", stdout);
    }

    printf(
        "\"has_fix\":%s,\"fix_quality\":%u,",
        snap->has_fix ? "true" : "false",
        (unsigned)snap->sample.fix_quality
    );

    if (snap->has_fix) {
        printf(
            "\"lat_deg\":%.7f,\"lon_deg\":%.7f,\"alt_m\":%.2f,",
            snap->sample.lat_deg,
            snap->sample.lon_deg,
            snap->sample.alt_m
        );
    } else {
        fputs("\"lat_deg\":null,\"lon_deg\":null,\"alt_m\":null,", stdout);
    }

    if (snap->diag.has_hdop) {
        printf("\"hdop\":%.2f,", snap->diag.hdop);
    } else {
        fputs("\"hdop\":null,", stdout);
    }

    if (snap->diag.has_speed) {
        printf("\"speed_m_s\":%.3f,", snap->diag.speed_m_s);
    } else {
        fputs("\"speed_m_s\":null,", stdout);
    }

    printf(
        "\"sats_in_view\":%u,\"sats_used\":%u,",
        (unsigned)snap->diag.satellites_in_view,
        (unsigned)snap->diag.satellites_used
    );

    if (snap->diag.has_cn0) {
        printf(
            "\"top4_mean_cn0_dbhz\":%.2f,\"mean_cn0_dbhz\":%.2f,\"max_cn0_dbhz\":%.2f,",
            snap->diag.top4_mean_cn0_dbhz,
            snap->diag.mean_cn0_dbhz,
            snap->diag.max_cn0_dbhz
        );
    } else {
        fputs("\"top4_mean_cn0_dbhz\":null,\"mean_cn0_dbhz\":null,\"max_cn0_dbhz\":null,", stdout);
    }

    if (snap->diag.has_ttff) {
        printf("\"ttff_ms\":%lld,", (long long)snap->diag.ttff_ms);
    } else {
        fputs("\"ttff_ms\":null,", stdout);
    }

    printf(
        "\"checksum_errors\":%lu,\"uart_rx_bytes\":%lu}\n",
        (unsigned long)snap->diag.checksum_errors,
        (unsigned long)snap->diag.uart_rx_bytes
    );
    fflush(stdout);
}

void app_main(void)
{
    gnss_service_config_t cfg = {
        .uart_port = MN_GNSS_UART_PORT,
        .tx_gpio = MN_GNSS_UART_TX_GPIO,
        .rx_gpio = MN_GNSS_UART_RX_GPIO,
        .baud_rate = MN_GNSS_UART_BAUD,
        .rx_buffer_size = MN_GNSS_UART_RX_BUF_SIZE,
        .raw_nmea_cb = on_raw_nmea,
        .raw_nmea_ctx = NULL,
    };

    esp_err_t err = gnss_service_init(&cfg);
    if (err != ESP_OK) {
        printf("{\"type\":\"error\",\"msg\":\"gnss_service_init failed: %s\"}\n", esp_err_to_name(err));
        fflush(stdout);
        return;
    }

    int64_t start_us = esp_timer_get_time();
    int64_t next_emit_us = start_us + 1000000LL;

    while (1) {
        gnss_service_poll(50);

        int64_t now_us = esp_timer_get_time();
        if (now_us >= next_emit_us) {
            mn_gnss_snapshot_t snap;
            if (gnss_service_get_latest(&snap) == ESP_OK) {
                emit_sample_ndjson(&snap, (now_us - start_us) / 1000LL);
            }
            next_emit_us += 1000000LL;
        }
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}
