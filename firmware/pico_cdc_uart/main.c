/*
 * DualShare XN RP2040 physical-port bridge.
 * USB CDC ACM (host computer) <-> UART0 hardware RTS/CTS (controller USB-UART adapter).
 * IMPORTANT: This is a dev-evaluation bridge; compile/test on actual Pico before shipping.
 * GPIO0=UART0 TX, GPIO1=UART0 RX, GPIO2=UART0 CTS, GPIO3=UART0 RTS.
 * USB Micro-B/USB-C connector goes to ONE host computer only.
 * No networking stack, no raw MSC device, no bidirectional USB host connection.
 */
#include <stdint.h>
#include "pico/stdlib.h"
#include "hardware/uart.h"
#include "tusb.h"

#define UART_ID uart0
#define UART_BAUD 460800
#define PIN_TX 0
#define PIN_RX 1
#define PIN_CTS 2
#define PIN_RTS 3

int main(void) {
    uart_init(UART_ID, UART_BAUD);
    gpio_set_function(PIN_TX, GPIO_FUNC_UART);
    gpio_set_function(PIN_RX, GPIO_FUNC_UART);
    gpio_set_function(PIN_CTS, GPIO_FUNC_UART);
    gpio_set_function(PIN_RTS, GPIO_FUNC_UART);
    uart_set_hw_flow(UART_ID, true, true);
    uart_set_format(UART_ID, 8, 1, UART_PARITY_NONE);
    tusb_init();
    while (true) {
        tud_task();
        if (!tud_cdc_connected()) {
            /* Lose any stale UART data after host disconnect. */
            while (uart_is_readable(UART_ID)) (void)uart_getc(UART_ID);
            continue;
        }
        while (tud_cdc_available() && uart_is_writable(UART_ID)) {
            uart_putc_raw(UART_ID, (char)tud_cdc_read_char());
        }
        while (uart_is_readable(UART_ID) && tud_cdc_write_available() > 0) {
            tud_cdc_write_char((char)uart_getc(UART_ID));
        }
        tud_cdc_write_flush();
        tight_loop_contents();
    }
}
