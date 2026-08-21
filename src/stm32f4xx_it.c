#include "FreeRTOS.h"
#include "app.h"
#include "board.h"
#include "task.h"

extern void xPortSysTickHandler(void);
static volatile uint32_t button_irq_entry_cycle;

void NMI_Handler(void)
{
}

void HardFault_Handler(void)
{
    board_panic();
}

void MemManage_Handler(void)
{
    board_panic();
}

void BusFault_Handler(void)
{
    board_panic();
}

void UsageFault_Handler(void)
{
    board_panic();
}

void DebugMon_Handler(void)
{
}

void SysTick_Handler(void)
{
    HAL_IncTick();
    if (xTaskGetSchedulerState() != taskSCHEDULER_NOT_STARTED) {
        xPortSysTickHandler();
    }
}

void EXTI15_10_IRQHandler(void)
{
    button_irq_entry_cycle = board_cycle_count();
    HAL_GPIO_EXTI_IRQHandler(GPIO_PIN_13);
}

void DMA1_Stream3_IRQHandler(void)
{
    HAL_DMA_IRQHandler(&hdma_spi2_rx);
}

void DMA1_Stream4_IRQHandler(void)
{
    HAL_DMA_IRQHandler(&hdma_spi2_tx);
}

void DMA1_Stream6_IRQHandler(void)
{
    HAL_DMA_IRQHandler(&hdma_usart2_tx);
}

void HAL_GPIO_EXTI_Callback(uint16_t pin)
{
    if (pin == GPIO_PIN_13) {
        app_button_isr(button_irq_entry_cycle);
    }
}

void HAL_UART_TxCpltCallback(UART_HandleTypeDef *handle)
{
    if (handle->Instance == USART2) {
        app_uart_tx_complete_isr();
    }
}

void HAL_UART_ErrorCallback(UART_HandleTypeDef *handle)
{
    if (handle->Instance == USART2) {
        app_uart_error_isr();
    }
}

void HAL_SPI_TxRxCpltCallback(SPI_HandleTypeDef *handle)
{
    if (handle->Instance == SPI2) {
        app_spi_txrx_complete_isr();
    }
}

void HAL_SPI_ErrorCallback(SPI_HandleTypeDef *handle)
{
    if (handle->Instance == SPI2) {
        app_spi_error_isr();
    }
}
