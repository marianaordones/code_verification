#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
qos=low
if [[ "${1:-}" == --qos ]]; then qos="${2:?}"; shift 2; fi
case "$qos" in high|low) ;; *) exit 2 ;; esac
mkdir -p logs
sbatch --partition=new_p_general --qos="$qos" scripts/slurm/internals_case_selection.slurm "$@"
