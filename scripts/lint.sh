#!/usr/bin/env bash
# Lints the Python code with Ruff. Many findings can be fixed with:
# ruff check --fix
set -euo pipefail
cd "$(dirname "$0")/.."
PATH="$PWD/.venv/bin:$PATH"
ruff check .
