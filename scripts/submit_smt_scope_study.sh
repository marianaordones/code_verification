#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p logs
mode="${1:-all}"
study="${2:-results/smt-scope-qwen30b-100}"
case "$mode" in all|smoke|prepare|run) ;; *) echo 'Use all, smoke, prepare, or run' >&2; exit 2;; esac
sbatch scripts/slurm/smt_scope_study.slurm "$mode" "$study" "${3:-}"
