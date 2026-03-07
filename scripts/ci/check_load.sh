#!/usr/bin/env bash
set -euo pipefail

shopt -s nullglob
files=(tests/load/test_*.py)
if [ ${#files[@]} -eq 0 ]; then
  echo "No load test files found in tests/load; skipping."
  exit 0
fi

pytest_cmd=()
if command -v pytest >/dev/null 2>&1; then
  pytest_cmd=(pytest)
elif command -v python >/dev/null 2>&1; then
  pytest_cmd=(python -m pytest)
elif command -v python3 >/dev/null 2>&1; then
  pytest_cmd=(python3 -m pytest)
else
  echo "pytest command not found, and python/python3 fallback is unavailable." >&2
  exit 1
fi

metrics_path="${VOICEFORGE_LOAD_METRICS_PATH:-artifacts/load-smoke-metrics.json}"
export VOICEFORGE_LOAD_METRICS_PATH="$metrics_path"
mkdir -p "$(dirname "$metrics_path")"

"${pytest_cmd[@]}" -q -s tests/load

if [ -f "$metrics_path" ]; then
  echo "Load metrics written to $metrics_path"
else
  echo "Expected load metrics file was not created: $metrics_path" >&2
  exit 1
fi
