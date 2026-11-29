#!/usr/bin/env bash
# Source after staging Solver Needs/Rust. Executables and targets stay on native scratch.
scope_commit=665f9263c6102ff63494dafb39976d015c675951
scope_export_hash="$(cat tools/smt_scope_export/Cargo.toml tools/smt_scope_export/src/main.rs | sha256sum | cut -c1-20)"
scope_cache="$PROJECT_ROOT/.cluster/smt-scope/$scope_commit-$scope_export_hash"
mkdir -p "$scope_cache"
exec 8>"$scope_cache/build.lock"
flock 8
scope_work="$NATIVE_WORKSPACE/smt-scope-build"
mkdir -p "$scope_work"
if [[ ! -s "$scope_cache/scope-feedback-export" ]]; then
    curl --fail --location --retry 3 "https://codeload.github.com/viperproject/smt-scope/tar.gz/$scope_commit" -o "$scope_work/source.tgz"
    tar -xzf "$scope_work/source.tgz" -C "$scope_work"
    cp -a "$scope_work/smt-scope-$scope_commit/smt-scope-lib" "$scope_work/smt-scope-lib"
    cp "$scope_work/smt-scope-$scope_commit/README.md" "$scope_work/README.md"
    cp -a tools/smt_scope_export "$scope_work/exporter"
    export CARGO_TARGET_DIR="$scope_work/target"
    rustup run 1.93.0 cargo build --release --manifest-path "$scope_work/exporter/Cargo.toml"
    cp "$scope_work/target/release/scope-feedback-export" "$scope_cache/scope-feedback-export.partial"
    mv "$scope_cache/scope-feedback-export.partial" "$scope_cache/scope-feedback-export"
    cp "$scope_work/exporter/Cargo.lock" "$scope_cache/Cargo.lock"
fi
cp "$scope_cache/scope-feedback-export" "$scope_work/scope-feedback-export"
chmod 700 "$scope_work/scope-feedback-export"
export SMT_SCOPE_EXPORTER="$scope_work/scope-feedback-export"
flock -u 8
exec 8>&-
echo "SMT Scope commit=$scope_commit exporter=$SMT_SCOPE_EXPORTER"
