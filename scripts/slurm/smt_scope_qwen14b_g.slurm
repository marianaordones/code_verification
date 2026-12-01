#!/usr/bin/env bash
#SBATCH --job-name=scope-qwen14b-G
#SBATCH --partition=high_performance
#SBATCH --qos=high
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:A100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=2-00:00:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from repository root}"
source scripts/cluster/job_init.sh
source scripts/cluster/stage_solver_needs.sh
source scripts/cluster/setup_z3_internals.sh
source scripts/cluster/setup_smt_scope.sh
python -m unittest discover -s tests -p test_scope14_study.py -v
mode="${1:-all}"
extra=()
if [[ "$mode" == smoke ]]; then mode=all;extra+=(--smoke); fi
python -m scope14_study "$mode" \
    --source "${2:-results/smt-scope-qwen30b-100}" \
    --study "${3:-results/smt-scope-qwen14b-G-100}" "${extra[@]}"
