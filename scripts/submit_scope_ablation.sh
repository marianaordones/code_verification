#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
gpu="${EVAL_GPU_TYPE:-L40S}"
qos="${EVAL_QOS:-high}"
output="results/solver-needs-scope-ablation462"
source_inputs="data/solver-needs-feedback-controls462"
seed=20261018
stage=all
arms=(no_internals quantifiers instances instances_unobserved)
while [[ $# -gt 0 ]]; do
    case "$1" in
        --gpu) gpu="${2:?}"; shift 2 ;;
        --qos) qos="${2:?}"; shift 2 ;;
        --output) output="${2:?}"; shift 2 ;;
        --source) source_inputs="${2:?}"; shift 2 ;;
        --seed) seed="${2:?}"; shift 2 ;;
        --stage) stage="${2:?}"; shift 2 ;;
        --arm) arms=("${2:?}"); shift 2 ;;
        -h|--help) echo 'Usage: bash scripts/submit_scope_ablation.sh [--gpu L40S|A100] [--qos high|low] [--stage all|prepare|run|report] [--arm NAME] [--output DIR] [--source DIR] [--seed N]'; exit 0 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done
case "$gpu" in L40S|A100) ;; *) echo 'Choose L40S or A100' >&2; exit 2 ;; esac
case "$qos" in high|low) ;; *) echo 'Choose high or low (available user QoS)' >&2; exit 2 ;; esac
case "$stage" in all|prepare|run|report) ;; *) echo 'Invalid stage' >&2; exit 2 ;; esac
for arm in "${arms[@]}"; do
    case "$arm" in no_internals|quantifiers|instances|instances_unobserved) ;; *) echo "Invalid arm: $arm" >&2; exit 2 ;; esac
done
if [[ "$stage" == all || "$stage" == prepare ]]; then
    [[ -s "$source_inputs/manifest.json" ]] || { echo "Missing frozen source: $source_inputs/manifest.json" >&2; exit 2; }
elif [[ ! -s "$output/inputs/manifest.json" ]]; then
    echo "Preparation is not complete: $output/inputs/manifest.json" >&2; exit 2
fi
mkdir -p logs "$output"
receipt="logs/scope-ablation-submission-$(date +%Y%m%dT%H%M%S)-$$.tsv"
printf 'stage\tjob_id\toutput\tgpu\tqos\n' > "$receipt"
echo "Submission record: $receipt"
dependency=()
if [[ "$stage" == all || "$stage" == prepare ]]; then
    job="$(sbatch --parsable --partition=high_performance --qos="$qos" \
        --mem="${PREP_RAM:-32G}" --time="${PREP_TIME:-12:00:00}" \
        scripts/slurm/scope_ablation_prepare.slurm --output "$output" --source "$source_inputs" --seed "$seed")"
    job="${job%%;*}"
    printf 'prepare\t%s\t%s\tCPU\t%s\n' "$job" "$output" "$qos" >> "$receipt"
    echo "prepare: job=$job; CPU only; high_performance; QoS=$qos"
    [[ "$stage" == prepare ]] && exit 0
    dependency=(--dependency="afterok:$job")
fi
jobs=()
if [[ "$stage" != report ]]; then
    for arm in "${arms[@]}"; do
        job="$(sbatch --parsable --partition=high_performance --qos="$qos" --gres="gpu:$gpu:1" \
            --mem="${EVAL_RAM:-64G}" --time="${EVAL_TIME:-2-00:00:00}" --job-name="scope-$arm" \
            "${dependency[@]}" scripts/slurm/scope_ablation_run.slurm --output "$output" --arm "$arm")"
        job="${job%%;*}"; jobs+=("$job")
        printf '%s\t%s\t%s\t%s\t%s\n' "$arm" "$job" "$output" "$gpu" "$qos" >> "$receipt"
        echo "$arm: job=$job; one $gpu; QoS=$qos"
    done
    joined="$(IFS=:; echo "${jobs[*]}")"
    dependency=(--dependency="afterany:$joined")
fi
sbatch --partition=high_performance --qos="$qos" "${dependency[@]}" \
    scripts/slurm/scope_ablation_report.slurm --output "$output"
