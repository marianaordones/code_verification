#!/usr/bin/env bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
trap 'echo "VERUSBENCH_LADDER_ERROR job=${SLURM_JOB_ID:-local} line=$LINENO exit=$?" >&2' ERR
cd "${SLURM_SUBMIT_DIR:?}"
if [[ "$1" != report ]]; then
 if [[ "$1" == run ]]; then
  source scripts/cluster/job_init.sh
 else
  export PROJECT_ROOT="$SLURM_SUBMIT_DIR"
  if [[ -f cluster.env ]]; then source ./cluster.env; fi
  export CLUSTER_REQS="$PROJECT_ROOT/requirements-cluster.txt"
  source scripts/cluster/setup_runtime.sh
 fi
 source scripts/cluster/setup_safe_rust.sh
 source scripts/cluster/stage_tools.sh
 if [[ "$1" == run ]]; then
  source scripts/cluster/setup_z3_internals.sh
  source scripts/cluster/setup_scope_ablation.sh
 fi
 python -u scripts/run_verusbench_ladder_v2.py "$@"
else
 "${PYTHON_BIN:-python3}" -u scripts/run_verusbench_ladder_v2.py "$@"
fi
