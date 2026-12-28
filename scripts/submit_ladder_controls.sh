#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
gpu=L40S
qos=high
output=results/solver-needs-ladder-controls462
source_root=results/solver-needs-feedback-ladder462
third_source=results/solver-needs-feedback-ladder462-seed20270115
arms=(dots_A3 wrong_same_A1 wrong_same_A3 wrong_different_A1 wrong_different_A3)
stage=all
seeds=(20261018 20261228 20270115)
while [[ $# -gt 0 ]]; do
 case "$1" in
 --gpu) gpu="${2:?}"; shift 2 ;;
 --qos) qos="${2:?}"; shift 2 ;;
 --output) output="${2:?}"; shift 2 ;;
 --source) source_root="${2:?}"; shift 2 ;;
 --third-source) third_source="${2:?}"; shift 2 ;;
 --arm) arms=("${2:?}"); shift 2 ;;
 --stage) stage="${2:?}"; shift 2 ;;
 --seed) seeds=("${2:?}"); shift 2 ;;
 *) echo "Unknown argument: $1" >&2; exit 2 ;;
 esac
done
case "$gpu" in L40S|A100) ;; *) exit 2 ;; esac
case "$qos" in high|low) ;; *) exit 2 ;; esac
case "$stage" in all|run|report) ;; *) exit 2 ;; esac
for seed in "${seeds[@]}"; do case "$seed" in 20261018|20261228|20270115) ;; *) exit 2 ;; esac; done
for arm in "${arms[@]}"; do case "$arm" in dots_A3|wrong_same_A1|wrong_same_A3|wrong_different_A1|wrong_different_A3) ;; *) exit 2 ;; esac; done
mkdir -p logs
dependency=()
if [[ "$stage" == all ]]; then
 id=$(sbatch --parsable --partition=high_performance --qos="$qos" --mem=4G --cpus-per-task=1 --time=01:00:00 scripts/slurm/ladder_controls.slurm prepare --source "$source_root" --third-source "$third_source" --output "$output")
 id="${id%%;*}";dependency=(--dependency="afterok:$id")
 echo "Input copy job=$id"
fi
jobs=()
if [[ "$stage" != report ]]; then
 for seed in "${seeds[@]}"; do
 for arm in "${arms[@]}"; do
  id=$(sbatch --parsable --partition=high_performance --qos="$qos" --gres="gpu:$gpu:1" --mem="${EVAL_RAM:-48G}" --cpus-per-task=8 --time=2-00:00:00 --job-name="control-$arm-$seed" "${dependency[@]}" scripts/slurm/ladder_controls.slurm run --output "$output" --seed "$seed" --arm "$arm")
  id="${id%%;*}";jobs+=("$id");echo "seed=$seed arm=$arm job=$id GPU=$gpu RAM=${EVAL_RAM:-48G}"
 done
 done
 joined=$(IFS=:; echo "${jobs[*]}");dependency=(--dependency="afterany:$joined")
fi
sbatch --partition=high_performance --qos="$qos" --mem=4G --cpus-per-task=1 --time=00:30:00 "${dependency[@]}" scripts/slurm/ladder_controls.slurm report --output "$output"
