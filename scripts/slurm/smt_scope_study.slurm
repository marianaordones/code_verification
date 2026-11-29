#!/usr/bin/env bash
#SBATCH --job-name=scope-qwen30b
#SBATCH --partition=high_performance
#SBATCH --qos=high
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:L40S:2
#SBATCH --cpus-per-task=8
#SBATCH --mem=128G
#SBATCH --time=2-00:00:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from repository root}"
if [[ -f cluster.env ]]; then source ./cluster.env; fi
source scripts/cluster/setup_runtime.sh
python - <<'PY'
import torch
assert torch.cuda.device_count() == 2, 'This study requests two L40S GPUs'
for i in range(2):
    p = torch.cuda.get_device_properties(i)
    assert p.major >= 8 and p.total_memory >= 44 * 1024**3, (i, p.name, p.total_memory)
    x = torch.ones((128,128), device=f'cuda:{i}', dtype=torch.bfloat16)
    (x @ x).sum().item()
print('Two-GPU BF16 preflight passed')
PY
source scripts/cluster/stage_solver_needs.sh
source scripts/cluster/setup_z3_internals.sh
source scripts/cluster/setup_smt_scope.sh
python -m unittest discover -s tests -p 'test_scope_study.py' -v
mode="${1:-all}"
study="${2:-results/smt-scope-qwen30b-100}"
source_args=()
if [[ -n "${3:-}" ]]; then source_args=(--source "$3"); fi
case "$mode" in
    all) python -m scope_study prepare --study "$study" "${source_args[@]}"
         python -m scope_study run --study "$study" ;;
    smoke) python -m scope_study prepare --study "$study" "${source_args[@]}"
           python -m scope_study run --study "$study" --smoke ;;
    prepare) python -m scope_study prepare --study "$study" "${source_args[@]}" ;;
    run) python -m scope_study run --study "$study" ;;
    *) echo 'Use all, smoke, prepare, or run' >&2; exit 2 ;;
esac
python -m scope_study report --study "$study"
