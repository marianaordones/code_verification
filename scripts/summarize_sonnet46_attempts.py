"""Cumulative success through proposals 2 and 3; no model or verifier calls."""
import contextlib
import io

from baseline.storage import read_json, write_json, write_text
from scripts.summarize_sonnet46_100 import main as overview
from scripts.run_sonnet46_new25_120s import IDS as NEW25
from scripts.run_sonnet46_final25_120s import IDS as FINAL25
from verusbench_sonnet46 import __main__ as study
from pathlib import Path


def main():
    with contextlib.redirect_stdout(io.StringIO()):
        overview()
    output = study.ROOT / 'results/verusbench-sonnet46-100-overview'
    rows = read_json(output / 'overview.json')['rows']
    for row in rows:
        root = Path(row['source'])
        p = root / 'shared' / row['id'] / 'task.json'
        first = read_json(p) if p.exists() else None
        row['first_completed'] = first is not None
        row['shared_success'] = bool(first and first['success'])
        for arm in study.vb.ARMS:
            p = root / arm / row['id'] / 'task.json'
            task = read_json(p) if p.exists() else None
            attempts = task.get('attempts', []) if task else []
            row[arm + '_at2'] = sum(bool(a['success'] and a['attempt'] == 2) for a in attempts)
            row[arm + '_at3'] = sum(bool(a['success'] and a['attempt'] == 3) for a in attempts)
    groups = [('Original 38 (legacy)', [r['id'] for r in rows if r['policy'].startswith('legacy')]),
              ('First 50, including completions', read_json(study.SELECTION)['ids']),
              ('Next 25', NEW25), ('Final 25', FINAL25),
              ('Last 50, uniform 120s', NEW25 + FINAL25), ('All 100, mixed policies', [r['id'] for r in rows])]
    summaries = []
    lines = ['| Group | N | Shared first successes | With: through 2 | Without: through 2 | With: through 3 | Without: through 3 | Pending in either arm |',
             '|---|---|---|---|---|---|---|---|']
    for name, ids in groups:
        part = [r for r in rows if r['id'] in ids]
        shared = sum(r['shared_success'] for r in part)
        summary = {'group': name, 'n': len(part), 'shared_successes': shared,
                   'repair_candidates': sum(r['first_completed'] and not r['shared_success'] and not r['initially_verified'] for r in part),
                   'pending': sum(any(r[a] == 'pending' for a in study.vb.ARMS) for r in part)}
        for arm in study.vb.ARMS:
            at2 = sum(r[arm + '_at2'] for r in part)
            at3 = sum(r[arm + '_at3'] for r in part)
            summary[arm] = {'repair_at2': at2, 'repair_at3': at3,
                            'through2': shared + at2, 'through3': shared + at2 + at3}
        summaries.append(summary)
        a, b = (summary[arm] for arm in study.vb.ARMS)
        lines.append(f"| {name} | {len(part)} | {shared} | {a['through2']} | {b['through2']} | {a['through3']} | {b['through3']} | {summary['pending']} |")
    write_json(output / 'attempts.json', {'summaries': summaries, 'rows': rows})
    write_text(output / 'attempts.md', '\n'.join(lines) + '\n')
    print('\n'.join(lines))
    for summary in summaries:
        print(summary)


if __name__ == '__main__':
    main()
