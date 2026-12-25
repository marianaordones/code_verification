#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
gpu="${EVAL_GPU_TYPE:-A100}"
qos="${EVAL_QOS:-low}"
output="results/solver-needs-packet-components462"
reference="results/solver-needs-scope-ablation462"
old="data/solver-needs-feedback-controls462"
context=65536
reuse_inputs=""
gpu_utilization=0.95
stage=all
arms=(new_selector query_fragment inline_counts scope_metrics)
while [[ $# -gt 0 ]]; do
    case "$1" in
        --context) context="${2:?}"; shift 2 ;;
        --reuse-inputs) reuse_inputs="${2:?}"; shift 2 ;;
        --gpu-memory-utilization) gpu_utilization="${2:?}"; shift 2 ;;
        --gpu) gpu="${2:?}"; shift 2 ;;
        --qos) qos="${2:?}"; shift 2 ;;
        --output) output="${2:?}"; shift 2 ;;
        --reference) reference="${2:?}"; shift 2 ;;
        --old-source) old="${2:?}"; shift 2 ;;
        --stage) stage="${2:?}"; shift 2 ;;
        --arm) arms=("${2:?}"); shift 2 ;;
        -h|--help) echo 'Usage: bash scripts/submit_packet_components.sh [--context 65536] [--gpu L40S|A100] [--qos high|low] [--stage all|prepare|run|report] [--arm NAME] [--reference DIR_OR_ZIP] [--old-source DIR] [--output DIR] [--reuse-inputs SOURCE_STUDY --gpu-memory-utilization 0.95]'; exit 0 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done
case "$gpu" in L40S|A100) ;; *) echo 'Choose L40S or A100' >&2; exit 2 ;; esac
case "$qos" in high|low) ;; *) echo 'Choose high or low' >&2; exit 2 ;; esac
case "$stage" in all|prepare|run|report) ;; *) echo 'Invalid stage' >&2; exit 2 ;; esac
for arm in "${arms[@]}"; do
    case "$arm" in new_selector|query_fragment|inline_counts|scope_metrics) ;; *) echo "Invalid arm: $arm" >&2; exit 2 ;; esac
done
if [[ "$stage" == all || "$stage" == prepare ]]; then
  if [[ -n "$reuse_inputs" ]]; then
    [[ -s "$reuse_inputs/inputs/manifest.json" ]] || { echo "Missing prepared study: $reuse_inputs" >&2; exit 2; }
  else
    [[ ( -f "$reference" && -s "$reference" ) || -s "$reference/manifest.json" || -s "$reference/inputs/manifest.json" ]] || { echo "Missing completed ablation inputs: $reference" >&2; exit 2; }
    [[ -s "$old/manifest.json" ]] || { echo "Missing frozen old inputs: $old" >&2; exit 2; }
  fi
else
    [[ -z "$reuse_inputs" ]] || { echo '--reuse-inputs requires --stage all or prepare' >&2; exit 2; }
    [[ -s "$output/inputs/manifest.json" ]] || { echo 'Run preparation first' >&2; exit 2; }
fi
case "$context" in 65536) ;; *) echo "Invalid context" >&2; exit 2 ;; esac
mkdir -p logs "$output"
receipt="logs/packet-components-submission-$(date +%Y%m%dT%H%M%S)-$$.tsv"
printf 'stage\tjob_id\toutput\tgpu\tqos\n' > "$receipt"
echo "Submission record: $receipt"
dependency=()
if [[ "$stage" == all || "$stage" == prepare ]]; then
  if [[ -n "$reuse_inputs" ]]; then
    job="$(sbatch --parsable --partition=high_performance --qos="$qos" --mem="${ADAPT_RAM:-8G}" --time="${ADAPT_TIME:-00:30:00}" \
        scripts/slurm/packet_components_adapt.slurm --reuse-inputs "$reuse_inputs" --output "$output" --context "$context" \
        --gpu-memory-utilization "$gpu_utilization")"
  else
    job="$(sbatch --parsable --partition=high_performance --qos="$qos" --mem="${PREP_RAM:-32G}" --time="${PREP_TIME:-12:00:00}" \
        scripts/slurm/packet_components_prepare.slurm --reference "$reference" --old-source "$old" --output "$output" --context "$context" --gpu-memory-utilization "$gpu_utilization")"
  fi
    job="${job%%;*}"
    printf 'prepare\t%s\t%s\tCPU\t%s\n' "$job" "$output" "$qos" >> "$receipt"
    echo "prepare: job=$job; CPU only; reusing saved evidence"
    [[ "$stage" == prepare ]] && exit 0
    dependency=(--dependency="afterok:$job")
fi
jobs=()
if [[ "$stage" != report ]]; then
    for arm in "${arms[@]}"; do
        job="$(sbatch --parsable --partition=high_performance --qos="$qos" --gres="gpu:$gpu:1" \
            --mem="${EVAL_RAM:-64G}" --time="${EVAL_TIME:-2-00:00:00}" --job-name="packet-$arm" \
            "${dependency[@]}" scripts/slurm/packet_components_run.slurm --output "$output" --arm "$arm")"
        job="${job%%;*}"; jobs+=("$job")
        printf '%s\t%s\t%s\t%s\t%s\n' "$arm" "$job" "$output" "$gpu" "$qos" >> "$receipt"
        echo "$arm: job=$job; one $gpu; QoS=$qos"
    done
    joined="$(IFS=:; echo "${jobs[*]}")"
    dependency=(--dependency="afterany:$joined")
fi
sbatch --partition=high_performance --qos="$qos" "${dependency[@]}" scripts/slurm/packet_components_report.slurm --output "$output"
