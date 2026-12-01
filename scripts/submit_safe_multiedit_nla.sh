#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
source_study="results/safe-multiedit-eval-v1/solver-needs"
output="results/safe-multiedit-nla-settings-v1"
adapter="results/safe-multiedit-sft-v1/adapter"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --source) source_study="${2:?source required}"; shift 2 ;;
        --adapter) adapter="${2:?adapter required}"; shift 2 ;;
        --output) output="${2:?output required}"; shift 2 ;;
        -h|--help) echo 'Usage: bash scripts/submit_safe_multiedit_nla.sh [--source OLD_MULTIEDIT_STUDY] [--adapter PATH] [--output NEW_STUDY]'; exit 0 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done
[[ -s "$source_study/manifest.json" && -d "$source_study/inputs" ]] || { echo "Missing frozen multi-edit study: $source_study" >&2; exit 2; }
for name in adapter_config.json adapter_model.safetensors; do
    [[ -s "$adapter/$name" ]] || { echo "Missing adapter file: $adapter/$name" >&2; exit 2; }
done
[[ -s "$adapter/../training-provenance.json" ]] || { echo 'Missing adapter training provenance' >&2; exit 2; }
mkdir -p logs
sbatch --partition=high_performance --qos=high --gres="gpu:${EVAL_GPU_TYPE:-L40S}:1" \
    --time="${EVAL_TIME:-2-00:00:00}" scripts/slurm/safe_multiedit_nla.slurm \
    --source "$source_study" --adapter "$adapter" --output "$output"
