HARDWARE_INPUT ?= results/hardware-raw
HARDWARE_OUTPUT ?= results/hardware-analysis

.PHONY: test build build-evidence flash analyze aggregate-hardware clean

test:
	./scripts/test_native.sh
	python3 -m unittest discover -s tests -p 'test_*.py' -v

build:
	./scripts/build.sh

build-evidence: build
	python3 scripts/collect_build_evidence.py \
		--elf build/stm32_freertos_observability.elf \
		--hex build/stm32_freertos_observability.hex \
		--bin build/stm32_freertos_observability.bin

flash:
	./scripts/flash.sh

analyze:
	python3 scripts/analyze_telemetry.py --input results/capture.csv --output results/report

aggregate-hardware:
	python3 scripts/aggregate_hardware_runs.py \
		--input $(HARDWARE_INPUT) \
		--output $(HARDWARE_OUTPUT) \
		--warmup-ms 5000

clean:
	cmake -E remove_directory build
	cmake -E remove_directory build-native
