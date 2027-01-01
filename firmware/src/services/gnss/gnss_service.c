#include "gnss_service.h"

#include <string.h>

#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

#include "nmea_parser.h"

#define MN_GNSS_LINE_BUF_SIZE 160
#define MN_GNSS_READ_CHUNK    128

static const char *TAG = "gnss_service";

typedef struct {
    bool initialized;
    uart_port_t uart_port;
    mn_gnss_raw_nmea_cb_t raw_nmea_cb;
    void *raw_nmea_ctx;
    SemaphoreHandle_t lock;
    mn_nmea_state_t parser;
    mn_gnss_snapshot_t snapshot;
    char line_buf[MN_GNSS_LINE_BUF_SIZE];
    size_t line_len;
    int64_t start_monotonic_us;
    uint32_t next_sequence;
} gnss_service_ctx_t;

static gnss_service_ctx_t s_ctx;

static void update_snapshot_locked(int64_t now_us)
{
    mn_nmea_state_t *p = &s_ctx.parser;
    mn_gnss_snapshot_t *snap = &s_ctx.snapshot;

    snap->has_fix = p->has_fix && p->has_position;
    snap->sample.time_monotonic_us = now_us;
    snap->sample.has_time_utc = p->has_utc;
    if (p->has_utc) {
        memcpy(snap->sample.time_utc, p->utc_iso, sizeof(snap->sample.time_utc));
    } else {
        snap->sample.time_utc[0] = '\0';
    }
    snap->sample.lat_deg = p->has_position ? p->lat_deg : 0.0;
    snap->sample.lon_deg = p->has_position ? p->lon_deg : 0.0;
    snap->sample.alt_m = p->has_alt ? p->alt_m : 0.0;
    snap->sample.fix_quality = p->fix_quality;
    snap->sample.satellites = p->satellites_used;

    snap->diag.satellites_in_view = p->satellites_in_view;
    snap->diag.satellites_used = p->satellites_used;
    snap->diag.has_hdop = p->has_hdop;
    snap->diag.hdop = p->hdop;
    snap->diag.has_vdop = p->has_vdop;
    snap->diag.vdop = p->vdop;
    snap->diag.has_pdop = p->has_pdop;
    snap->diag.pdop = p->pdop;
    snap->diag.has_speed = p->has_speed;
    snap->diag.speed_m_s = p->speed_m_s;
    snap->diag.has_cn0 = p->has_cn0;
    snap->diag.top4_mean_cn0_dbhz = p->top4_mean_cn0_dbhz;
    snap->diag.mean_cn0_dbhz = p->mean_cn0_dbhz;
    snap->diag.max_cn0_dbhz = p->max_cn0_dbhz;
    snap->diag.sentences_ok = p->sentences_ok;
    snap->diag.checksum_errors = p->checksum_errors;

    if (snap->has_fix && !snap->diag.has_ttff) {
        snap->diag.has_ttff = true;
        snap->diag.ttff_ms = (now_us - s_ctx.start_monotonic_us) / 1000LL;
    }
}

esp_err_t gnss_service_init(const gnss_service_config_t *config)
{
    if (config == NULL) {
        return ESP_ERR_INVALID_ARG;
    }
    if (s_ctx.initialized) {
        return ESP_ERR_INVALID_STATE;
    }

    memset(&s_ctx, 0, sizeof(s_ctx));
    s_ctx.lock = xSemaphoreCreateMutex();
    if (s_ctx.lock == NULL) {
        return ESP_ERR_NO_MEM;
    }

    uart_config_t uart_cfg = {
        .baud_rate = config->baud_rate,
        .data_bits = UART_DATA_8_BITS,
        .parity = UART_PARITY_DISABLE,
        .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_DEFAULT,
    };

    esp_err_t err = uart_driver_install(config->uart_port, config->rx_buffer_size, 0, 0, NULL, 0);
    if (err != ESP_OK) {
        vSemaphoreDelete(s_ctx.lock);
        s_ctx.lock = NULL;
        return err;
    }

    err = uart_param_config(config->uart_port, &uart_cfg);
    if (err != ESP_OK) {
        uart_driver_delete(config->uart_port);
        vSemaphoreDelete(s_ctx.lock);
        s_ctx.lock = NULL;
        return err;
    }

    err = uart_set_pin(
        config->uart_port,
        config->tx_gpio,
        config->rx_gpio,
        UART_PIN_NO_CHANGE,
        UART_PIN_NO_CHANGE
    );
    if (err != ESP_OK) {
        uart_driver_delete(config->uart_port);
        vSemaphoreDelete(s_ctx.lock);
        s_ctx.lock = NULL;
        return err;
    }

    mn_nmea_init(&s_ctx.parser);
    s_ctx.uart_port = config->uart_port;
    s_ctx.raw_nmea_cb = config->raw_nmea_cb;
    s_ctx.raw_nmea_ctx = config->raw_nmea_ctx;
    s_ctx.start_monotonic_us = esp_timer_get_time();
    s_ctx.initialized = true;

    ESP_LOGI(
        TAG,
        "Initialized UART%d (TX=GPIO%d, RX=GPIO%d, baud=%d)",
        (int)config->uart_port,
        config->tx_gpio,
        config->rx_gpio,
        config->baud_rate
    );
    return ESP_OK;
}

esp_err_t gnss_service_poll(uint32_t timeout_ms)
{
    if (!s_ctx.initialized) {
        return ESP_ERR_INVALID_STATE;
    }

    uint8_t buf[MN_GNSS_READ_CHUNK];
    int len = uart_read_bytes(s_ctx.uart_port, buf, sizeof(buf), pdMS_TO_TICKS(timeout_ms));
    if (len <= 0) {
        return ESP_OK;
    }

    int64_t now_us = esp_timer_get_time();
    xSemaphoreTake(s_ctx.lock, portMAX_DELAY);
    s_ctx.snapshot.diag.uart_rx_bytes += (uint32_t)len;

    for (int i = 0; i < len; i++) {
        char ch = (char)buf[i];
        if (ch == '\r') {
            continue;
        }
        if (ch == '\n') {
            if (s_ctx.line_len > 0U) {
                s_ctx.line_buf[s_ctx.line_len] = '\0';
                char line_copy[MN_GNSS_LINE_BUF_SIZE];
                memcpy(line_copy, s_ctx.line_buf, s_ctx.line_len + 1U);
                s_ctx.line_len = 0U;

                if (line_copy[0] == '$') {
                    mn_nmea_feed_sentence(&s_ctx.parser, line_copy);
                    update_snapshot_locked(now_us);
                    xSemaphoreGive(s_ctx.lock);
                    if (s_ctx.raw_nmea_cb != NULL) {
                        s_ctx.raw_nmea_cb(line_copy, s_ctx.raw_nmea_ctx);
                    }
                    xSemaphoreTake(s_ctx.lock, portMAX_DELAY);
                }
            }
            continue;
        }
        if (s_ctx.line_len < (sizeof(s_ctx.line_buf) - 1U)) {
            s_ctx.line_buf[s_ctx.line_len++] = ch;
        } else {
            /* Drop oversized malformed line cleanly. */
            s_ctx.line_len = 0U;
        }
    }

    xSemaphoreGive(s_ctx.lock);
    return ESP_OK;
}

esp_err_t gnss_service_get_latest(mn_gnss_snapshot_t *out)
{
    if (!s_ctx.initialized || out == NULL) {
        return ESP_ERR_INVALID_ARG;
    }

    xSemaphoreTake(s_ctx.lock, portMAX_DELAY);
    s_ctx.snapshot.sample.sequence = s_ctx.next_sequence++;
    s_ctx.snapshot.sample.time_monotonic_us = esp_timer_get_time();
    *out = s_ctx.snapshot;
    xSemaphoreGive(s_ctx.lock);
    return ESP_OK;
}

void gnss_service_reset_ttff(void)
{
    if (!s_ctx.initialized) {
        return;
    }
    xSemaphoreTake(s_ctx.lock, portMAX_DELAY);
    s_ctx.start_monotonic_us = esp_timer_get_time();
    s_ctx.snapshot.diag.has_ttff = false;
    s_ctx.snapshot.diag.ttff_ms = 0;
    xSemaphoreGive(s_ctx.lock);
}

esp_err_t gnss_service_deinit(void)
{
    if (!s_ctx.initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    uart_driver_delete(s_ctx.uart_port);
    if (s_ctx.lock != NULL) {
        vSemaphoreDelete(s_ctx.lock);
    }
    memset(&s_ctx, 0, sizeof(s_ctx));
    return ESP_OK;
}
