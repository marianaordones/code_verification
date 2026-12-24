#!/usr/bin/env bash
#SBATCH --job-name=packet-component-prepare
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
trap 'echo "PACKET_COMPONENTS_PREPARE_ERROR job=${SLURM_JOB_ID:-local} line=$LINENO exit=$?" >&2' ERR
cd "${SLURM_SUBMIT_DIR:?}"
source scripts/cluster/setup_runtime.sh
python -u -m packet_components.study prepare "$@"
