#!/usr/bin/env bash
#SBATCH --job-name=feedback-schedule
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
if [[ "$1" == run ]]; then
 source scripts/cluster/job_init.sh
 source scripts/cluster/stage_solver_needs.sh
 source scripts/cluster/setup_z3_internals.sh
 source scripts/cluster/setup_scope_ablation.sh
 python -u scripts/run_feedback_schedule.py "$@"
else
 "${PYTHON_BIN:-python3}" -u scripts/run_feedback_schedule.py "$@"
fi
