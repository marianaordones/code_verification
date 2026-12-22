#!/usr/bin/env bash
# Run in Linux/WSL; pass --z3 /absolute/path/to/z3 and optional pilot arguments.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-${HOME}/.cache/code-verification-scope-metrics}"
cargo build --release --locked --manifest-path "$ROOT/tools/smt_scope_metrics/Cargo.toml"
exec python3 "$ROOT/scripts/pilot_smt_scope_metrics.py" \
  --exporter "$CARGO_TARGET_DIR/release/scope-metrics-pilot" "$@"
