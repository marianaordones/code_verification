#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
mode="${1:-smoke}"
[[ $# == 0 ]] || shift
case "$mode" in
    smoke) options=(--smoke); duration="${SFT_TIME:-04:00:00}" ;;
    train) options=(); duration="${SFT_TIME:-3-00:00:00}" ;;
    *) echo 'Usage: bash scripts/submit_safe_auxiliary_sft.sh smoke|train --data PATH --output PATH' >&2; exit 2 ;;
esac
mkdir -p logs
"${PYTHON_BIN:-python3}" scripts/train_safe_auxiliary.py --check-only "$@"
sbatch --partition=high_performance --qos=high --gres="gpu:${SFT_GPU_TYPE:-A100}:1" \
    --time="$duration" scripts/slurm/safe_auxiliary_sft.slurm "${options[@]}" "$@"
