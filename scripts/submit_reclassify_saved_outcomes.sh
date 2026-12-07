#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
mkdir -p logs
sbatch --partition="${REPORT_PARTITION:-high_performance}" --qos="${REPORT_QOS:-high}" \
    scripts/slurm/reclassify_saved_outcomes.slurm "$@"
