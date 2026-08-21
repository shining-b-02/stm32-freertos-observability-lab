#ifndef APP_H
#define APP_H

#include <stdint.h>

void app_start(void);
void app_button_isr(uint32_t captured_cycle);
void app_uart_tx_complete_isr(void);
void app_uart_error_isr(void);
void app_spi_txrx_complete_isr(void);
void app_spi_error_isr(void);

#endif
