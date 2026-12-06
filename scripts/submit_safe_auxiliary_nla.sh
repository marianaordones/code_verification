#!/usr/bin/env bash
# Reuse the strict, three-field NLA evaluator, not auxiliary_eval's optional schema.
set -Eeuo pipefail
cd "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
source_study="results/safe-aux-eval-v2/solver-needs"
adapter="results/safe-aux-sft-v2/adapter"
output="results/safe-aux-nla-required-v1"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --source) source_study="${2:?source required}"; shift 2 ;;
        --adapter) adapter="${2:?adapter required}"; shift 2 ;;
        --output) output="${2:?output required}"; shift 2 ;;
        -h|--help) echo 'Usage: bash scripts/submit_safe_auxiliary_nla.sh [--source AUX_SOLVER_NEEDS_STUDY] [--adapter PATH] [--output NEW_STUDY]'; exit 0 ;;
        *) echo "Unknown argument: $1" >&2; exit 2 ;;
    esac
done
# No solver, model loading, or package installation on the login node.
"${PYTHON_BIN:-python3}" - "$source_study" <<'PY'
import ast, json, sys
from pathlib import Path
root = Path(sys.argv[1])
plan = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
if plan['benchmark'] != 'solver-needs' or len(plan['tasks']) != 462 or plan.get('proposals') != 3:
    raise SystemExit('Expected the original 462-task, three-proposal auxiliary evaluation.')
if len({t['id'] for t in plan['tasks']}) != 462:
    raise SystemExit('Duplicate source task IDs.')
selected = [t for t in plan['tasks'] if t['category'] == 'NLA']
if len(selected) != 107 or any(t['status'] != 'eligible' for t in selected):
    raise SystemExit('Expected exactly 107 eligible NLA tasks.')
# The existing strict evaluator reproduces seeds using the original task index.
if any(t.get('seed_index', i) != i for i, t in enumerate(plan['tasks'])):
    raise SystemExit('Source seed indices differ from task order; do not silently change seeds.')
module = ast.parse(Path('sft_eval/__main__.py').read_text(encoding='utf-8'))
config = next(ast.literal_eval(node.value) for node in module.body
              if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'CONFIG' for t in node.targets))
if plan['config'] != config:
    raise SystemExit('Source inference/feedback configuration differs from the current evaluator.')
print('Validated 107 NLA tasks; original seed indices and configuration preserved.')
PY
exec bash scripts/submit_safe_multiedit_nla.sh \
    --source "$source_study" --adapter "$adapter" --output "$output"
