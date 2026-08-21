#include "app.h"

#include <stdio.h>
#include <string.h>

#include "FreeRTOS.h"
#include "app_config.h"
#include "board.h"
#include "metrics.h"
#include "queue.h"
#include "semphr.h"
#include "task.h"

typedef struct {
    uint32_t captured_cycle;
} button_event_t;

typedef struct {
    metric_window_t scheduler_jitter_us;
    metric_window_t interrupt_to_task_us;
    metric_window_t spi_dma_us;
    metric_window_t i2c_probe_us;
    volatile uint32_t button_queue_drops;
    volatile uint32_t uart_errors;
    volatile uint32_t spi_errors;
    volatile uint32_t i2c_errors;
} app_metrics_t;

static app_metrics_t metrics;
static QueueHandle_t button_queue;
static SemaphoreHandle_t uart_tx_done;
static SemaphoreHandle_t spi_txrx_done;
static TaskHandle_t periodic_task_handle;
static TaskHandle_t event_task_handle;
static TaskHandle_t spi_task_handle;
static TaskHandle_t i2c_task_handle;
static TaskHandle_t telemetry_task_handle;
static TaskHandle_t load_task_handle;

static uint8_t spi_tx[APP_SPI_LOOPBACK_BYTES];
static uint8_t spi_rx[APP_SPI_LOOPBACK_BYTES];

static void periodic_task(void *argument);
static void event_task(void *argument);
static void spi_task(void *argument);
static void i2c_task(void *argument);
static void telemetry_task(void *argument);
static void load_task(void *argument);
static bool uart_dma_write(const char *text);
static uint32_t snapshot_p99(const metric_window_t *window);
static void emit_task_stats(uint32_t uptime_ms);

void app_start(void)
{
    metric_window_init(&metrics.scheduler_jitter_us);
    metric_window_init(&metrics.interrupt_to_task_us);
    metric_window_init(&metrics.spi_dma_us);
    metric_window_init(&metrics.i2c_probe_us);

    button_queue = xQueueCreate(16U, sizeof(button_event_t));
    uart_tx_done = xSemaphoreCreateBinary();
    spi_txrx_done = xSemaphoreCreateBinary();
    if ((button_queue == NULL) || (uart_tx_done == NULL) || (spi_txrx_done == NULL)) {
        board_panic();
    }
    vQueueAddToRegistry(button_queue, "button-q");

    if (xTaskCreate(periodic_task, "periodic", 256U, NULL, 5U, &periodic_task_handle) != pdPASS ||
        xTaskCreate(event_task, "event", 256U, NULL, 4U, &event_task_handle) != pdPASS ||
        xTaskCreate(spi_task, "spi-dma", 320U, NULL, 3U, &spi_task_handle) != pdPASS ||
        xTaskCreate(i2c_task, "i2c-probe", 256U, NULL, 2U, &i2c_task_handle) != pdPASS ||
        xTaskCreate(telemetry_task, "telemetry", 512U, NULL, 1U, &telemetry_task_handle) != pdPASS ||
        xTaskCreate(load_task, "cpu-load", 192U, NULL, 1U, &load_task_handle) != pdPASS) {
        board_panic();
    }
}

static void load_task(void *argument)
{
    (void)argument;
    TickType_t last_wake = xTaskGetTickCount();
    const uint32_t window_ms = 10U;
    const uint32_t busy_cycles =
        ((SystemCoreClock / 1000U) * window_ms * APP_CPU_LOAD_PERCENT) / 100U;
    for (;;) {
        const uint32_t started_cycle = board_cycle_count();
        while ((board_cycle_count() - started_cycle) < busy_cycles) {
            __NOP();
        }
        vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(window_ms));
    }
}

static void periodic_task(void *argument)
{
    (void)argument;
    TickType_t last_wake = xTaskGetTickCount();
    uint32_t previous_cycle = board_cycle_count();
    const uint32_t expected_cycles =
        (SystemCoreClock / 1000U) * APP_PERIODIC_TASK_PERIOD_MS;
    uint32_t led_divider = 0U;

    for (;;) {
        vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(APP_PERIODIC_TASK_PERIOD_MS));
        const uint32_t current_cycle = board_cycle_count();
        const uint32_t elapsed_cycles = current_cycle - previous_cycle;
        previous_cycle = current_cycle;
        const uint32_t error_cycles = (elapsed_cycles > expected_cycles)
                                          ? elapsed_cycles - expected_cycles
                                          : expected_cycles - elapsed_cycles;
        metric_window_record(&metrics.scheduler_jitter_us, board_cycles_to_us(error_cycles));

        if (++led_divider >= (500U / APP_PERIODIC_TASK_PERIOD_MS)) {
            led_divider = 0U;
            board_led_toggle();
        }
    }
}

static void event_task(void *argument)
{
    (void)argument;
    button_event_t event;
    for (;;) {
        if (xQueueReceive(button_queue, &event, portMAX_DELAY) == pdTRUE) {
            const uint32_t latency_cycles = board_cycle_count() - event.captured_cycle;
            metric_window_record(
                &metrics.interrupt_to_task_us,
                board_cycles_to_us(latency_cycles));
        }
    }
}

static void spi_task(void *argument)
{
    (void)argument;
    TickType_t last_wake = xTaskGetTickCount();
    for (uint32_t index = 0U; index < APP_SPI_LOOPBACK_BYTES; ++index) {
        spi_tx[index] = (uint8_t)(index ^ 0xA5U);
    }

    for (;;) {
        vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(APP_SPI_PERIOD_MS));
#if APP_ENABLE_SPI_LOOPBACK
        memset(spi_rx, 0, sizeof(spi_rx));
        const uint32_t started_cycle = board_cycle_count();
        if (HAL_SPI_TransmitReceive_DMA(&hspi2, spi_tx, spi_rx, APP_SPI_LOOPBACK_BYTES) != HAL_OK) {
            ++metrics.spi_errors;
            continue;
        }
        if (xSemaphoreTake(spi_txrx_done, pdMS_TO_TICKS(100U)) != pdTRUE) {
            ++metrics.spi_errors;
            (void)HAL_SPI_Abort(&hspi2);
            continue;
        }
        metric_window_record(
            &metrics.spi_dma_us,
            board_cycles_to_us(board_cycle_count() - started_cycle));
        if (memcmp(spi_tx, spi_rx, sizeof(spi_tx)) != 0) {
            ++metrics.spi_errors;
        }
#endif
    }
}

static void i2c_task(void *argument)
{
    (void)argument;
    TickType_t last_wake = xTaskGetTickCount();
    for (;;) {
        vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(APP_I2C_PERIOD_MS));
        const uint32_t started_cycle = board_cycle_count();
        const HAL_StatusTypeDef status = HAL_I2C_IsDeviceReady(
            &hi2c1,
            (uint16_t)(APP_I2C_TARGET_ADDRESS << 1U),
            1U,
            10U);
        metric_window_record(
            &metrics.i2c_probe_us,
            board_cycles_to_us(board_cycle_count() - started_cycle));
        if (status != HAL_OK) {
            ++metrics.i2c_errors;
        }
    }
}

static void telemetry_task(void *argument)
{
    (void)argument;
    TickType_t last_wake = xTaskGetTickCount();
    uint32_t report_counter = 0U;
    char line[256];

    (void)uart_dma_write(
        "M,uptime_ms,jitter_p99_us,irq_p99_us,spi_p99_us,i2c_p99_us,free_heap,min_heap,button_drop,uart_err,spi_err,i2c_err\r\n");

    for (;;) {
        vTaskDelayUntil(&last_wake, pdMS_TO_TICKS(APP_TELEMETRY_PERIOD_MS));
        const uint32_t uptime_ms = (uint32_t)(xTaskGetTickCount() * portTICK_PERIOD_MS);
        const int length = snprintf(
            line,
            sizeof(line),
            "M,%lu,%lu,%lu,%lu,%lu,%lu,%lu,%lu,%lu,%lu,%lu\r\n",
            (unsigned long)uptime_ms,
            (unsigned long)snapshot_p99(&metrics.scheduler_jitter_us),
            (unsigned long)snapshot_p99(&metrics.interrupt_to_task_us),
            (unsigned long)snapshot_p99(&metrics.spi_dma_us),
            (unsigned long)snapshot_p99(&metrics.i2c_probe_us),
            (unsigned long)xPortGetFreeHeapSize(),
            (unsigned long)xPortGetMinimumEverFreeHeapSize(),
            (unsigned long)metrics.button_queue_drops,
            (unsigned long)metrics.uart_errors,
            (unsigned long)metrics.spi_errors,
            (unsigned long)metrics.i2c_errors);
        if ((length > 0) && ((size_t)length < sizeof(line))) {
            (void)uart_dma_write(line);
        }

        if (++report_counter >= 5U) {
            report_counter = 0U;
            emit_task_stats(uptime_ms);
        }
    }
}

static bool uart_dma_write(const char *text)
{
    const size_t length = strlen(text);
    if ((length == 0U) || (length > UINT16_MAX)) {
        return false;
    }
    if (HAL_UART_Transmit_DMA(&huart2, (uint8_t *)text, (uint16_t)length) != HAL_OK) {
        ++metrics.uart_errors;
        return false;
    }
    if (xSemaphoreTake(uart_tx_done, pdMS_TO_TICKS(100U)) != pdTRUE) {
        ++metrics.uart_errors;
        (void)HAL_UART_AbortTransmit(&huart2);
        return false;
    }
    return true;
}

static uint32_t snapshot_p99(const metric_window_t *window)
{
    metric_window_t local;
    metric_snapshot_t snapshot;
    taskENTER_CRITICAL();
    local = *window;
    taskEXIT_CRITICAL();
    return metric_window_snapshot(&local, &snapshot) ? snapshot.p99 : 0U;
}

static void emit_task_stats(uint32_t uptime_ms)
{
    TaskStatus_t status[10];
    uint32_t total_runtime = 0U;
    const UBaseType_t count = uxTaskGetSystemState(status, 10U, &total_runtime);
    char line[192];
    for (UBaseType_t index = 0U; index < count; ++index) {
        const int length = snprintf(
            line,
            sizeof(line),
            "T,%lu,%s,%lu,%lu,%lu,%u\r\n",
            (unsigned long)uptime_ms,
            status[index].pcTaskName,
            (unsigned long)status[index].ulRunTimeCounter,
            (unsigned long)status[index].usStackHighWaterMark,
            (unsigned long)status[index].uxCurrentPriority,
            (unsigned int)status[index].eCurrentState);
        if ((length > 0) && ((size_t)length < sizeof(line))) {
            (void)uart_dma_write(line);
        }
    }
}

void app_button_isr(uint32_t captured_cycle)
{
    static TickType_t last_tick;
    static bool has_last_tick;
    BaseType_t higher_priority_task_woken = pdFALSE;
    if (button_queue == NULL) {
        return;
    }
    const TickType_t now = xTaskGetTickCountFromISR();
    if (has_last_tick && ((now - last_tick) < pdMS_TO_TICKS(APP_BUTTON_DEBOUNCE_MS))) {
        return;
    }
    has_last_tick = true;
    last_tick = now;

    const button_event_t event = {.captured_cycle = captured_cycle};
    if (xQueueSendFromISR(button_queue, &event, &higher_priority_task_woken) != pdTRUE) {
        ++metrics.button_queue_drops;
    }
    portYIELD_FROM_ISR(higher_priority_task_woken);
}

void app_uart_tx_complete_isr(void)
{
    BaseType_t higher_priority_task_woken = pdFALSE;
    xSemaphoreGiveFromISR(uart_tx_done, &higher_priority_task_woken);
    portYIELD_FROM_ISR(higher_priority_task_woken);
}

void app_uart_error_isr(void)
{
    ++metrics.uart_errors;
    app_uart_tx_complete_isr();
}

void app_spi_txrx_complete_isr(void)
{
    BaseType_t higher_priority_task_woken = pdFALSE;
    xSemaphoreGiveFromISR(spi_txrx_done, &higher_priority_task_woken);
    portYIELD_FROM_ISR(higher_priority_task_woken);
}

void app_spi_error_isr(void)
{
    ++metrics.spi_errors;
    app_spi_txrx_complete_isr();
}
