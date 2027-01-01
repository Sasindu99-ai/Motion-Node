#ifndef MOTIONNODE_PROVISIONING_CONTROLLER_H
#define MOTIONNODE_PROVISIONING_CONTROLLER_H

#include <stdbool.h>
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Interface stub for SoftAP Wi-Fi provisioning (Plan 009+).
 * Wi-Fi credentials remain strictly local in protected NVS and are never
 * transmitted to the backend or written to logs.
 */
esp_err_t provisioning_controller_init(void);
bool provisioning_controller_is_provisioned(void);

#ifdef __cplusplus
}
#endif

#endif /* MOTIONNODE_PROVISIONING_CONTROLLER_H */
