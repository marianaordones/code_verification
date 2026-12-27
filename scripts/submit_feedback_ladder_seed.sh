#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
source_root=results/solver-needs-feedback-ladder462
seed=20270115
output=''
gpu=L40S
qos=high
while [[ $# -gt 0 ]]; do
    case "$1" in
        --source) source_root="${2:?}"; shift 2 ;;
        --output) output="${2:?}"; shift 2 ;;
        --seed) seed="${2:?}"; shift 2 ;;
        --gpu) gpu="${2:?}"; shift 2 ;;
        --qos) qos="${2:?}"; shift 2 ;;
        -h|--help) echo 'Usage: bash scripts/submit_feedback_ladder_seed.sh [--source DIR] [--seed 20270115] [--output NEW_DIR] [--gpu L40S|A100] [--qos high|low]'; exit 0 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done
[[ "$seed" =~ ^[0-9]+$ && ${#seed} -le 10 ]] || { echo 'Invalid seed' >&2; exit 2; }
case "$gpu" in L40S|A100) ;; *) echo 'Choose L40S or A100' >&2; exit 2 ;; esac
case "$qos" in high|low) ;; *) echo 'Choose high or low' >&2; exit 2 ;; esac
[[ -s "$source_root/inputs/manifest.json" ]] || { echo "Missing frozen inputs: $source_root" >&2; exit 2; }
output="${output:-results/solver-needs-feedback-ladder462-seed$seed}"
mkdir -p logs
receipt="logs/feedback-ladder-extra-seed-$(date +%Y%m%dT%H%M%S)-$$.tsv"
printf 'seed\tarm\tjob_id\toutput\n' > "$receipt"
job="$(sbatch --parsable --partition=high_performance --qos="$qos" \
    scripts/slurm/feedback_ladder_extend.slurm --source "$source_root" --output "$output" --seeds "$seed")"
job="${job%%;*}"; dependency=(--dependency="afterok:$job")
printf '%s\tcopy-inputs\t%s\t%s\n' "$seed" "$job" "$output" >> "$receipt"
echo "Submission record: $receipt; frozen input copy job=$job"
jobs=()
for arm in A0 A1 A2 A3 A4 A5; do
    id="$(sbatch --parsable --partition=high_performance --qos="$qos" --gres="gpu:$gpu:1" \
        --mem="${EVAL_RAM:-64G}" --time="${EVAL_TIME:-2-00:00:00}" --job-name="ladder-$arm-$seed" \
        "${dependency[@]}" scripts/slurm/feedback_ladder_run.slurm --output "$output" --arm "$arm" --seed "$seed")"
    id="${id%%;*}"; jobs+=("$id")
    printf '%s\t%s\t%s\t%s\n' "$seed" "$arm" "$id" "$output" >> "$receipt"
    echo "seed=$seed arm=$arm job=$id GPU=$gpu QoS=$qos"
done
joined="$(IFS=:; echo "${jobs[*]}")"
sbatch --partition=high_performance --qos="$qos" --dependency="afterany:$joined" \
    scripts/slurm/feedback_ladder_report.slurm --output "$output"
