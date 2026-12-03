#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
inputs="data/solver-needs-shuffled-internals362"
output="results/solver-needs-qwen14b-wrong-internals362"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --inputs) inputs="${2:?inputs required}"; shift 2 ;;
        --output) output="${2:?output required}"; shift 2 ;;
        -h|--help) echo 'Usage: bash scripts/submit_solver_needs_wrong_internals_remaining.sh [--inputs PATH] [--output PATH]'; exit 0 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done
[[ -s "$inputs/manifest.json" ]] || { echo "Missing prepared inputs: $inputs. Copy the locally prepared data folder first." >&2; exit 2; }
"${PYTHON_BIN:-python3}" -m wrong_internals_remaining.study check --inputs "$inputs"
mkdir -p logs
sbatch --partition=high_performance --qos=high --mem=42G \
    --gres="gpu:${WRONG_GPU_TYPE:-L40S}:1" --time="${WRONG_TIME:-1-00:00:00}" \
    scripts/slurm/solver_needs_wrong_internals_remaining.slurm --inputs "$inputs" --output "$output"
