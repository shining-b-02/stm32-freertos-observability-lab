#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd "$(dirname "$0")/.." && pwd)
binary="${1:-$project_dir/build/stm32_freertos_observability.bin}"

if [[ ! -f "$binary" ]]; then
  printf 'Binary not found: %s\n' "$binary" >&2
  printf 'Run scripts/build.sh first.\n' >&2
  exit 2
fi

if command -v STM32_Programmer_CLI >/dev/null 2>&1; then
  exec STM32_Programmer_CLI -c port=SWD -w "$binary" 0x08000000 -v -rst
fi
if command -v st-flash >/dev/null 2>&1; then
  exec st-flash --reset write "$binary" 0x08000000
fi

printf 'Install STM32CubeProgrammer or stlink before flashing.\n' >&2
exit 1
