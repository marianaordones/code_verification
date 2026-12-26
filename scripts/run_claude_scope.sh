#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
baseline_root="${CLAUDE_SCOPE_BASELINE_ROOT:-$HOME/projects/code_verification}"
source "$baseline_root/.venv/bin/activate"
source "$HOME/.cargo/env"
export PATH="$HOME/.local/bin:$PATH"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export USE_TORCH=0 USE_TF=0 TOKENIZERS_PARALLELISM=false
export HF_HUB_OFFLINE=1
export VB_VERUS_BIN="${VB_VERUS_BIN:-$baseline_root/.local-tools/verusbench/verus/verus}"
export VB_Z3_BIN="${VB_Z3_BIN:-$baseline_root/.local-tools/verusbench/verus/z3}"
export VB_LYNETTE_BIN="${VB_LYNETTE_BIN:-$baseline_root/.local-tools/verusbench/lynette}"
export CLAUDE_SCOPE_OVERVIEW="${CLAUDE_SCOPE_OVERVIEW:-$baseline_root/results/verusbench-sonnet46-150-overview/overview.json}"
if [[ -z "${SMT_SCOPE_EXPORTER:-}" && -e .local-tools/smt-scope-exporter ]]; then
    export SMT_SCOPE_EXPORTER="$(readlink -f .local-tools/smt-scope-exporter)"
fi
python -u -m claude_scope "$@"
