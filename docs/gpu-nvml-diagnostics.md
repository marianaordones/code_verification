# Diagnose NVML without restarting the node or loading a model

`Driver/library version mismatch` reports an incompatible userspace NVML and
loaded kernel driver. A Slurm RUNNING job does not prove its GPU is working;
another program may also use a different executable/library, have loaded older
libraries before an update, or use CUDA without the same NVML calls. The report
separates these hypotheses rather than assuming the entire node is unusable.

Primary references:

- NVIDIA NVML interface: https://docs.nvidia.com/deploy/nvml-api/latest/nvml-api-reference.html
- Driver/library mismatch: https://ubuntu.com/server/docs/how-to/graphics/install-nvidia-drivers/
- vLLM 0.8.5 NVML usage: https://github.com/vllm-project/vllm/blob/v0.8.5/vllm/platforms/cuda.py

## Files to update

- scripts/submit_gpu_nvml_diagnostic.sh
- scripts/slurm/diagnose_gpu_nvml.slurm
- scripts/cluster/probe_nvml.py
- scripts/cluster/nvml_user_overrides.sh
- scripts/cluster/setup_runtime.sh

The runtime changes are opt-in; without the variables below normal experiment
initialization is unchanged. The prepared feedback-control dataset does not
need rebuilding. No system library, driver, package cache or model is replaced.

## Run a small diagnostic

From the repository root on the cluster:

```bash
bash scripts/submit_gpu_nvml_diagnostic.sh A100
```

To inspect an allocation of the L40S type instead:

```bash
bash scripts/submit_gpu_nvml_diagnostic.sh L40S
```

Each job requests one GPU, high_performance/high, two CPUs, 4G RAM and 10 minutes.
No node is pinned. It measures NVML before/after project environment setup,
queries the loaded kernel version, captures loader resolution and installed
library candidates, tests a tiny BF16 CUDA multiplication, and runs the existing
project preflight normally and without LD overrides. No model weights are loaded.
Expected diagnostic failures do not prevent subsequent tests. Slurm COMPLETED
only means the diagnostic finished; inspect each reported status.

Files (replace JOB_ID with the submitted ID):

```text
logs/gpu-nvml-check-JOB_ID.out
logs/gpu-nvml-check-JOB_ID.err
logs/nvml-JOB_ID-before.json
logs/nvml-JOB_ID-after.json
```

The JSON includes actual mapped NVML paths, the kernel driver text, nvidia-smi
executable choices, init return codes, ldconfig entries, and exact-library tests.
It logs only relevant environment paths, not a dump of secrets/token variables.
Candidate libraries are probed in separate short-lived processes; linker stubs
are excluded. No reset/unload/reboot or root privileges are used.

## Interpret and try a matching workaround

| Observation | Interpretation / next action |
|---|---|
| Normal fails, without_ld_overrides passes | An inherited LD path/preload/audit may select the wrong library; try clean mode |
| PATH binary fails but /usr/bin/nvidia-smi passes under the same environment | Prefer the system executable |
| Default NVML fails, an exact installed library initializes with code 0 | A process-local NVML shim may work; confirm project preflight afterwards |
| Tiny CUDA operation passes, vLLM preflight fails | Working PyTorch CUDA does not establish that vLLM's NVML-dependent initialization works |
| Clean and all installed candidates fail with code 18 | Likely no usable userspace NVML among scanned files; administrator needs to align driver components |

First test a workaround with another diagnostic job. For clean mode:

```bash
NVML_CLEAN_ENV=1 bash scripts/submit_gpu_nvml_diagnostic.sh A100
```

For the system binary, only if the report identifies a different problematic
PATH binary:

```bash
NVML_SMI_BIN=/usr/bin/nvidia-smi bash scripts/submit_gpu_nvml_diagnostic.sh A100
```

For an existing NVML file explicitly reported as working, substitute its REAL
absolute path; do not paste this placeholder:

```bash
NVML_CLEAN_ENV=1 NVML_LIBRARY_FILE=/absolute/path/to/working/libnvidia-ml.so.VERSION \
  bash scripts/submit_gpu_nvml_diagnostic.sh A100
```

The helper creates a private node-local directory containing only NVML symlinks,
so it does not prepend an entire directory of unrelated CUDA/Conda libraries.
Cleanup removes only those links and the empty private directory. The system
installation is untouched. This cannot fix a kernel mismatch if no compatible
userspace library is available.

When normal-after-setup nvidia-smi AND full project preflight pass with the
chosen override, try ONE experiment arm, e.g. clean mode:

```bash
NVML_CLEAN_ENV=1 bash scripts/submit_solver_needs_feedback_controls.sh --arm correct
```

Use the same confirmed override for the other arms. Do not blindly remove GPU
checks: vLLM uses NVML beyond the initial nvidia-smi. Do not install arbitrary
CUDA/torch/pynvml versions to address this driver handshake error. If kernel
components need reloading/rebooting, coordinate with the administrator, including
other users' active jobs.
