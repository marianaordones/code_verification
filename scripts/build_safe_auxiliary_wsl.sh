#!/usr/bin/env bash
# Run in WSL using the Python where z3-solver 4.12.5.0 is already installed.
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
python_bin="${PYTHON_BIN:-python3}"
"$python_bin" -c 'import z3; assert z3.get_version() == (4,12,5,0), "Expected z3-solver==4.12.5.0"; print("Z3:", z3.get_full_version())'
deps="$PWD/.cluster/aux-python"
export PYTHONPATH="$deps:$PWD${PYTHONPATH:+:$PYTHONPATH}"
if ! "$python_bin" -c 'import tokenizers; assert tokenizers.__version__ == "0.21.1"' >/dev/null 2>&1; then
    echo 'Installing tokenizer-only dependency into .cluster/aux-python (no venv, GPU or model weights).'
    "$python_bin" -m pip install --target "$deps" --upgrade --no-deps 'tokenizers==0.21.1'
fi
export TOKENIZERS_PARALLELISM=false
"$python_bin" -m auxiliary_sft.build "$@"
