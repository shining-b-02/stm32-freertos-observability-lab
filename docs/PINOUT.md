# NUCLEO-F446RE wiring

Disconnect USB power before changing jumper wiring.

## On-board signals

| Function | MCU pin | Board use |
|---|---|---|
| status LED LD2 | PA5 | toggled every 500 ms |
| user button B1 | PC13 | rising-edge EXTI input |
| UART2 TX/RX | PA2 / PA3 | ST-LINK virtual COM port |

## SPI2 DMA loopback

Connect exactly one jumper:

```text
PB15 (SPI2 MOSI) ───── PB14 (SPI2 MISO)
PB13 (SPI2 SCK) is driven but needs no external connection for internal loopback data.
```

The firmware sends a 64-byte deterministic pattern every 250 ms, waits on a DMA-completion semaphore, verifies all received bytes, and increments `spi_err` on timeout or mismatch.

## Optional BME280 on I2C1

| NUCLEO-F446RE | BME280 breakout |
|---|---|
| 3V3 | VIN/3V3 |
| GND | GND |
| PB8 (I2C1 SCL) | SCL |
| PB9 (I2C1 SDA) | SDA |

Use a 3.3 V-compatible breakout with pull-up resistors. The firmware probes address `0x76`. If the module is absent or configured as `0x77`, `i2c_err` will intentionally increase.

## Interrupt priority rule

EXTI and DMA interrupts use NVIC priority 6. `configLIBRARY_MAX_SYSCALL_INTERRUPT_PRIORITY` is 5, so these ISRs are allowed to call FreeRTOS `...FromISR()` APIs while remaining below the forbidden high-priority range.
