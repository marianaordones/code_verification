#!/usr/bin/env bash
#SBATCH --job-name=scope-ablation-prepare
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
trap 'echo "SCOPE_ABLATION_PREPARE_ERROR job=${SLURM_JOB_ID:-local} line=$LINENO exit=$?" >&2' ERR
cd "${SLURM_SUBMIT_DIR:?}"
export PROJECT_ROOT="$PWD"
source scripts/cluster/setup_runtime.sh
source scripts/cluster/stage_solver_needs.sh
source scripts/cluster/setup_z3_internals.sh
source scripts/cluster/setup_scope_ablation.sh
python -u -m scope_ablation.study prepare "$@"
