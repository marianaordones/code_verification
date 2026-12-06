#!/usr/bin/env bash
# Opt-in, process-local loader selection. Never modifies system driver files.
NVML_USER_SHIM=""
case "${NVML_CLEAN_ENV:-0}" in
    0) ;;
    1)
        unset LD_LIBRARY_PATH LD_PRELOAD LD_AUDIT
        echo 'NVML override: removed inherited LD_LIBRARY_PATH/LD_PRELOAD/LD_AUDIT'
        ;;
    *) echo 'NVML_CLEAN_ENV must be 0 or 1' >&2; return 24 ;;
esac

if [[ -n "${NVML_LIBRARY_FILE:-}" ]]; then
    case "$NVML_LIBRARY_FILE" in
        /*/libnvidia-ml.so*) ;;
        *) echo 'NVML_LIBRARY_FILE must be an absolute libnvidia-ml.so* file path' >&2; return 24 ;;
    esac
    nvml_user_library="$(realpath -- "$NVML_LIBRARY_FILE")" || return 24
    [[ -s "$nvml_user_library" && "$nvml_user_library" != */stubs/* ]] || {
        echo 'NVML candidate is missing, empty, or a linker stub' >&2; return 24;
    }
    # Only the chosen NVML is redirected; do not prepend an entire CUDA/Conda
    # directory which might also replace libcuda/libstdc++ and unrelated libraries.
    NVML_USER_SHIM="$(mktemp -d "/tmp/verus-nvml-${SLURM_JOB_ID:-local}-XXXXXXXX")" || return 24
    ln -s -- "$nvml_user_library" "$NVML_USER_SHIM/libnvidia-ml.so.1" || return 24
    ln -s -- libnvidia-ml.so.1 "$NVML_USER_SHIM/libnvidia-ml.so" || return 24
    export LD_LIBRARY_PATH="$NVML_USER_SHIM${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    echo "NVML override: selected existing library $nvml_user_library"
fi

nvml_user_cleanup() {
    if [[ -n "${NVML_USER_SHIM:-}" && "$NVML_USER_SHIM" == /tmp/verus-nvml-* && -d "$NVML_USER_SHIM" && ! -L "$NVML_USER_SHIM" ]]; then
        rm -f -- "$NVML_USER_SHIM/libnvidia-ml.so.1" "$NVML_USER_SHIM/libnvidia-ml.so"
        rmdir -- "$NVML_USER_SHIM" 2>/dev/null || true
    fi
}

nvml_user_install_smi_wrapper() {
    [[ -n "${NVML_SMI_BIN:-}" ]] || return 0
    [[ "$NVML_SMI_BIN" == /*/nvidia-smi && -x "$NVML_SMI_BIN" ]] || {
        echo 'NVML_SMI_BIN must name an existing absolute nvidia-smi executable' >&2; return 24;
    }
    printf '#!/usr/bin/env bash\nexec %q "$@"\n' "$NVML_SMI_BIN" > "$1/nvidia-smi"
    chmod +x "$1/nvidia-smi"
    echo "NVML override: nvidia-smi executable $NVML_SMI_BIN"
}
