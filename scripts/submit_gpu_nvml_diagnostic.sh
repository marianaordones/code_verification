#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
gpu="${1:-A100}"
case "$gpu" in A100|L40S) ;; *) echo 'Usage: bash scripts/submit_gpu_nvml_diagnostic.sh A100|L40S' >&2; exit 2 ;; esac
mkdir -p logs
sbatch --partition=high_performance --qos=high --gres="gpu:$gpu:1" \
    --mem=4G --time=00:10:00 scripts/slurm/diagnose_gpu_nvml.slurm
