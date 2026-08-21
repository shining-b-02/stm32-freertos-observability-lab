#include <stdio.h>
#include <string.h>

#include "FreeRTOS.h"
#include "app.h"
#include "app_config.h"
#include "board.h"
#include "task.h"

int main(void)
{
    board_init();
    char banner[144];
    const int banner_length = snprintf(
        banner,
        sizeof(banner),
        "BOOT,stm32-freertos-observability,board=NUCLEO-F446RE,cpu_load_pct=%d,"
        "status=UNVERIFIED_ON_HARDWARE\r\n",
        APP_CPU_LOAD_PERCENT);
    const size_t bytes_to_write =
        (banner_length > 0 && (size_t)banner_length < sizeof(banner))
            ? (size_t)banner_length
            : strlen(banner);
    (void)board_uart_blocking_write(
        (const uint8_t *)banner,
        bytes_to_write,
        100U);

    app_start();
    vTaskStartScheduler();
    board_panic();
}
