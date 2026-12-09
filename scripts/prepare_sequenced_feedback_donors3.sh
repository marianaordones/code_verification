#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
"${PYTHON_BIN:-python3}" scripts/remap_sequenced_feedback.py \
    --source data/solver-needs-sequenced-feedback462 \
    --exclude-inputs data/solver-needs-sequenced-feedback462-donors2 \
    --output data/solver-needs-sequenced-feedback462-donors3 \
    --donor-seed 20261211
