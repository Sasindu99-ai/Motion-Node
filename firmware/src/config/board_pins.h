#ifndef MOTIONNODE_BOARD_PINS_H
#define MOTIONNODE_BOARD_PINS_H

#include "driver/uart.h"

/**
 * Hardware pin mapping for ESP32-C6 SuperMini prototype.
 * No secrets, Wi-Fi credentials, or device tokens belong in this header.
 *
 * Strapping pins to AVOID for external peripherals:
 *   GPIO4 (MTMS), GPIO5 (MTDI), GPIO8 (ROM log / RGB LED),
 *   GPIO9 (BOOT button), GPIO15 (JTAG_SEL / onboard LED).
 *
 * Native USB-C Serial/JTAG (used for flashing & laptop batch capture):
 *   GPIO12 (USB D-), GPIO13 (USB D+).
 */

#define MN_BOARD_NAME "ESP32-C6-SuperMini"

/* Hardware UART1 mapped to board TX/RX labels (non-strapping pins). */
#define MN_GNSS_UART_PORT        UART_NUM_1
#define MN_GNSS_UART_TX_GPIO     16
#define MN_GNSS_UART_RX_GPIO     17
#define MN_GNSS_UART_BAUD        9600
#define MN_GNSS_UART_RX_BUF_SIZE 2048

#endif /* MOTIONNODE_BOARD_PINS_H */
