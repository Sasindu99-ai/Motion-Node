#ifndef MOTIONNODE_SESSION_CONTROLLER_H
#define MOTIONNODE_SESSION_CONTROLLER_H

#include <stdbool.h>
#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * Interface stub for RecordingSession lifecycle management (Plan 009+).
 */
esp_err_t session_controller_init(void);
esp_err_t session_controller_start(void);
esp_err_t session_controller_stop(void);
bool session_controller_is_recording(void);

#ifdef __cplusplus
}
#endif

#endif /* MOTIONNODE_SESSION_CONTROLLER_H */
