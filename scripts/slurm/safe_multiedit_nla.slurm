#!/usr/bin/env bash
#SBATCH --job-name=safe-multi-nla
#SBATCH --partition=high_performance
#SBATCH --qos=high
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:L40S:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=2-00:00:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
set -Eeuo pipefail
trap 'echo "SAFE_NLA_ERROR job=${SLURM_JOB_ID:-local} line=$LINENO exit=$?" >&2' ERR
cd "${SLURM_SUBMIT_DIR:?}"
benchmark=solver-needs
if [[ -f cluster.env ]]; then source ./cluster.env; fi
export CLUSTER_REQS="$SLURM_SUBMIT_DIR/requirements-cluster.txt" VLLM_USE_V1=0
source scripts/cluster/setup_runtime.sh
source scripts/cluster/setup_safe_rust.sh
source scripts/cluster/stage_safe_sft_eval.sh
source scripts/cluster/setup_z3_internals.sh
nvidia-smi
arguments=("$@")
output=""
while [[ $# -gt 0 ]]; do
    case "$1" in
        --output) output="${2:?}"; shift 2 ;;
        *) shift ;;
    esac
done
[[ -n "$output" ]] || { echo '--output required' >&2; exit 2; }
python -m nla_multiedit.evaluate prepare "${arguments[@]}"
status=0
python -m nla_multiedit.evaluate run --output "$output" || status=$?
python -m nla_multiedit.evaluate report --output "$output"
exit "$status"
