#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
gpu="${EVAL_GPU_TYPE:-L40S}"
qos="${EVAL_QOS:-high}"
output=results/solver-needs-feedback-ladder462
reference=results/solver-needs-scope-ablation462
stage=all
workers=2
gpu_utilization=0.95
seeds=(20261018 20261228)
arms=(A0 A1 A2 A3 A4 A5)
while [[ $# -gt 0 ]]; do
    case "$1" in
        --gpu) gpu="${2:?}"; shift 2 ;;
        --qos) qos="${2:?}"; shift 2 ;;
        --output) output="${2:?}"; shift 2 ;;
        --reference) reference="${2:?}"; shift 2 ;;
        --stage) stage="${2:?}"; shift 2 ;;
        --workers) workers="${2:?}"; shift 2 ;;
        --gpu-memory-utilization) gpu_utilization="${2:?}"; shift 2 ;;
        --arm) arms=("${2:?}"); shift 2 ;;
        --seeds)
            shift; seeds=()
            while [[ $# -gt 0 && "$1" != --* ]]; do seeds+=("$1"); shift; done
            [[ ${#seeds[@]} -gt 0 ]] || { echo '--seeds requires integers' >&2; exit 2; } ;;
        --arms)
            shift; arms=()
            while [[ $# -gt 0 && "$1" != --* ]]; do arms+=("$1"); shift; done
            [[ ${#arms[@]} -gt 0 ]] || { echo '--arms requires A0 ... A5' >&2; exit 2; } ;;
        -h|--help)
            echo 'Usage: bash scripts/submit_feedback_ladder.sh [--gpu L40S|A100] [--qos high|low] [--seeds 20261018 20261228] [--arms A0 A1 A2 A3 A4 A5] [--stage all|prepare|run|report] [--reference DIR_OR_ZIP] [--output DIR]'; exit 0 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done
case "$gpu" in L40S|A100) ;; *) echo 'Choose L40S or A100' >&2; exit 2 ;; esac
case "$qos" in high|low) ;; *) echo 'Choose high or low' >&2; exit 2 ;; esac
case "$stage" in all|prepare|run|report) ;; *) echo 'Invalid stage' >&2; exit 2 ;; esac
declare -A seen_seeds=() seen_arms=()
for seed in "${seeds[@]}"; do
    [[ "$seed" =~ ^[0-9]+$ && ${#seed} -le 10 ]] || { echo 'Invalid seed' >&2; exit 2; }
    [[ -z "${seen_seeds[$seed]:-}" ]] || { echo 'Repeated seed' >&2; exit 2; }; seen_seeds[$seed]=1
done
for arm in "${arms[@]}"; do
    case "$arm" in A0|A1|A2|A3|A4|A5) ;; *) echo "Invalid arm: $arm" >&2; exit 2 ;; esac
    [[ -z "${seen_arms[$arm]:-}" ]] || { echo 'Repeated arm' >&2; exit 2; }; seen_arms[$arm]=1
done
if [[ "$stage" == all || "$stage" == prepare ]]; then
    [[ ( -f "$reference" && -s "$reference" ) || -s "$reference/manifest.json" || -s "$reference/inputs/manifest.json" ]] || { echo "Missing saved Scope reference: $reference" >&2; exit 2; }
else
    [[ -s "$output/inputs/manifest.json" ]] || { echo 'Prepare first' >&2; exit 2; }
fi
mkdir -p logs "$output"
receipt="logs/feedback-ladder-submission-$(date +%Y%m%dT%H%M%S)-$$.tsv"
printf 'seed\tarm\tjob_id\toutput\tgpu\tqos\n' > "$receipt"
echo "Submission record: $receipt"
dependency=()
if [[ "$stage" == all || "$stage" == prepare ]]; then
    job="$(sbatch --parsable --partition=high_performance --qos="$qos" --mem="${PREP_RAM:-32G}" --time="${PREP_TIME:-12:00:00}" \
        scripts/slurm/feedback_ladder_prepare.slurm --reference "$reference" --output "$output" --workers "$workers" \
        --seeds "${seeds[@]}" --gpu-memory-utilization "$gpu_utilization")"
    job="${job%%;*}";printf '\tprepare\t%s\t%s\tCPU\t%s\n' "$job" "$output" "$qos" >> "$receipt"
    echo "prepare: job=$job; saved evidence only; no GPU or replay"
    [[ "$stage" == prepare ]] && exit 0
    dependency=(--dependency="afterok:$job")
fi
jobs=()
if [[ "$stage" != report ]]; then
    for seed in "${seeds[@]}"; do
        for arm in "${arms[@]}"; do
            job="$(sbatch --parsable --partition=high_performance --qos="$qos" --gres="gpu:$gpu:1" \
                --mem="${EVAL_RAM:-64G}" --time="${EVAL_TIME:-2-00:00:00}" --job-name="ladder-$arm-$seed" \
                "${dependency[@]}" scripts/slurm/feedback_ladder_run.slurm --output "$output" --arm "$arm" --seed "$seed")"
            job="${job%%;*}";jobs+=("$job")
            printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$seed" "$arm" "$job" "$output" "$gpu" "$qos" >> "$receipt"
            echo "seed=$seed arm=$arm job=$job one=$gpu QoS=$qos"
        done
    done
    joined="$(IFS=:; echo "${jobs[*]}")";dependency=(--dependency="afterany:$joined")
fi
sbatch --partition=high_performance --qos="$qos" "${dependency[@]}" scripts/slurm/feedback_ladder_report.slurm --output "$output"
