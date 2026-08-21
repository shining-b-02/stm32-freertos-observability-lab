.PHONY: test build flash analyze clean

test:
	./scripts/test_native.sh
	python3 -m unittest discover -s tests -p 'test_*.py' -v

build:
	./scripts/build.sh

flash:
	./scripts/flash.sh

analyze:
	python3 scripts/analyze_telemetry.py --input results/capture.csv --output results/report

clean:
	cmake -E remove_directory build
	cmake -E remove_directory build-native
