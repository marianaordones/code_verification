#!/usr/bin/env bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
trap 'echo "SCOPE_ABLATION_RUN_ERROR job=${SLURM_JOB_ID:-local} line=$LINENO exit=$?" >&2' ERR
cd "${SLURM_SUBMIT_DIR:?}"
arguments=("$@")
source scripts/cluster/job_init.sh
source scripts/cluster/stage_solver_needs.sh
if [[ " $* " != *" --arm no_internals "* ]]; then
    source scripts/cluster/setup_z3_internals.sh
    source scripts/cluster/setup_scope_ablation.sh
fi
python -u -m scope_ablation.study check "${arguments[@]}"
status=0
python -u -m scope_ablation.study run "${arguments[@]}" || status=$?
python -m scope_ablation.study report "${arguments[@]}"
exit "$status"
