#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
"${PYTHON_BIN:-python3}" scripts/remap_sequenced_feedback.py "$@"
