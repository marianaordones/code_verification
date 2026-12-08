#!/usr/bin/env bash
# CPU-only preparation from existing saved inputs; no model, tokenizer or solver.
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
"${PYTHON_BIN:-python3}" scripts/category_wrong_controls.py prepare "$@"
