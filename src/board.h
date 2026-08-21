#ifndef BOARD_H
#define BOARD_H

#include <stddef.h>
#include <stdint.h>

#include "stm32f4xx_hal.h"

extern UART_HandleTypeDef huart2;
extern SPI_HandleTypeDef hspi2;
extern I2C_HandleTypeDef hi2c1;
extern TIM_HandleTypeDef htim2;

extern DMA_HandleTypeDef hdma_usart2_tx;
extern DMA_HandleTypeDef hdma_spi2_rx;
extern DMA_HandleTypeDef hdma_spi2_tx;

void board_init(void);
void board_panic(void) __attribute__((noreturn));
void board_led_toggle(void);
uint32_t board_cycle_count(void);
uint32_t board_cycles_to_us(uint32_t cycles);
void board_runtime_timer_reset(void);
uint32_t board_runtime_timer_read_us(void);
HAL_StatusTypeDef board_uart_blocking_write(const uint8_t *data, size_t length, uint32_t timeout_ms);

#endif
