#!/usr/bin/env bash
#SBATCH --job-name=feedback-ladder-analysis
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
"${PYTHON_BIN:-python3}" -u scripts/analyze_feedback_ladder.py "$@"
