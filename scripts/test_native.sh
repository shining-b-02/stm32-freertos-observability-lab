#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd "$(dirname "$0")/.." && pwd)
build_dir="$project_dir/build-native"
mkdir -p "$build_dir"

cc \
  -std=c11 \
  -Wall -Wextra -Werror -Wshadow \
  -I"$project_dir/include" \
  "$project_dir/src/metrics.c" \
  "$project_dir/tests/native/test_metrics.c" \
  -o "$build_dir/test_metrics"

"$build_dir/test_metrics"
printf 'native metrics tests: PASS\n'
