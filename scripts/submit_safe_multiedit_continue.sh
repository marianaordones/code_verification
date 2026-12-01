#!/usr/bin/env bash
# An additional epoch; initialize from trained weights, not an exhausted scheduler.
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mode="${1:-train}"
[[ $# == 0 ]] || shift
case "$mode" in train|smoke) ;; *) echo 'Use train or smoke' >&2; exit 2;; esac
source_adapter="${SFT_INIT_ADAPTER:-results/safe-multiedit-sft-v1/adapter}"
data="${SFT_DATA:-data/safe/sft-local-multiedit-v1}"
output="${SFT_CONTINUE_OUTPUT:-results/safe-multiedit-sft-epoch2-v1}"
extra=()
if [[ "$mode" == smoke ]]; then extra+=(--smoke); output="${output}-smoke"; fi
[[ -f "$source_adapter/adapter_config.json" ]] || { echo "Missing original adapter: $source_adapter. Set SFT_INIT_ADAPTER." >&2; exit 2; }
[[ -f "$data/manifest.json" ]] || { echo "Missing converted training data: $data. Set SFT_DATA." >&2; exit 2; }
mkdir -p logs
wall="${SFT_TIME:-3-00:00:00}"
[[ "$mode" != smoke ]] || wall=04:00:00
sbatch --time="$wall" scripts/slurm/safe_multiedit_continue.slurm --data "$data" --output "$output" \
    --init-adapter "$source_adapter" --epochs 1 --learning-rate 0.00002 --seed 20261201 "${extra[@]}" "$@"
