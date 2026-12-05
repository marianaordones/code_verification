#!/usr/bin/env bash
#SBATCH --job-name=feedback-control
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
trap 'echo "FEEDBACK_CONTROL_ERROR job=${SLURM_JOB_ID:-local} line=$LINENO exit=$?" >&2' ERR
cd "${SLURM_SUBMIT_DIR:?Submit from repository root}"
arguments=("$@")
source scripts/cluster/job_init.sh
source scripts/cluster/stage_solver_needs.sh
source scripts/cluster/setup_z3_internals.sh
python -m feedback_controls.study check "${arguments[@]}"
status=0
python -m feedback_controls.study run "${arguments[@]}" || status=$?
python -m feedback_controls.study report "${arguments[@]}"
exit "$status"
