#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
"${PYTHON_BIN:-python3}" -m feedback_controls.study report "$@"
