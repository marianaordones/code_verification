#!/usr/bin/env bash
#SBATCH --job-name=vb-parser-probe
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
export PROJECT_ROOT="$SLURM_SUBMIT_DIR"
if [[ -f cluster.env ]]; then source ./cluster.env; fi
export CLUSTER_REQS="$PROJECT_ROOT/requirements-cluster.txt"
source scripts/cluster/setup_runtime.sh
source scripts/cluster/setup_safe_rust.sh
source scripts/cluster/stage_tools.sh
python -u scripts/probe_verusbench_parsing.py "$@"
