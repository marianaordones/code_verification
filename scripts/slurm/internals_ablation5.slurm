#!/usr/bin/env bash
#SBATCH --job-name=internals-ablation5
#SBATCH --partition=high_performance
#SBATCH --qos=high
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:A100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=12:00:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from repository root}"
source scripts/cluster/job_init.sh
source scripts/cluster/stage_solver_needs.sh
python -m unittest discover -s tests -p 'test_internals_ablation.py' -v
args=()
if [[ "${1:-run}" == smoke ]]; then args+=(--smoke); fi
python -m internals_ablation run --inputs "${2:-data/solver-needs-ablation5}" \
    --output "${3:-results/solver-needs-ablation5}" "${args[@]}"
