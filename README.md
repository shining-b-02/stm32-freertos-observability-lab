# STM32 FreeRTOS Observability Lab

NUCLEO-F446RE에서 scheduler jitter, interrupt-to-task latency, DMA completion latency, heap·stack 여유량, task별 runtime을 계측하는 FreeRTOS firmware 프로젝트입니다. 단순히 firmware가 실행되는 데서 끝내지 않고 timing과 resource usage를 UART telemetry로 수집하도록 설계했습니다.

> **보드 검증 상태: `실물 NUCLEO-F446RE에서 flash/run 측정 전`**
>
> ARM firmware cross-build와 host-side 테스트는 완료했습니다. Runtime latency는 실물 보드에서 UART 원본 로그를 수집한 뒤에만 hardware 측정값으로 기록합니다.

## 기술 질문

> CPU 부하, interrupt 전달, DMA traffic, peripheral activity가 Cortex-M4F의 FreeRTOS scheduling 결정성과 resource headroom에 어떤 영향을 주는가?

## Firmware 구성

- 내부 HSI + PLL을 사용한 STM32F446RE 180 MHz 동작
- 명시적인 priority를 가진 FreeRTOS preemptive task
- user button EXTI ISR → FreeRTOS queue → event task 경로
- ST-LINK virtual COM port로 전송하는 UART2 TX DMA
- data verification을 포함한 SPI2 full-duplex DMA loopback
- 주소 `0x76`의 선택형 BME280 I2C1 probe
- DMA completion용 binary semaphore
- `vTaskDelayUntil()` scheduling과 0–90% low-priority CPU 부하
- sub-tick latency 측정을 위한 DWT cycle counter
- FreeRTOS runtime statistics를 위한 TIM2 1 MHz counter
- stack high-water mark와 current/minimum heap telemetry

## 현재 검증 결과

2026-08-21에 macOS ARM64에서 host test와 ARM cross-build를 직접 실행했습니다.

| 검증 항목 | 결과 |
|---|---:|
| native C metrics test | 통과 |
| Python telemetry analyzer test | 2개 통과 |
| Cortex-M4F ELF/HEX/BIN build | 성공 |
| `.text` | 27,660 bytes |
| `.data` | 104 bytes |
| `.bss` | 58,048 bytes |
| linker 기준 FLASH 사용량 | 27,776 / 524,288 bytes (5.30%) |
| linker 기준 RAM 사용량 | 58,144 / 131,072 bytes (44.36%) |
| GitHub Actions | 성공 |

빌드 증거와 SHA-256은 [`results/build-evidence-macos-arm64-2026-08-21.json`](results/build-evidence-macos-arm64-2026-08-21.json), 설계·자원·남은 runtime 검증 분석은 [`docs/ANALYSIS_REPORT_KO.md`](docs/ANALYSIS_REPORT_KO.md)에 있습니다.

| 실물 보드 증거 | 상태 |
|---|---|
| ST-LINK flash verification | 보드 연결 후 수행 |
| 60초 UART telemetry capture | 보드 연결 후 수행 |
| button ISR latency 30회 이상 | 보드 연결 후 수행 |
| SPI DMA loopback error-free run | 보드와 jumper 연결 후 수행 |
| I2C ACK measurement | 보드와 BME280 연결 후 수행 |

`tests/telemetry_sample.csv`는 analyzer regression을 위한 입력 fixture이며 hardware 출력으로 사용하지 않습니다.

## 필요한 hardware

필수:

- NUCLEO-F446RE
- 보드 revision에 맞는 USB cable
- PB15(SPI2 MOSI)와 PB14(SPI2 MISO)를 연결할 jumper wire 1개

I2C ACK 측정 시 선택 사항:

- 주소 `0x76`으로 설정한 BME280 breakout

연결 전 [docs/PINOUT.md](docs/PINOUT.md)를 확인해야 합니다.

## Build와 host 검증

필요 도구는 CMake, Ninja, `arm-none-eabi-gcc`입니다.

```bash
make test
make build
make build-evidence
```

macOS에서는 Newlib을 포함한 Arm GNU Toolchain이 필요합니다. Toolchain이 `PATH`에 없다면 설치 root를 지정합니다.

```bash
ARM_GCC_ROOT=/path/to/arm-gnu-toolchain make build
```

CMake가 다음 dependency를 고정된 revision으로 가져옵니다.

- CMSIS 5.9.0
- CMSIS Device F4 v2.6.9
- STM32F4 HAL v1.8.5
- FreeRTOS Kernel V11.3.0, `GCC_ARM_CM4F`, `heap_4`

CPU 부하는 configure 시점에 바꿀 수 있습니다.

```bash
cmake -S . -B build-load50 -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE=cmake/arm-none-eabi-gcc.cmake \
  -DCMAKE_BUILD_TYPE=Release \
  -DAPP_CPU_LOAD_PERCENT=50
cmake --build build-load50
```

## Flash와 UART capture

아래 명령은 연결된 실물 보드가 필요합니다.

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

Linux에서는 virtual COM port가 일반적으로 `/dev/ttyACM0`으로 나타납니다.

## Telemetry format

Metric row는 1초마다 출력됩니다.

```text
M,uptime_ms,jitter_p99_us,irq_p99_us,spi_p99_us,i2c_p99_us,free_heap,min_heap,button_drop,uart_err,spi_err,i2c_err
```

Task row는 5초마다 출력됩니다.

```text
T,uptime_ms,task_name,runtime_us,stack_min_words,priority,state
```

Analyzer는 정규화된 CSV, `summary.json`, `SUMMARY.md`를 생성합니다.

## 실험 matrix

CPU 부하 0%, 25%, 50%에서 동일한 60초 절차를 수행합니다.

1. user button을 30회 이상 누릅니다.
2. PB15–PB14 SPI loopback wire를 계속 연결합니다.
3. BME280 사용 여부와 배선을 모든 condition에서 동일하게 유지합니다.
4. 분석 전에 raw UART 출력부터 보존합니다.
5. p99 scheduler jitter, p99 ISR-to-task latency, DMA latency, stack, heap, error counter를 비교합니다.

전체 acceptance criteria와 validity threat는 [docs/MEASUREMENT_PLAN.md](docs/MEASUREMENT_PLAN.md)에 정의했습니다.

## License

프로젝트에서 작성한 code와 문서는 MIT License를 따릅니다. CMake로 가져오는 CMSIS, STM32 HAL, FreeRTOS는 각 upstream license를 유지합니다.
