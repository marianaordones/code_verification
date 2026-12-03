#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
which="${1:-all}"
[[ $# == 0 ]] || shift
training="results/safe-aux-sft-v2"
sources="results/safe-multiedit-eval-v1"
outputs="results/safe-aux-eval-v2"
after="26043"
case "$which" in all|solver-needs|verusbench) ;; *) echo 'Usage: bash scripts/submit_safe_auxiliary_eval.sh all|solver-needs|verusbench [--afterok JOB_ID] [--training-output PATH] [--source-root PATH] [--output-root PATH]' >&2; exit 2 ;; esac
while [[ $# -gt 0 ]]; do
    case "$1" in
        --afterok) after="${2:?}"; shift 2 ;;
        --training-output) training="${2:?}"; shift 2 ;;
        --source-root) sources="${2:?}"; shift 2 ;;
        --output-root) outputs="${2:?}"; shift 2 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done
[[ "$after" =~ ^[0-9]+$ ]] || { echo '--afterok must be a numeric training job ID' >&2; exit 2; }
command -v sbatch >/dev/null || { echo 'Run on the cluster login node.' >&2; exit 2; }
# The final adapter need not exist while training runs. Validate it inside each
# dependent job, after Slurm releases the afterok dependency.
"${PYTHON_BIN:-python3}" - "$sources" "$which" <<'PY'
import json, sys
from pathlib import Path
root, selected = Path(sys.argv[1]), sys.argv[2]
for name, count in [('solver-needs', 462), ('verusbench', 150)]:
    if selected not in ('all', name): continue
    folder = root / name
    plan = json.loads((folder / 'manifest.json').read_text())
    tasks = plan['tasks']
    if plan['benchmark'] != name or len(tasks) != count or len({t['id'] for t in tasks}) != count:
        raise SystemExit('Expected the complete frozen source for ' + name)
    if not (folder / 'inputs').is_dir(): raise SystemExit('Missing frozen inputs: ' + str(folder))
    print('Frozen source:', name, count, 'selected tasks')
PY
mkdir -p logs "$outputs"
training="$(realpath -m -- "$training")"
sources="$(realpath -- "$sources")"
outputs="$(realpath -- "$outputs")"
[[ "$outputs" != "$sources" && "$outputs" != "$sources/"* && "$sources" != "$outputs/"* ]] || {
    echo 'Source/output trees must be separate.' >&2; exit 2;
}
receipt="logs/safe-aux-eval-submission-$(date +%Y%m%dT%H%M%S)-$$.tsv"
printf 'benchmark\tjob_id\tdependency\tadapter\toutput\n' > "$receipt"
echo "Submission record: $receipt"
for benchmark in solver-needs verusbench; do
    [[ "$which" == all || "$which" == "$benchmark" ]] || continue
    job="$(sbatch --parsable --partition=high_performance --qos=high --mem=42G \
        --gres="gpu:${EVAL_GPU_TYPE:-L40S}:1" --time="${EVAL_TIME:-2-00:00:00}" \
        --dependency="afterok:$after" --kill-on-invalid-dep=yes \
        --job-name="aux-eval-$benchmark" scripts/slurm/safe_auxiliary_eval.slurm "$benchmark" \
        --source "$sources/$benchmark" --adapter "$training/adapter" --output "$outputs/$benchmark")"
    job="${job%%;*}"
    printf '%s\t%s\t%s\t%s\t%s\n' "$benchmark" "$job" "$after" "$training/adapter" "$outputs/$benchmark" >> "$receipt"
    echo "$benchmark: job=$job; dependency=afterok:$after; output=$outputs/$benchmark"
done
