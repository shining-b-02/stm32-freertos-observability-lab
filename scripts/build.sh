#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd "$(dirname "$0")/.." && pwd)
build_dir="${1:-$project_dir/build}"

cmake \
  -S "$project_dir" \
  -B "$build_dir" \
  -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE="$project_dir/cmake/arm-none-eabi-gcc.cmake" \
  -DCMAKE_BUILD_TYPE=Release
cmake --build "$build_dir"

printf 'Firmware artifacts:\n'
printf '  %s\n' \
  "$build_dir/stm32_freertos_observability.elf" \
  "$build_dir/stm32_freertos_observability.hex" \
  "$build_dir/stm32_freertos_observability.bin"
