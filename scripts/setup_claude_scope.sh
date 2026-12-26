#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source "$HOME/.cargo/env"
scope_commit=665f9263c6102ff63494dafb39976d015c675951
export_hash="$(cat tools/claude_smt_scope_export/Cargo.toml tools/claude_smt_scope_export/src/main.rs | sha256sum | cut -c1-20)"
build="$PWD/.local-tools/smt-scope/$scope_commit-$export_hash"
mkdir -p "$build"
exec 8>"$build/build.lock"
flock 8
if [[ ! -s "$build/scope-feedback-export" || ! -s "$build/build.json" ]]; then
    if [[ ! -s "$build/source.tgz" ]]; then
        curl --fail --location --retry 2 "https://codeload.github.com/viperproject/smt-scope/tar.gz/$scope_commit" -o "$build/source.tgz.partial"
        mv "$build/source.tgz.partial" "$build/source.tgz"
    fi
    tar -xzf "$build/source.tgz" -C "$build"
    mkdir -p "$build/exporter"
    mkdir -p "$build/smt-scope-lib"
    cp -a "$build/smt-scope-$scope_commit/smt-scope-lib/." "$build/smt-scope-lib/"
    cp "$build/smt-scope-$scope_commit/README.md" "$build/README.md"
    cp tools/claude_smt_scope_export/Cargo.toml "$build/exporter/Cargo.toml"
    cp -a tools/claude_smt_scope_export/src "$build/exporter/"
    export CARGO_TARGET_DIR="$PWD/.local-tools/smt-scope/target" CARGO_BUILD_JOBS=2
    rustup run 1.93.0 cargo build --release --manifest-path "$build/exporter/Cargo.toml"
    cp "$CARGO_TARGET_DIR/release/scope-feedback-export" "$build/scope-feedback-export.partial"
    mv "$build/scope-feedback-export.partial" "$build/scope-feedback-export"
    cp "$build/exporter/Cargo.lock" "$build/Cargo.lock"
    baseline_root="${CLAUDE_SCOPE_BASELINE_ROOT:-$HOME/projects/code_verification}"
    "$baseline_root/.venv/bin/python" - "$build" "$scope_commit" <<'PY'
import json
from pathlib import Path
import sys
from baseline.storage import digest, write_json
from baseline.provenance import file_hashes
build, commit = Path(sys.argv[1]), sys.argv[2]
write_json(build / 'build.json', {'scope_commit': commit,
    'sources': {name: digest((build / relative).read_bytes()) for name, relative in (
        ('tools/claude_smt_scope_export/Cargo.toml', 'exporter/Cargo.toml'),
        ('tools/claude_smt_scope_export/src/main.rs', 'exporter/src/main.rs'))},
    'binary_sha256': digest((build / 'scope-feedback-export').read_bytes()),
    'cargo_lock_sha256': digest((build / 'Cargo.lock').read_bytes())})
PY
fi
ln -sfn "$build/scope-feedback-export" .local-tools/smt-scope-exporter
flock -u 8
exec 8>&-
echo "SMT Scope exporter ready: $build/scope-feedback-export"
bash scripts/run_claude_scope.sh selftest
