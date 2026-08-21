.PHONY: test build build-evidence flash analyze clean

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

clean:
	cmake -E remove_directory build
	cmake -E remove_directory build-native
