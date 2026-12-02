#!/usr/bin/env bash
#SBATCH --job-name=solver-wrong-internals
#SBATCH --partition=high_performance
#SBATCH --qos=high
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:A100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=48G
#SBATCH --time=1-00:00:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
trap 'echo "WRONG_INTERNALS_ERROR job=${SLURM_JOB_ID:-local} line=$LINENO exit=$?" >&2' ERR
cd "${SLURM_SUBMIT_DIR:?Submit from repository root}"
arguments=("$@")
inputs="data/solver-needs-shuffled-internals100"
output="results/solver-needs-qwen14b-wrong-internals100"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --inputs) inputs="${2:?}"; shift 2 ;;
        --output) output="${2:?}"; shift 2 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done
source scripts/cluster/job_init.sh
source scripts/cluster/stage_solver_needs.sh
python -m shuffled_internals.study check --inputs "$inputs"
nvidia-smi
status=0
python -m shuffled_internals.study run "${arguments[@]}" || status=$?
python -m shuffled_internals.study report --inputs "$inputs" --output "$output"
exit "$status"
