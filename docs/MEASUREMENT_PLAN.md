# Measurement plan

## Hypotheses

- H1: increasing low-priority CPU load from 0% to 50% increases task runtime consumption but does not materially change the 10 ms high-priority periodic task's median schedule.
- H2: p99 scheduler jitter and ISR-to-task latency increase under load because critical sections, DMA callbacks, and same-priority telemetry/load tasks introduce interference.
- H3: UART/SPI DMA keeps CPU runtime lower than polling transfers while preserving error-free operation.
- H4: stack high-water marks and minimum-ever heap stay stable after the initial task creation phase.

## Controlled variables

- same physical NUCLEO-F446RE and USB port
- 180 MHz clock configuration
- same firmware commit and dependency revisions
- 1 kHz FreeRTOS tick
- task priorities and stack sizes
- SPI payload/period and I2C target
- 60-second capture duration
- at least 30 deliberate button presses per condition

## Independent variable

Build `APP_CPU_LOAD_PERCENT` as 0, 25, and 50.

## Dependent variables

- scheduler jitter p99 in microseconds
- EXTI ISR-to-event-task p99 in microseconds
- SPI DMA completion p99 in microseconds
- I2C probe p99 in microseconds
- FreeRTOS task runtime counters
- task stack high-water marks in words
- current and minimum-ever free heap in bytes
- queue drops and peripheral error counters

## Acceptance criteria for a valid hardware run

- firmware emits the `BOOT` row after reset;
- at least 55 one-second metric rows exist in a 60-second capture;
- `uart_err == 0`;
- `spi_err == 0` with PB15 connected to PB14;
- `button_drop == 0` after at least 30 button presses;
- every application task reports a nonzero stack high-water mark;
- minimum-ever heap remains constant after warm-up;
- I2C result is interpreted only when the target breakout is attached and ACKs at `0x76`.

## Procedure

For each CPU load condition:

1. build a clean image and record the ELF SHA-256;
2. flash with verify and reset;
3. start a 60-second raw UART capture;
4. press B1 at least 30 times, spaced beyond the 50 ms debounce window;
5. preserve the raw log;
6. run `analyze_telemetry.py`;
7. reject the run if an acceptance criterion fails;
8. compare the three accepted summaries without deleting unexpected results.

## Evidence retention and reduction

Store every accepted raw capture before analysis:

```text
results/hardware-raw/load-NN/run-NN/raw.csv
```

The matrix analyzer applies one fixed reduction policy:

- discard metric snapshots before 5,000 ms uptime;
- use the maximum rolling-p99 snapshot after warm-up as each run's tail value;
- report the median of run-level values for each load condition;
- report run-level minimum and maximum as dispersion;
- compute task runtime share from the first and last cumulative runtime counter
  for each task, divided by the total counter delta;
- preserve `runs.csv`, `summary.csv`, `summary.json`, and `REPORT.md` together
  with the raw captures.

```bash
make aggregate-hardware \
  HARDWARE_INPUT=results/hardware-raw \
  HARDWARE_OUTPUT=results/hardware-analysis
```

Condition medians alone cannot reconstruct per-run values, dispersion, or runtime
share. If a raw capture is lost, mark those fields unavailable rather than
generating replacement samples.

## Validity threats

- DWT `CYCCNT` wraps approximately every 23.9 seconds at 180 MHz, but unsigned subtraction remains valid for the measured sub-second intervals.
- DWT behavior while halted by a debugger can invalidate timing, so captures must run without breakpoints.
- UART output itself consumes DMA and interrupt resources; it is part of the observed system load.
- manual button presses are not precisely periodic. They measure delivery latency, not interrupt arrival distribution.
- the BME280 probe uses a blocking HAL transaction and is deliberately separated from DMA measurements.
