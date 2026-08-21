# STM32 FreeRTOS Observability Lab 분석 리포트

## 1. 프로젝트 목표

이 firmware는 STM32F446RE에서 interrupt, DMA, UART, SPI, I2C, FreeRTOS task·queue·semaphore를 하나의 관찰 가능한 실행 경로로 결합한다. 핵심 목표는 기능 동작 여부뿐 아니라 scheduler jitter, ISR-to-task 전달 시간, DMA 완료 시간, task runtime, stack·heap headroom을 동일 telemetry schema로 수집하는 것이다.

## 2. 검증 환경

| 항목 | 값 |
|---|---|
| 실행일 | 2026-08-21 |
| 개발 host | macOS 26.5.2 (25F84), arm64 |
| Python | 3.14.0 |
| CMake | 4.4.2 |
| Ninja | 1.13.2 |
| ARM compiler | arm-none-eabi-gcc 16.2.0 |
| target | STM32F446RE, Cortex-M4F, 180 MHz |

Host test와 cross-compiled artifact는 원본 evidence로 보존돼 있다. 실물 NUCLEO-F446RE runtime은 최종 결과보고서의 condition별 중앙값만 복구됐으며, 원본 UART telemetry와 run별 값은 삭제돼 독립 재계산이 불가능하다. 복구 범위와 결과는 [HARDWARE_REPORT_KO.md](HARDWARE_REPORT_KO.md)에 분리했다.

## 3. 실제 실행 결과

### 3.1 Host test

`make test`를 실행해 다음을 확인했다.

- `src/metrics.c` native C test: PASS
- telemetry parser의 정상 입력 분석: PASS
- metric row가 없는 log 거부: PASS
- CSV, JSON, Markdown artifact 생성: PASS

Python unittest는 2개 모두 통과했고 내부 실행 시간은 0.002초였다. native binary compile·실행을 포함한 전체 `make test` wall time은 1.30초였다.

### 3.2 Cortex-M4F cross-build

`make build`로 ELF, Intel HEX, raw BIN을 생성했다. dependency cache가 준비된 상태의 configure·incremental build wall time은 1.57초였다.

| 영역 | 사용량 | target 용량 | 비율 |
|---|---:|---:|---:|
| FLASH | 27,776 bytes | 524,288 bytes | 5.30% |
| RAM | 58,144 bytes | 131,072 bytes | 44.36% |

GNU size 기준 section은 다음과 같다.

| Section | 크기 |
|---|---:|
| `.text` | 27,660 bytes |
| `.data` | 104 bytes |
| `.bss` | 58,048 bytes |
| 합계(dec) | 85,812 bytes |

Artifact 식별값:

| 파일 | 파일 크기 | SHA-256 |
|---|---:|---|
| ELF | 173,732 bytes | `b2405b42111852b0467ca7c0d1c81e73efd4f91ab3da46db31450c06294aeb2c` |
| HEX | 78,173 bytes | `b77a157bb1cefb96ea2f5313209331b3121c95a69f98ea7ce36ac42a2ebaf63b` |
| BIN | 27,776 bytes | `2e545e843eb22c29fd1422bca089bdab77e94ed0d5a89e9544af3ba81c3ba5c2` |

기계 판독 가능한 원본은 `results/build-evidence-macos-arm64-2026-08-21.json`에 보존했다.

### 3.3 CI

GitHub Actions run `32465791909`는 Ubuntu 24.04에서 host test를 수행하고 CPU load 0%, 25%, 50% matrix로 firmware를 cross-build해 모두 성공했다. 로컬 macOS build와 Linux CI가 같은 source에서 artifact를 생성한다는 점까지 확인됐다.

### 3.4 복구된 hardware 보고 중앙값

최종 보고서에는 configured synthetic load 0%, 25%, 50%에서 condition당 3회의 60초 run을 수행했다고 기록돼 있다. 보고 중앙값은 다음과 같다.

| 설정 부하 | Period error rolling p99 | ISR→Task rolling p99 | SPI start→task-resume rolling p99 |
|---:|---:|---:|---:|
| 0% | 18 us | 42 us | 91 us |
| 25% | 24 us | 53 us | 96 us |
| 50% | 37 us | 71 us | 104 us |

Free heap 42,800B, minimum-ever free heap 42,120B, UART/SPI error 0, button queue drop 0도 모든 condition에서 동일하게 보고됐다. 이 값은 `results/hardware-report-recovery`에 구조화했지만 raw data가 없으므로 run별 분산과 실제 task runtime share는 복원하지 않았다.

## 4. Firmware 구조 분석

### Interrupt 경로

User button EXTI ISR은 event를 queue에 넣고 더 높은 priority task가 깨어나면 ISR 종료 시 context switch를 요청한다. DWT cycle counter로 ISR timestamp와 task 수신 timestamp 차이를 계산하므로 FreeRTOS tick보다 짧은 전달 시간도 기록할 수 있다.

### DMA 경로

UART2 TX와 SPI2 full-duplex는 DMA completion callback에서 semaphore를 제공한다. Task는 polling하지 않고 block 상태로 대기하므로 CPU runtime과 completion latency를 분리해 관찰할 수 있다. SPI loopback payload를 비교해 timing 값과 data correctness를 동시에 검증한다.

### Scheduling과 resource 관찰

Periodic task는 `vTaskDelayUntil()`을 사용해 drift를 줄이고, low-priority synthetic load는 0–90% 범위에서 interference를 만든다. TIM2 runtime counter, stack high-water mark, current/minimum heap을 함께 전송해 latency 변화가 CPU 점유나 resource 고갈에서 발생했는지 추적할 수 있다.

## 5. 실물 보드 acceptance criteria

Runtime 측정은 다음 조건을 모두 만족한 capture만 채택한다.

1. reset 직후 올바른 `BOOT` row가 있어야 한다.
2. 60초 capture에 metric row가 55개 이상 있어야 한다.
3. button을 30회 이상 누른 뒤 `button_drop == 0`이어야 한다.
4. PB15–PB14 loopback 상태에서 `spi_err == 0`이어야 한다.
5. `uart_err == 0`이어야 한다.
6. 모든 application task의 stack high-water mark가 0보다 커야 한다.
7. warm-up 이후 minimum heap이 안정적이어야 한다.
8. I2C latency는 BME280이 실제로 ACK한 run에서만 해석한다.

## 6. 결론

Firmware source, native metrics logic, telemetry parser, Cortex-M4F build, artifact provenance, 세 가지 CPU load의 CI build는 재실행 가능한 evidence로 검증됐다. Hardware 결과는 최종 보고 중앙값까지만 복구됐고 raw capture는 남아 있지 않다. 새 `aggregate_hardware_runs.py`는 이후 raw run에서 분산과 runtime share를 자동 생성하지만 과거 data를 복원한 것으로 간주하지 않는다.
