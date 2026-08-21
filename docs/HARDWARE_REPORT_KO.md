# FreeRTOS 기반 STM32 성능 및 관측성 분석

## 증거 상태

이 문서는 실험 후 작성된 최종 결과보고서에서 복구한 자료다. 보고서에 남아 있던 condition별 중앙값과 stack 값은 보존했지만, 원본 UART telemetry와 Run 1~3 개별값은 삭제되어 독립적으로 재계산할 수 없다.

- 보고서 중앙값: 보존
- 원본 telemetry: 복구 불가
- Run별 분산: 복구 불가
- 실제 task runtime share: 복구 불가
- 자동 집계 코드: 이후 run을 위해 새로 추가

구조화된 값은 [`results/hardware-report-recovery`](../results/hardware-report-recovery)에 있으며, 삭제된 원본을 대신하는 자료로 해석하지 않는다.

## 1. 개요

NUCLEO-F446RE에서 동작하는 FreeRTOS firmware의 configured synthetic load를 0%에서 50%까지 높였을 때 task scheduling과 runtime stability가 어떻게 변하는지 관찰했다. 각 condition에서 60초 telemetry를 3회 수집했다고 최종 보고서에 기록돼 있으며, scheduler period error, ISR-to-task latency, SPI DMA completion path, heap·stack headroom, I/O error counter를 평가했다.

## 2. 보고된 실험 환경

| 항목 | 구성 |
|---|---|
| Target board | NUCLEO-F446RE |
| Firmware | FreeRTOS / C |
| Compiler | Arm GNU Toolchain |
| Build | CMake, Ninja, Release |
| SPI loopback | PB15(SPI2 MOSI) ↔ PB14(SPI2 MISO) |
| User button | B1, PC13 |
| UART | PA2/PA3, ST-LINK VCP, 115200 bps |
| Run duration | condition당 60초 |
| 반복 | condition당 3회 |
| Event injection | 약 5~40초 구간, 약 1초 간격의 수동 button 입력 30~35회 |

0%, 25%, 50%는 측정된 CPU utilization이 아니라 firmware에 설정한 synthetic busy-window target이다.

## 3. 가설

### H1: Scheduling과 실시간성

`cpu-load` task는 priority 1이고 periodic·event·SPI task는 각각 priority 5·4·3이므로 높은 priority task는 preemptive scheduling에 의해 우선 실행될 것으로 예상했다. 다만 ISR, DMA callback, telemetry task의 간섭 때문에 rolling p99 tail 값은 증가할 수 있다고 가정했다.

### H2: Memory와 자원 안정성

Task 생성 이후 heap이 지속적으로 감소하지 않고, 모든 application task의 minimum free stack이 0보다 크며, UART/SPI error와 queue drop이 발생하지 않을 것으로 예상했다.

## 4. 복구된 보고 중앙값

최종 보고서는 condition당 3개 run의 중앙값이라고 기록했다. 다만 각 run에서 rolling-p99 snapshot을 어떤 방식으로 하나의 대표값으로 축약했는지는 원본과 집계 code가 없어 확인할 수 없다.

| Configured load | Period error rolling p99 | ISR→Task rolling p99 | SPI start→task-resume rolling p99 |
|---:|---:|---:|---:|
| 0% | 18 us | 42 us | 91 us |
| 25% | 24 us | 53 us | 96 us |
| 50% | 37 us | 71 us | 104 us |

Metric 의미:

- Period error는 10ms periodic task의 연속 실행 간격과 기대 주기의 절대 차이다.
- Period error와 SPI 값은 최근 256개 sample의 rolling-window p99다.
- ISR→Task 값은 EXTI ISR 진입에서 event task가 queue item을 처리하기까지의 시간이다.
- Button sample이 약 30~35개이므로 nearest-rank p99는 사실상 maximum에 가깝다.
- SPI 값은 순수 DMA 전송시간이 아니라 DMA 시작부터 semaphore를 받은 task가 재개될 때까지의 end-to-end 시간이다.

### 4.1 변화율

0% 대비 50%의 보고 중앙값 변화:

- Period error rolling p99: 18 → 37 us, 약 105.6% 증가
- ISR-to-task rolling p99: 42 → 71 us, 약 69.0% 증가
- SPI start-to-task-resume rolling p99: 91 → 104 us, 약 14.3% 증가

37us는 10ms periodic period의 약 0.37%다. 관찰 범위에서 millisecond 단위의 급격한 악화는 보고되지 않았다.

## 5. Memory와 안정성

| Configured load | Free heap | Minimum-ever free heap | UART error | SPI error | Button drop |
|---:|---:|---:|---:|---:|---:|
| 0% | 42,800 B | 42,120 B | 0 | 0 | 0 |
| 25% | 42,800 B | 42,120 B | 0 | 0 | 0 |
| 50% | 42,800 B | 42,120 B | 0 | 0 | 0 |

FreeRTOS heap은 49,152B로 설정돼 있다. 보고된 minimum-ever free heap 42,120B는 peak heap usage 7,032B와 85.7%의 remaining headroom에 해당한다.

`button_drop == 0`은 debounce를 통과해 enqueue를 시도한 event의 queue failure가 없었다는 의미다. Accepted button event 자체의 counter가 firmware에 없으므로 정확히 30~35개가 처리됐는지는 복구 자료만으로 확인할 수 없다.

### 5.1 Load 50%에서 보고된 stack

`usStackHighWaterMark`는 최대 사용량이 아니라 실행 중 관찰된 **minimum free stack words**다. Cortex-M4F의 `StackType_t`는 4 bytes다.

| Task | 할당 | Minimum free | 계산된 peak usage | 할당 대비 peak usage |
|---|---:|---:|---:|---:|
| periodic | 256 words | 180 | 76 words / 304 B | 29.7% |
| event | 256 | 155 | 101 words / 404 B | 39.5% |
| spi-dma | 320 | 205 | 115 words / 460 B | 35.9% |
| i2c-probe | 256 | 160 | 96 words / 384 B | 37.5% |
| telemetry | 512 | 290 | 222 words / 888 B | 43.4% |
| cpu-load | 192 | 125 | 67 words / 268 B | 34.9% |

모든 task에 free stack이 남아 있었으며 가장 높은 계산 usage는 telemetry task의 43.4%였다.

## 6. 해석

보고된 중앙값은 configured load가 증가할수록 period error와 ISR-to-task tail 값이 증가하는 방향을 보인다. 동시에 UART/SPI error와 queue drop은 0이고 heap·stack headroom도 유지됐다. 따라서 이 결과는 현재 priority와 DMA-based I/O 구조가 보고된 60초 조건에서 기능적으로 안정적이었다는 설명과 일관된다.

하지만 원본 run이 없으므로 다음 주장은 할 수 없다.

- condition 간 차이의 통계적 유의성
- 3개 run의 분산과 outlier 유무
- 실제 `cpu-load` task가 사용한 CPU runtime 비율
- raw telemetry로부터의 독립적인 결과 재계산
- hard real-time deadline 또는 장시간 안정성 보장

I2C device 연결 여부와 `i2c_err` 결과도 최종 보고서에 남아 있지 않아 분석 대상에서 제외했다.

## 7. 새 자동 집계 경로

앞으로 raw telemetry를 아래 구조로 저장하면 `scripts/aggregate_hardware_runs.py`가 run별 대표값, min/max 분산, condition 중앙값, task runtime share를 자동 생성한다.

```text
results/hardware-raw/
  load-00/run-01/raw.csv
  load-00/run-02/raw.csv
  load-00/run-03/raw.csv
  load-25/run-01/raw.csv
  load-25/run-02/raw.csv
  load-25/run-03/raw.csv
  load-50/run-01/raw.csv
  load-50/run-02/raw.csv
  load-50/run-03/raw.csv
```

```bash
make aggregate-hardware \
  HARDWARE_INPUT=results/hardware-raw \
  HARDWARE_OUTPUT=results/hardware-analysis
```

출력은 `runs.csv`, `summary.csv`, `summary.json`, `REPORT.md`이며 raw source path와 reduction methodology를 함께 기록한다.

## 8. 결론

최종 보고서에 남은 중앙값은 portfolio에서 사용할 수 있지만 반드시 “보고서에서 복구된 중앙값이며 raw capture가 남아 있지 않다”는 provenance와 함께 제시해야 한다. 새 집계 pipeline은 이후 측정부터 독립 검증 가능한 evidence를 만들기 위한 장치이며, 삭제된 과거 분산이나 runtime share를 복원한 것으로 간주하지 않는다.
