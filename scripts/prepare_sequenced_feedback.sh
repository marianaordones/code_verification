#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
# CPU-only extraction of saved packets. No inference, solver, downloads or venv.
"${PYTHON_BIN:-python3}" scripts/sequenced_feedback_study.py prepare "$@"
