#!/usr/bin/env bash
set -euo pipefail

shopt -s nullglob
files=(tests/integration/test_*.py)
if [ ${#files[@]} -eq 0 ]; then
  echo "No integration test files found in tests/integration; skipping."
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

"${pytest_cmd[@]}" -q tests/integration
