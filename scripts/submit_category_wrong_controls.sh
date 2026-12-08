#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
gpu="${1:-A100}"; [[ $# == 0 ]] || shift
case "$gpu" in A100|L40S) ;; *) echo 'Usage: bash scripts/submit_category_wrong_controls.sh A100|L40S' >&2; exit 2 ;; esac
inputs="data/solver-needs-category-wrong462"
output="results/solver-needs-category-wrong462-seed20261208"
for arm in same_category different_category; do
    [[ -s "$inputs/$arm/manifest.json" ]] || { echo "Prepare inputs first: $inputs/$arm" >&2; exit 2; }
done
mkdir -p logs "$output"
for arm in same_category different_category; do
    sbatch --partition=high_performance --qos=high --gres="gpu:$gpu:1" \
        --mem="${EVAL_RAM:-64G}" --time="${EVAL_TIME:-2-00:00:00}" \
        --job-name="wrong-$arm" scripts/slurm/category_wrong_controls.slurm \
        --inputs "$inputs/$arm" --output "$output/$arm"
done
