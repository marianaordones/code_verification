#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
qos=low
partition=new_p_general
while [[ $# -gt 0 ]]; do
 case "$1" in
 --qos) qos="${2:?}"; shift 2 ;;
 --partition) partition="${2:?}"; shift 2 ;;
 *) break ;;
 esac
done
case "$qos" in high|low) ;; *) exit 2 ;; esac
case "$partition" in new_p_general|high_performance) ;; *) exit 2 ;; esac
mkdir -p logs
sbatch --partition="$partition" --qos="$qos" scripts/slurm/verusbench_parser_probe.slurm "$@"
