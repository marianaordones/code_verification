#!/usr/bin/env bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
trap 'echo "FEEDBACK_DIAGNOSTICS_RUN_ERROR job=${SLURM_JOB_ID:-local} line=$LINENO exit=$?" >&2' ERR
cd "${SLURM_SUBMIT_DIR:?}"
arguments=("$@")
source scripts/cluster/job_init.sh
source scripts/cluster/stage_solver_needs.sh
if [[ " $* " != *" --arm A_old_prompt_none "* ]]; then
    source scripts/cluster/setup_z3_internals.sh
fi
if [[ " $* " == *" --arm D_new_prompt_old_selector "* ]]; then
    source scripts/cluster/setup_scope_ablation.sh
fi
python -u -m feedback_diagnostics.study check "${arguments[@]}"
status=0
python -u -m feedback_diagnostics.study run "${arguments[@]}" || status=$?
python -m feedback_diagnostics.study report "${arguments[@]}"
exit "$status"
