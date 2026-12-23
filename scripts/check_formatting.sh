#!/usr/bin/env bash
# Fails if any Python, Markdown, JSON or YAML file is not formatted.
# Fix with: dprint fmt
set -euo pipefail
cd "$(dirname "$0")/.."
PATH="$PWD/.venv/bin:$PATH"
dprint check
