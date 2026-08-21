cmake_minimum_required(VERSION 3.22)

project(stm32_freertos_observability C ASM)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
set(APP_CPU_LOAD_PERCENT 25 CACHE STRING "Synthetic low-priority CPU load from 0 to 90 percent")

set(MCU_FLAGS
  -mcpu=cortex-m4
  -mthumb
  -mfpu=fpv4-sp-d16
  -mfloat-abi=hard
)

include(FetchContent)

FetchContent_Declare(
  cmsis_core
  GIT_REPOSITORY https://github.com/ARM-software/CMSIS_5.git
  GIT_TAG 5.9.0
  GIT_SHALLOW TRUE
)
FetchContent_Declare(
  cmsis_device_f4
  GIT_REPOSITORY https://github.com/STMicroelectronics/cmsis_device_f4.git
  GIT_TAG v2.6.9
  GIT_SHALLOW TRUE
)
FetchContent_Declare(
  stm32f4_hal
  GIT_REPOSITORY https://github.com/STMicroelectronics/stm32f4xx_hal_driver.git
  GIT_TAG v1.8.5
  GIT_SHALLOW TRUE
)
FetchContent_Declare(
  freertos_kernel
  GIT_REPOSITORY https://github.com/FreeRTOS/FreeRTOS-Kernel.git
  GIT_TAG V11.3.0
  GIT_SHALLOW TRUE
)

FetchContent_MakeAvailable(cmsis_core cmsis_device_f4 stm32f4_hal)

add_library(freertos_config INTERFACE)
target_include_directories(freertos_config SYSTEM INTERFACE ${CMAKE_CURRENT_SOURCE_DIR}/include)
target_compile_definitions(freertos_config INTERFACE projCOVERAGE_TEST=0)
set(FREERTOS_PORT GCC_ARM_CM4F CACHE STRING "" FORCE)
set(FREERTOS_HEAP 4 CACHE STRING "" FORCE)
FetchContent_MakeAvailable(freertos_kernel)
target_compile_options(freertos_kernel PRIVATE ${MCU_FLAGS} -ffunction-sections -fdata-sections)
target_compile_options(freertos_kernel_port PRIVATE ${MCU_FLAGS} -ffunction-sections -fdata-sections)

set(HAL_SOURCE_DIR ${stm32f4_hal_SOURCE_DIR}/Src)
set(DEVICE_SOURCE_DIR ${cmsis_device_f4_SOURCE_DIR}/Source/Templates)

set(APP_SOURCES
  src/app.c
  src/board.c
  src/hooks.c
  src/main.c
  src/metrics.c
  src/stm32f4xx_hal_msp.c
  src/stm32f4xx_it.c
  src/syscalls.c
)

set(HAL_SOURCES
  ${HAL_SOURCE_DIR}/stm32f4xx_hal.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_cortex.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_dma.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_exti.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_flash.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_flash_ex.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_gpio.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_i2c.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_pwr.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_pwr_ex.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_rcc.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_rcc_ex.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_spi.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_tim.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_tim_ex.c
  ${HAL_SOURCE_DIR}/stm32f4xx_hal_uart.c
)

add_executable(${PROJECT_NAME}.elf
  ${APP_SOURCES}
  ${HAL_SOURCES}
  ${DEVICE_SOURCE_DIR}/system_stm32f4xx.c
  ${DEVICE_SOURCE_DIR}/gcc/startup_stm32f446xx.s
)

target_include_directories(${PROJECT_NAME}.elf PRIVATE
  include
  src
  ${stm32f4_hal_SOURCE_DIR}/Inc
  ${stm32f4_hal_SOURCE_DIR}/Inc/Legacy
  ${cmsis_device_f4_SOURCE_DIR}/Include
  ${cmsis_core_SOURCE_DIR}/CMSIS/Core/Include
)

target_compile_definitions(${PROJECT_NAME}.elf PRIVATE
  STM32F446xx
  USE_HAL_DRIVER
  APP_CPU_LOAD_PERCENT=${APP_CPU_LOAD_PERCENT}
)

target_compile_options(${PROJECT_NAME}.elf PRIVATE
  ${MCU_FLAGS}
  -ffunction-sections
  -fdata-sections
  -fno-common
  -Wall
  -Wextra
  -Wshadow
  -Wdouble-promotion
  $<$<CONFIG:Debug>:-Og;-g3>
  $<$<CONFIG:Release>:-O2;-g1>
)

target_link_options(${PROJECT_NAME}.elf PRIVATE
  ${MCU_FLAGS}
  -T${CMAKE_CURRENT_SOURCE_DIR}/cmake/stm32f446re.ld
  --specs=nano.specs
  --specs=nosys.specs
  -Wl,--gc-sections
  -Wl,-Map=${PROJECT_NAME}.map
  -Wl,--print-memory-usage
)

target_link_libraries(${PROJECT_NAME}.elf PRIVATE
  freertos_kernel
  freertos_kernel_port
  m
)

add_custom_command(TARGET ${PROJECT_NAME}.elf POST_BUILD
  COMMAND ${CMAKE_OBJCOPY} -O ihex $<TARGET_FILE:${PROJECT_NAME}.elf> ${PROJECT_NAME}.hex
  COMMAND ${CMAKE_OBJCOPY} -O binary $<TARGET_FILE:${PROJECT_NAME}.elf> ${PROJECT_NAME}.bin
  COMMAND ${CMAKE_SIZE} $<TARGET_FILE:${PROJECT_NAME}.elf>
  COMMENT "Generating HEX/BIN and reporting image size"
)
