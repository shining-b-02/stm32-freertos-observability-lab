#include "FreeRTOS.h"
#include "board.h"
#include "task.h"

void vApplicationMallocFailedHook(void)
{
    board_panic();
}

void vApplicationStackOverflowHook(TaskHandle_t task, char *task_name)
{
    (void)task;
    (void)task_name;
    board_panic();
}
