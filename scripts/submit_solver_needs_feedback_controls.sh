#!/usr/bin/env bash
# Three independent A100 jobs; no inference or solver execution on the login node.
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
inputs="data/solver-needs-feedback-controls462"
output="results/solver-needs-feedback-controls462-seed20261205"
arms=(correct wrong irrelevant)
while [[ $# -gt 0 ]]; do
    case "$1" in
        --inputs) inputs="${2:?}"; shift 2 ;;
        --output) output="${2:?}"; shift 2 ;;
        --arm) arms=("${2:?}"); shift 2 ;;
        -h|--help) echo 'Usage: bash scripts/submit_solver_needs_feedback_controls.sh [--inputs PATH] [--output PATH] [--arm correct|wrong|irrelevant]'; exit 0 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done
for arm in "${arms[@]}"; do
    case "$arm" in correct|wrong|irrelevant) ;; *) echo "Invalid arm: $arm" >&2; exit 2 ;; esac
done
[[ -s "$inputs/manifest.json" ]] || { echo "Copy the complete locally prepared folder: $inputs" >&2; exit 2; }
"${PYTHON_BIN:-python3}" -m feedback_controls.study check --inputs "$inputs"
mkdir -p logs "$output"
inputs="$(realpath -- "$inputs")"
output="$(realpath -- "$output")"
receipt="logs/feedback-controls-submission-$(date +%Y%m%dT%H%M%S)-$$.tsv"
printf 'arm\tjob_id\tqos\tinputs\toutput\n' > "$receipt"
echo "Submission record: $receipt"
for arm in "${arms[@]}"; do
    qos=high
    job="$(sbatch --parsable --partition=high_performance --qos="$qos" \
        --gres=gpu:A100:1 --mem="${FEEDBACK_RAM:-64G}" --time="${FEEDBACK_TIME:-2-00:00:00}" \
        --job-name="feedback-$arm" scripts/slurm/solver_needs_feedback_controls.slurm \
        --inputs "$inputs" --output "$output" --arm "$arm")"
    job="${job%%;*}"
    printf '%s\t%s\t%s\t%s\t%s\n' "$arm" "$job" "$qos" "$inputs" "$output" >> "$receipt"
    echo "$arm: job=$job; QoS=$qos; one A100, RAM=${FEEDBACK_RAM:-64G}"
done
