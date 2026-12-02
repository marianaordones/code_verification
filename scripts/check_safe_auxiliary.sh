#!/usr/bin/env bash
# Standard-library Python only: no GPU environment or model download.
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
[[ $# -le 1 ]] || { echo 'Usage: bash scripts/check_safe_auxiliary.sh [DATA_DIRECTORY]' >&2; exit 2; }
"${PYTHON_BIN:-python3}" scripts/train_safe_auxiliary.py --check-only \
    --data "${1:-data/sft-multiedit-aux-v2}"
