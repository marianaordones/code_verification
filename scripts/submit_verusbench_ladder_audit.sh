#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
qos=low
if [[ "${1:-}" == --qos ]]; then qos="${2:?}"; shift 2; fi
case "$qos" in high|low) ;; *) echo 'Choose high or low' >&2; exit 2 ;; esac
mkdir -p logs
sbatch --partition=high_performance --qos="$qos" scripts/slurm/verusbench_ladder_audit.slurm "$@"
