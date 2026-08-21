# Hardware execution checklist

- [ ] NUCLEO-F446RE obtained and visually inspected
- [ ] USB cable supports data, not charge-only
- [ ] PB15 connected to PB14 while unpowered
- [ ] optional BME280 wired at 3.3 V and address `0x76`
- [ ] `make test` passes
- [ ] `make build` creates ELF/HEX/BIN
- [ ] `make flash` verifies and resets the target
- [ ] LED toggles at 500 ms cadence
- [ ] BOOT and telemetry rows appear at 115200 8-N-1
- [ ] raw 60-second log preserved
- [ ] at least 30 valid B1 presses captured
- [ ] analyzer produces metrics/tasks CSV and summary
- [ ] acceptance criteria checked before publishing measured numbers
