#!/usr/bin/env python3
"""Local, bounded SMT Scope availability/timing pilot. No LLM or Verus calls.

Run under Linux/WSL. Requires a Z3 4.12.5 executable and the Rust exporter.
Traces are generated in native scratch; only reports are written to --output.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import resource
import shutil
import statistics
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (3 * 1024**3, 3 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (128 * 1024**2, 128 * 1024**2))


def run(command, wall_seconds, cwd):
    started = time.perf_counter()
    try:
        p = subprocess.run(command, capture_output=True, text=True, cwd=cwd,
                           timeout=wall_seconds, preexec_fn=limits)
        out = p.stdout
        return {"seconds": time.perf_counter() - started, "returncode": p.returncode,
                "result": next((s for s in out.splitlines() if s in ("sat", "unsat", "unknown")), None),
                "solver_errors": [s for s in out.splitlines() if s.startswith('(error')],
                "stdout": out[-16000:], "stderr": p.stderr[-16000:], "wall_timeout": False}
    except subprocess.TimeoutExpired:
        return {"seconds": time.perf_counter() - started, "returncode": None,
                "result": None, "wall_timeout": True}
    except OSError as error:
        return {"seconds": time.perf_counter() - started, "returncode": None,
                "result": None, "wall_timeout": False, "launch_error": str(error)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--z3', required=True, type=Path)
    ap.add_argument('--exporter', required=True, type=Path)
    ap.add_argument('--output', type=Path, default=ROOT/'analysis/smt-scope-metrics-pilot')
    ap.add_argument('--timeout-ms', type=int, default=2000)
    ap.add_argument('--repeats', type=int, default=2)
    args = ap.parse_args()
    if args.repeats < 1 or args.timeout_ms < 1:
        ap.error('repeats and timeout-ms must be positive')
    args.output.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix='scope-metrics-'))
    controls = {
        'ground_unsat': '(declare-const a Int)\n(assert (> a 0))\n(assert (< a 0))\n(check-sat)\n',
        'one_instantiation': '''(set-option :auto_config false)
(set-option :smt.mbqi false)
(declare-sort U 0)
(declare-fun P (U) Bool)
(declare-fun Q (U) Bool)
(declare-const a U)
(assert (forall ((x U)) (! (=> (P x) (Q x)) :pattern ((P x)) :qid user_candidate_rule)))
(assert (P a))
(assert (not (Q a)))
(check-sat)
''',
    }
    cases = []
    for name, text in controls.items():
        path = scratch/f'{name}.smt2'
        path.write_text(text)
        cases.append((name, path, 'control'))
    cases.append(('paper_running_example', ROOT/'references/smt-scope/test-smtlib/custom/paper/running_example.smt2', 'upstream_example'))
    for i in (0, 1):
        path = ROOT/f'analysis/exact-smt-extraction-examples/input-{i:02}/query-0000.smt2'
        if path.exists():
            cases.append((f'verus_query_{i}', path, 'saved_real_query'))
    rows = []
    for name, source, kind in cases:
        case_dir = args.output/name
        case_dir.mkdir(exist_ok=True)
        # Native scratch avoids /mnt/c trace-I/O overhead. Freeze exact input.
        query = scratch/f'{name}.smt2'
        query.write_bytes(source.read_bytes())
        (case_dir/'input.smt2').write_bytes(query.read_bytes())
        row = {'id': name, 'kind': kind, 'query_sha256': hashlib.sha256(query.read_bytes()).hexdigest(),
               'query_bytes': query.stat().st_size, 'runs': [], 'exports': []}
        for repeat in range(args.repeats):
            for mode in ('baseline', 'proof_only', 'trace_proof'):
                trace = scratch/f'{name}-{repeat}.log'
                command = [str(args.z3), f'timeout={args.timeout_ms}']
                if mode != 'baseline':
                    command.append('proof=true')
                if mode == 'trace_proof':
                    command.extend(['trace=true', f'trace-file-name={trace}'])
                command.append(str(query))
                result = run(command, 10 + args.timeout_ms/1000, scratch)
                result.update(mode=mode, repeat=repeat, command=command)
                if mode == 'trace_proof':
                    result.update(trace_bytes=trace.stat().st_size if trace.exists() else 0,
                                  trace_path=str(trace))
                row['runs'].append(result)
                if mode == 'trace_proof' and trace.exists():
                    for skip in (False, True):
                        output = case_dir/f'metrics-{repeat}{"-no-loops" if skip else ""}.json'
                        if output.exists():
                            output.unlink()
                        cmd = [str(args.exporter), str(trace), str(output)]
                        if skip:
                            cmd.append('--skip-loops')
                        exported = run(cmd, 30, scratch)
                        exported.update(repeat=repeat, skip_loops=skip, output=str(output))
                        if output.exists():
                            data = json.loads(output.read_text())
                            ids = {q['id'] for q in data['quantifiers']}
                            exported['all_behaviour_ids_resolved'] = all(
                                q in ids for b in data['problem_behaviours'] for q in b['quantifier_ids'])
                            exported['counts_match'] = sum(q['metrics']['observed_instantiation_events']
                                for q in data['quantifiers']) == sum(data['aggregate'][key] for key in (
                                    'ematching_quantifier_events', 'mbqi_events', 'axiom_events'))
                        row['exports'].append(exported)
                    if repeat == 0:
                        archive = case_dir/'trace-0.log.gz'
                        with trace.open('rb') as src, gzip.open(archive, 'wb') as dst:
                            shutil.copyfileobj(src, dst)
                        row['representative_trace_archive'] = str(archive)
        rows.append(row)
        (args.output/'report.json').write_text(json.dumps({'cases': rows, 'scratch': str(scratch)}, indent=2))
        print('Completed', name, flush=True)
    report = {'z3_version': subprocess.check_output([str(args.z3),'--version'], text=True).strip(),
              'scope_commit': subprocess.check_output(['git','-C',str(ROOT/'references/smt-scope'),'rev-parse','HEAD'], text=True).strip(),
              'timeout_ms': args.timeout_ms, 'repeats': args.repeats, 'scratch': str(scratch), 'cases': rows}
    (args.output/'report.json').write_text(json.dumps(report, indent=2))
    lines = ['# Local SMT Scope metrics pilot', '',
             'No LLM inference or Verus execution. Diagnostic Z3 replays with a fixed solver timeout.', '',
             '| Case | Baseline s | Proof-only s | Trace+proof s | Trace MiB | Export s | Behaviours |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        times = [statistics.mean(x['seconds'] for x in r['runs'] if x['mode'] == m)
                 for m in ('baseline','proof_only','trace_proof')]
        traces = [x['trace_bytes']/1024**2 for x in r['runs'] if x['mode']=='trace_proof']
        successful = [e for e in r['exports'] if not e['skip_loops'] and e['returncode']==0]
        export = statistics.mean(e['seconds'] for e in successful) if successful else None
        d = json.loads(Path(successful[0]['output']).read_text()) if successful else {}
        lines.append(f'| {r["id"]} | {times[0]:.4f} | {times[1]:.4f} | {times[2]:.4f} | '
                     f'{statistics.mean(traces):.3f} | {export if export is not None else "FAILED"} | '
                     f'{len(d.get("problem_behaviours", []))} |')
    lines += ['', 'Compilation/setup time is excluded. Two repetitions are a pilot, not a performance benchmark.',
              'A zero multiplicativity is the upstream sentinel for no counted matching inputs; it is not proof of absence of fan-out.',
              'Average cost is structural attribution, not elapsed seconds. Formulas use bounded display (depth 12; 4096 bytes).',
              'See report.json for raw outputs, return codes, result concordance, trace paths, and checks.']
    (args.output/'report.md').write_text('\n'.join(lines)+'\n')


if __name__ == '__main__':
    main()
