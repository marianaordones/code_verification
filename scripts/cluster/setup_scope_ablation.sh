#!/usr/bin/env bash
# Source after stage_solver_needs.sh; build once, execute from native scratch.
scope_commit=665f9263c6102ff63494dafb39976d015c675951
scope_hash="$(cat tools/smt_scope_ablation_export/Cargo.toml tools/smt_scope_ablation_export/Cargo.lock tools/smt_scope_ablation_export/src/main.rs | sha256sum | cut -c1-20)"
scope_cache="$PROJECT_ROOT/.cluster/scope-ablation/$scope_commit-$scope_hash"
scope_work="${NATIVE_WORKSPACE:?}/scope-ablation-build"
mkdir -p "$scope_cache" "$scope_work"
exec 8>"$scope_cache/build.lock"
flock 8
if [[ ! -s "$scope_cache/scope-ablation-export" ]]; then
    echo 'Building the bounded SMT Scope metrics exporter' >&2
    curl --fail --location --retry 3 "https://codeload.github.com/viperproject/smt-scope/tar.gz/$scope_commit" -o "$scope_work/source.tgz"
    tar -xzf "$scope_work/source.tgz" -C "$scope_work"
    cp -a "$scope_work/smt-scope-$scope_commit/smt-scope-lib" "$scope_work/smt-scope-lib"
    cp "$scope_work/smt-scope-$scope_commit/README.md" "$scope_work/README.md"
    cp -a tools/smt_scope_ablation_export "$scope_work/exporter"
    python - "$scope_work/exporter/Cargo.toml" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1])
p.write_text(p.read_text().replace('../../references/smt-scope/smt-scope-lib','../smt-scope-lib'))
PY
    CARGO_TARGET_DIR="$scope_work/target" rustup run 1.93.0 cargo build --release --locked --manifest-path "$scope_work/exporter/Cargo.toml"
    cp "$scope_work/target/release/scope-ablation-export" "$scope_cache/scope-ablation-export.partial"
    mv "$scope_cache/scope-ablation-export.partial" "$scope_cache/scope-ablation-export"
fi
cp "$scope_cache/scope-ablation-export" "$scope_work/scope-ablation-export"
chmod 700 "$scope_work/scope-ablation-export"
export SMT_SCOPE_METRICS_EXPORTER="$scope_work/scope-ablation-export"
flock -u 8
exec 8>&-
echo "SMT Scope metrics exporter=$SMT_SCOPE_METRICS_EXPORTER commit=$scope_commit"
