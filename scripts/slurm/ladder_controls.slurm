#!/usr/bin/env bash
#SBATCH --job-name=ladder-controls
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
if [[ "$1" == run ]]; then
 source scripts/cluster/job_init.sh
 source scripts/cluster/stage_solver_needs.sh
 python -u scripts/run_ladder_controls.py "$@"
else
 "${PYTHON_BIN:-python3}" -u scripts/run_ladder_controls.py "$@"
fi
