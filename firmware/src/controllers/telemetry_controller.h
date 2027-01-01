#ifndef MOTIONNODE_TELEMETRY_CONTROLLER_H
#define MOTIONNODE_TELEMETRY_CONTROLLER_H

#include "esp_err.h"
#include "telemetry_types.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Interface stub for contract-v1 batch serialization, local buffer queueing,
 * and HTTPS upload with per-device authentication (Plan 009+).
 */
esp_err_t telemetry_controller_init(void);
esp_err_t telemetry_controller_enqueue_gnss(const mn_gnss_sample_t *sample);

#ifdef __cplusplus
}
#endif

#endif /* MOTIONNODE_TELEMETRY_CONTROLLER_H */
