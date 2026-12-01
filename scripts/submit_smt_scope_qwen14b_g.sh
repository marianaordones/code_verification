#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mode="${1:-all}"
case "$mode" in all|migrate|run|smoke) ;; *) echo 'Use all, migrate, run or smoke' >&2;exit 2;; esac
source_study="${2:-results/smt-scope-qwen30b-100}"
destination="${3:-results/smt-scope-qwen14b-G-100}"
if [[ "$mode" != run && ! -f "$source_study/manifest.json" ]]; then echo "Missing completed preparation: $source_study/manifest.json" >&2;exit 2;fi
mkdir -p logs
sbatch --gres="gpu:${SCOPE_GPU_TYPE:-A100}:1" scripts/slurm/smt_scope_qwen14b_g.slurm "$mode" "$source_study" "$destination"
