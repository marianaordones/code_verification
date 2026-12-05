#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mode="${1:-run}"
case "$mode" in run|smoke) ;; *) echo 'Use run or smoke' >&2; exit 2;; esac
inputs="${2:-data/solver-needs-ablation5}"
output="${3:-results/solver-needs-ablation5}"
[[ -f "$inputs/manifest.json" ]] || { echo "Copy the prepared data/solver-needs-ablation5 directory first." >&2; exit 2; }
mkdir -p logs
sbatch scripts/slurm/internals_ablation5.slurm "$mode" "$inputs" "$output"
