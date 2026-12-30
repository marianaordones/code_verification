#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
gpu=L40S; qos=high; stage=all
output=results/verusbench-feedback-ladder150-v2
reference=results/solver-needs-feedback-ladder462/inputs/manifest.json
seeds=(20261018 20261228 20270115)
while [[ $# -gt 0 ]]; do
 case "$1" in
 --gpu) gpu="${2:?}"; shift 2 ;;
 --qos) qos="${2:?}"; shift 2 ;;
 --output) output="${2:?}"; shift 2 ;;
 --reference) reference="${2:?}"; shift 2 ;;
 --seed) seeds=("${2:?}"); shift 2 ;;
 --stage) stage="${2:?}"; shift 2 ;;
 *) echo "Unknown argument: $1" >&2; exit 2 ;;
 esac
done
case "$gpu" in L40S|A100) ;; *) exit 2 ;; esac
case "$qos" in high|low) ;; *) exit 2 ;; esac
case "$stage" in all|run|report) ;; *) exit 2 ;; esac
for seed in "${seeds[@]}"; do case "$seed" in 20261018|20261228|20270115) ;; *) exit 2 ;; esac; done
mkdir -p logs
dependency=(); jobs=()
if [[ "$stage" == all ]]; then
 id=$(sbatch --parsable --partition=high_performance --qos="$qos" --cpus-per-task=1 --mem=8G --time=01:00:00 scripts/slurm/verusbench_ladder_v2.slurm prepare --output "$output" --reference "$reference")
 id="${id%%;*}"; dependency=(--dependency="afterok:$id"); echo "Preparation=$id"
fi
if [[ "$stage" != report ]]; then
 for seed in "${seeds[@]}"; do
  id=$(sbatch --parsable --partition=high_performance --qos="$qos" --gres="gpu:$gpu:1" --cpus-per-task=8 --mem=48G --time=2-00:00:00 --job-name="vb-ladder-v2-$seed" "${dependency[@]}" scripts/slurm/verusbench_ladder_v2.slurm run --output "$output" --seed "$seed")
  id="${id%%;*}";jobs+=("$id");echo "seed=$seed job=$id GPU=$gpu RAM=48G"
 done
 joined=$(IFS=:; echo "${jobs[*]}");dependency=(--dependency="afterany:$joined")
fi
sbatch --partition=high_performance --qos="$qos" --cpus-per-task=1 --mem=4G --time=00:30:00 "${dependency[@]}" scripts/slurm/verusbench_ladder_v2.slurm report --output "$output"
