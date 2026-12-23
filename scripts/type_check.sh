#!/usr/bin/env bash
# Type checks the Python code with mypy (settings in pyproject.toml).
set -euo pipefail
cd "$(dirname "$0")/.."
PATH="$PWD/.venv/bin:$PATH"
mypy
