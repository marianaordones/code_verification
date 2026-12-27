#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
qos="${ANALYSIS_QOS:-low}"
if [[ "${1:-}" == --qos ]]; then qos="${2:?}"; shift 2; fi
case "$qos" in high|low) ;; *) echo 'Choose high or low' >&2; exit 2 ;; esac
mkdir -p logs
if [[ $# -eq 0 ]]; then
    set -- --studies results/solver-needs-feedback-ladder462 results/solver-needs-feedback-ladder462-seed20270115
fi
sbatch --partition=high_performance --qos="$qos" scripts/slurm/feedback_ladder_analysis.slurm "$@"
