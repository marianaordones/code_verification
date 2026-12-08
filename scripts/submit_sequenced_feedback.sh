#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
inputs="data/solver-needs-sequenced-feedback462"
output="results/solver-needs-sequenced-feedback462-seed20261209"
arms=(correct wrong_same wrong_different)
while [[ $# -gt 0 ]]; do
    case "$1" in
        --inputs) inputs="${2:?}"; shift 2 ;;
        --output) output="${2:?}"; shift 2 ;;
        --arm) arms=("${2:?}"); shift 2 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done
for arm in "${arms[@]}"; do
    case "$arm" in correct|wrong_same|wrong_different) ;; *) echo 'Invalid arm' >&2; exit 2 ;; esac
done
"${PYTHON_BIN:-python3}" scripts/sequenced_feedback_study.py check --inputs "$inputs"
mkdir -p logs "$output"
receipt="logs/sequenced-feedback-$(date +%Y%m%dT%H%M%S)-$$.tsv"
printf 'arm\tjob_id\tinputs\toutput\n' > "$receipt"
echo "Submission record: $receipt"
jobs=()
for arm in "${arms[@]}"; do
    job="$(sbatch --parsable --partition=high_performance --qos=high --gres=gpu:L40S:1 \
        --mem="${EVAL_RAM:-64G}" --time="${EVAL_TIME:-2-00:00:00}" \
        --job-name="seq-$arm" scripts/slurm/sequenced_feedback.slurm \
        --inputs "$inputs" --output "$output" --arm "$arm")"
    job="${job%%;*}"; jobs+=("$job")
    printf '%s\t%s\t%s\t%s\n' "$arm" "$job" "$inputs" "$output" >> "$receipt"
    echo "$arm: job=$job; one L40S; QoS high"
done
dependencies="$(IFS=:; echo "${jobs[*]}")"
sbatch --partition=high_performance --qos=high --dependency="afterany:$dependencies" \
    scripts/slurm/sequenced_feedback_report.slurm --inputs "$inputs" --output "$output"
