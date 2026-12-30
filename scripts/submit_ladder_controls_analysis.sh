#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
qos=low
if [[ "${1:-}" == --qos ]]; then qos="${2:?}"; shift 2; fi
case "$qos" in high|low) ;; *) echo 'Choose high or low' >&2; exit 2 ;; esac
if [[ $# -eq 0 ]]; then
    set -- --studies results/solver-needs-ladder-controls462 results/solver-needs-ladder-prose462 \
        --output analysis/ladder-controls
fi
mkdir -p logs
sbatch --partition=high_performance --qos="$qos" --job-name=ladder-controls-analysis \
    scripts/slurm/feedback_ladder_analysis.slurm "$@"
