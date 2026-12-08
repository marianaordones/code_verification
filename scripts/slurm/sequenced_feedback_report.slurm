#!/usr/bin/env bash
#SBATCH --job-name=seq-feedback-report
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=2G
#SBATCH --time=00:30:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
cd "${SLURM_SUBMIT_DIR:?}"
"${PYTHON_BIN:-python3}" scripts/sequenced_feedback_study.py report "$@"
