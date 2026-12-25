#!/usr/bin/env bash
#SBATCH --job-name=packet-memory-adapt
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
trap 'echo "PACKET_MEMORY_ADAPT_ERROR job=${SLURM_JOB_ID:-local} line=$LINENO exit=$?" >&2' ERR
cd "${SLURM_SUBMIT_DIR:?}"
source scripts/cluster/setup_runtime.sh
python -u -m packet_components.study adapt "$@"
