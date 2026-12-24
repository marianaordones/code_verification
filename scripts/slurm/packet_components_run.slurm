#!/usr/bin/env bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
trap 'echo "PACKET_COMPONENTS_RUN_ERROR job=${SLURM_JOB_ID:-local} line=$LINENO exit=$?" >&2' ERR
cd "${SLURM_SUBMIT_DIR:?}"
arguments=("$@")
source scripts/cluster/job_init.sh
source scripts/cluster/stage_solver_needs.sh
source scripts/cluster/setup_z3_internals.sh
if [[ " $* " == *" --arm new_selector "* || " $* " == *" --arm scope_metrics "* ]]; then
    source scripts/cluster/setup_scope_ablation.sh
fi
python -u -m packet_components.study check "${arguments[@]}"
status=0
python -u -m packet_components.study run "${arguments[@]}" || status=$?
python -m packet_components.study report "${arguments[@]}"
exit "$status"
