#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
inputs="data/solver-needs-sequenced-feedback462-donors2"
output="results/solver-needs-sequenced-feedback462-seed20261209-donors2"
for arm in wrong_same wrong_different; do
    bash scripts/submit_sequenced_feedback.sh --inputs "$inputs" --output "$output" --arm "$arm"
done
