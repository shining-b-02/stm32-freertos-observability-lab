# STM32 FreeRTOS Observability Lab

Instrumented firmware for the NUCLEO-F446RE that measures scheduler jitter, interrupt-to-task latency, DMA completion latency, heap/stack headroom, and per-task runtime instead of stopping at “the firmware ran.”

> **Hardware status: `UNVERIFIED_ON_HARDWARE`**
> Cross-compilation and host-side tests are automated. Flash/run numbers will only be added after they are captured from a physical NUCLEO-F446RE.

## Engineering question

> How do synthetic CPU load, interrupt delivery, DMA traffic, and peripheral activity affect deterministic FreeRTOS scheduling and resource headroom on a Cortex-M4F MCU?

## What the firmware exercises

- STM32F446RE at 180 MHz using the internal HSI + PLL
- FreeRTOS preemptive tasks with explicit priorities
- user-button EXTI ISR → FreeRTOS queue → event task
- UART2 TX through DMA to the ST-LINK virtual COM port
- SPI2 full-duplex DMA loopback with data verification
- I2C1 target probe for an optional BME280 at address `0x76`
- binary semaphores for DMA completion
- `vTaskDelayUntil()` scheduling and synthetic 0–90% low-priority CPU load
- DWT cycle counter for sub-tick latency measurement
- TIM2 1 MHz counter for FreeRTOS runtime statistics
- stack high-water marks and current/minimum heap telemetry

## Repository evidence status

| Evidence | Status |
|---|---|
| Native metrics unit test | automated |
| ARM Cortex-M4F ELF/HEX/BIN build | automated |
| GitHub Actions regression build | automated |
| ST-LINK flash verification | pending physical board |
| 60-second UART telemetry capture | pending physical board |
| button ISR latency samples | pending physical board |
| SPI DMA loopback error-free run | pending physical board + jumper |
| I2C ACK measurement | pending physical board + BME280 |

No sample telemetry in `tests/` is presented as hardware output.

## Hardware

Required:

- NUCLEO-F446RE
- USB cable matching the board revision
- one jumper wire from PB15 (SPI2 MOSI) to PB14 (SPI2 MISO)

Optional for I2C ACK measurements:

- BME280 breakout configured for address `0x76`

See [docs/PINOUT.md](docs/PINOUT.md) before connecting anything.

## Build

Requirements: CMake, Ninja, and `arm-none-eabi-gcc`.

```bash
make test
make build
```

On macOS, use an Arm GNU Toolchain distribution that includes Newlib. If it is
not on `PATH`, point CMake at its installation root:

```bash
ARM_GCC_ROOT=/path/to/arm-gnu-toolchain make build
```

Dependencies are pinned and fetched by CMake:

- CMSIS 5.9.0
- CMSIS Device F4 v2.6.9
- STM32F4 HAL v1.8.5
- FreeRTOS Kernel V11.3.0 using `GCC_ARM_CM4F` and heap_4

Change the synthetic CPU load at configure time:

```bash
cmake -S . -B build-load50 -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE=cmake/arm-none-eabi-gcc.cmake \
  -DCMAKE_BUILD_TYPE=Release \
  -DAPP_CPU_LOAD_PERCENT=50
cmake --build build-load50
```

## Flash and capture

The following operations require a connected board.

```bash
make flash
python3 scripts/capture_serial.py \
  --device /dev/cu.usbmodemXXXX \
  --output results/capture.csv \
  --duration 60
python3 scripts/analyze_telemetry.py \
  --input results/capture.csv \
  --output results/report
```

Linux typically exposes the virtual COM port as `/dev/ttyACM0`.

## Telemetry

Metric rows are emitted once per second:

```text
M,uptime_ms,jitter_p99_us,irq_p99_us,spi_p99_us,i2c_p99_us,free_heap,min_heap,button_drop,uart_err,spi_err,i2c_err
```

Task rows are emitted every five seconds:

```text
T,uptime_ms,task_name,runtime_us,stack_min_words,priority,state
```

The analysis script preserves normalized CSV and produces `summary.json` and `SUMMARY.md`.

## Experiment matrix

Run the same 60-second procedure at CPU load 0%, 25%, and 50%. During each run:

1. press the user button at least 30 times;
2. keep the PB15–PB14 SPI loopback wire connected;
3. keep the optional BME280 configuration constant;
4. save raw UART output before analysis;
5. compare p99 scheduler jitter, p99 ISR-to-task latency, DMA latency, stack, heap, and errors.

The full acceptance criteria and validity threats are in [docs/MEASUREMENT_PLAN.md](docs/MEASUREMENT_PLAN.md).

## License

Project-authored code and documentation are MIT licensed. Fetched CMSIS, STM32 HAL, and FreeRTOS dependencies retain their upstream licenses.
