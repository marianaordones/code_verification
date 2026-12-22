#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
mkdir -p logs
sbatch --partition=high_performance --qos=low scripts/slurm/mechanism_audit.slurm "$@"
