#!/usr/bin/env bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
arguments=("$@")
source scripts/cluster/job_init.sh
source scripts/cluster/stage_solver_needs.sh
source scripts/cluster/setup_z3_internals.sh
python scripts/category_wrong_controls.py check "${arguments[@]}"
status=0
python scripts/category_wrong_controls.py run "${arguments[@]}" || status=$?
python scripts/category_wrong_controls.py report "${arguments[@]}"
exit "$status"
