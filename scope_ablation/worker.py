"""Isolated historical-style OnClause replay, with a larger audited reservoir."""
import argparse
import json
from pathlib import Path
import time

from baseline.storage import digest, read_json, write_json, write_text
from diagnostics.z3_internals import identity
from diagnostics.z3_probe import snapshots, head


def collect(query, output, context):
    output.mkdir(parents=True, exist_ok=True)
    report = {'status': 'unavailable', 'timeout_ms': 5000, 'callback_errors': 0,
              'instantiations_observed': 0, 'instantiations_by_exact_formula': {},
              'instantiations_by_outer_qid': {}, 'storage_omissions': 0}
    groups, retained = {}, 0
    try:
        report['z3'] = identity()
        import z3
        from diagnostics.z3_feedback_pilot import inventory, clean_qid
        checks = list(snapshots(query.read_text(encoding='utf-8')))
        if len(checks) != 1 or head(checks[0][1]) != 'check-sat':
            raise ValueError('Only one plain check-sat is supported')
        solver = z3.Solver()
        solver.from_string(checks[0][0]); solver.set(timeout=5000)
        write_json(output/'input-quantifiers.json', inventory(solver.assertions(), z3))

        def callback(hint, dependencies, clause):
            nonlocal retained
            try:
                if not z3.is_app(hint) or str(hint.decl().name()) != 'inst': return
                quant = hint.arg(0)
                if not z3.is_quantifier(quant): return
                report['instantiations_observed'] += 1
                formula = quant.sexpr(); sha = digest(formula.encode())
                exact = report['instantiations_by_exact_formula']
                exact[sha] = exact.get(sha, 0) + 1
                qid = clean_qid(quant.qid())
                if qid:
                    counts = report['instantiations_by_outer_qid']
                    counts[qid] = counts.get(qid, 0) + 1
                if formula not in groups:
                    if len(groups) >= 4096:
                        report['storage_omissions'] += 1; return
                    groups[formula] = []
                events = groups[formula]
                if len(events) >= 5: return
                event = {'quantifier_smt': formula,
                    'binding_terms_callback_order': [a.sexpr() for child in hint.children()
                        if z3.is_app(child) and str(child.decl().name()) == 'bind' for a in child.children()],
                    'clause_literals_smt': [a.sexpr() for a in clause]}
                size = len(json.dumps(event).encode())
                if size > 64000 or retained + size > 64*1024**2:
                    report['storage_omissions'] += 1
                elif event not in events:
                    events.append(event); retained += size
            except Exception:
                report['callback_errors'] += 1

        hook = z3.OnClause(solver, callback)
        started = time.perf_counter(); result = solver.check()
        report.update(status='completed', result=str(result), check_seconds=time.perf_counter()-started,
            reason_unknown=solver.reason_unknown() if result == z3.unknown else None,
            statistics={key:value for key,value in solver.statistics()})
        assert hook is not None
    except Exception as error:
        report['error'] = str(error)
    events = [e for rows in groups.values() for e in rows]
    report['instantiations_saved'] = len(events)
    write_text(output/'instantiations.jsonl', ''.join(json.dumps(e)+'\n' for e in events))
    write_json(output/'report.json', report)
    return 0 if report['status'] == 'completed' else 1


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--query', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--context', type=Path, required=True)
    a = p.parse_args()
    raise SystemExit(collect(a.query, a.output, read_json(a.context)))
