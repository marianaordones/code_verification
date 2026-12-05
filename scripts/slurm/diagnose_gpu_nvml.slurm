#!/usr/bin/env bash
#SBATCH --job-name=gpu-nvml-check
#SBATCH --partition=high_performance
#SBATCH --qos=high
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --gres=gpu:L40S:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=00:10:00
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
# Diagnostic failures must not stop the remaining comparisons.
set -uo pipefail
cd "${SLURM_SUBMIT_DIR:?Submit from repository root}"
PROJECT_ROOT="$SLURM_SUBMIT_DIR"
export PROJECT_ROOT

probe_nvml() {
    printf '\n=== %s ===\n' "$1"
    printf 'node=%s job=%s CUDA_VISIBLE_DEVICES=%s\n' "$(hostname)" "${SLURM_JOB_ID:-local}" "${CUDA_VISIBLE_DEVICES:-unset}"
    printf 'LD_LIBRARY_PATH=%s\nLD_PRELOAD=%s\n' "${LD_LIBRARY_PATH:-unset}" "${LD_PRELOAD:-unset}"
    command -v nvidia-smi || true
    if [[ -r /proc/driver/nvidia/version ]]; then cat /proc/driver/nvidia/version; fi
    nvidia-smi
    printf 'normal_nvidia_smi_exit=%s\n' "$?"
    if [[ -x /usr/bin/nvidia-smi ]]; then
        env -u LD_LIBRARY_PATH -u LD_PRELOAD -u LD_AUDIT /usr/bin/nvidia-smi
        printf 'system_binary_without_ld_overrides_exit=%s\n' "$?"
    fi
}

probe_nvml before_project_environment
diagnostic_python="$(command -v python3.12 || command -v python3)"
"$diagnostic_python" scripts/cluster/probe_nvml.py --output "logs/nvml-${SLURM_JOB_ID}-before.json"
if [[ -f cluster.env ]]; then source ./cluster.env; fi
export CLUSTER_REQS="$PROJECT_ROOT/requirements-cluster.txt"
# Deliberately do not source job_init.sh: its failing nvidia-smi is what we diagnose.
source scripts/cluster/setup_runtime.sh
runtime_status=$?
printf '\nruntime_setup_exit=%s\n' "$runtime_status"
if [[ "$runtime_status" -ne 0 ]]; then exit "$runtime_status"; fi
probe_nvml after_project_environment
python scripts/cluster/probe_nvml.py --scan --output "logs/nvml-${SLURM_JOB_ID}-after.json"
python - <<'PY'
import torch
print('torch_version=', torch.__version__, flush=True)
print('torch_cuda_build=', torch.version.cuda, flush=True)
print('cuda_available=', torch.cuda.is_available(), flush=True)
if not torch.cuda.is_available():
    raise SystemExit(1)
print('gpu=', torch.cuda.get_device_name(0), flush=True)
x = torch.ones((16, 16), device='cuda', dtype=torch.bfloat16)
value = (x @ x).sum().item()
torch.cuda.synchronize()
assert value == 4096.0, value
print('small_bf16_cuda_operation=OK', flush=True)
PY
printf 'torch_kernel_probe_exit=%s\n' "$?"
python scripts/cluster/preflight.py
printf 'full_project_preflight_exit=%s\n' "$?"
env -u LD_LIBRARY_PATH -u LD_PRELOAD -u LD_AUDIT python scripts/cluster/preflight.py
printf 'clean_library_environment_preflight_exit=%s\n' "$?"
printf '\nDiagnostic completed; read the individual statuses above. No model weights were loaded.\n'
