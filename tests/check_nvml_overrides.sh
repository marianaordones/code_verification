#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
unset NVML_LIBRARY_FILE NVML_SMI_BIN NVML_CLEAN_ENV
export LD_LIBRARY_PATH=/example/library
source scripts/cluster/nvml_user_overrides.sh
[[ "$LD_LIBRARY_PATH" == /example/library ]]
export NVML_CLEAN_ENV=1 LD_PRELOAD=/example/preload.so LD_AUDIT=/example/audit.so
source scripts/cluster/nvml_user_overrides.sh
[[ -z "${LD_LIBRARY_PATH:-}${LD_PRELOAD:-}${LD_AUDIT:-}" ]]
export NVML_LIBRARY_FILE=relative/libnvidia-ml.so.1
if source scripts/cluster/nvml_user_overrides.sh; then
    echo 'Expected an invalid-library-path failure' >&2; exit 1
else
    [[ "$?" == 24 ]]
fi
unset NVML_LIBRARY_FILE
echo 'NVML overrides: default unchanged, clean mode and invalid-path rejection OK'
