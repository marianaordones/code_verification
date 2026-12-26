"""Read saved results only; preserve resource-policy cohorts and exclusions."""
import contextlib
import io
from pathlib import Path

from baseline.storage import read_json, write_json, write_text
from scripts.summarize_sonnet46_100 import main as summarize100
from scripts import run_sonnet46_remaining50_120s as batch


def main():
    with contextlib.redirect_stdout(io.StringIO()):
        summarize100()
    results = batch.study.ROOT / 'results'
    rows = read_json(results / 'verusbench-sonnet46-100-overview/overview.json')['rows']
    for task in batch.IDS:
        root = batch.DEFAULT
        ready_path = root / 'inputs' / task / 'ready.json'
        ready = read_json(ready_path) if ready_path.exists() else {}
        first_path = root / 'shared' / task / 'task.json'
        first = read_json(first_path) if first_path.exists() else None
        row = {'id': task, 'source': str(root), 'policy': 'bounded 120s, remaining50',
               'ineligible': ready.get('eligible') is False,
               'exclusion_reason': ready.get('exclusion_reason'),
               'initially_verified': bool(first and first.get('initially_verified'))}
        for arm in batch.study.vb.ARMS:
            path = root / arm / task / 'task.json'
            row[arm] = ('ineligible' if row['ineligible'] else 'excluded' if row['initially_verified'] else
                        'success' if first and first['success'] else
                        ('success' if read_json(path)['success'] else 'failed') if first and path.exists() else 'pending')
        rows.append(row)
    if len(rows) != 150 or len({r['id'] for r in rows}) != 150:
        raise ValueError('Expected 150 distinct benchmark IDs')
    for row in rows:
        root = Path(row['source'])
        p = root / 'shared' / row['id'] / 'task.json'
        first = read_json(p) if p.exists() else None
        for arm in batch.study.vb.ARMS:
            p = root / arm / row['id'] / 'task.json'
            task = read_json(p) if p.exists() else None
            row[arm + '_through2'] = bool(first and first['success']) or bool(task and any(
                a['success'] and a['attempt'] <= 2 for a in task.get('attempts', [])))
    states = ('success', 'failed', 'pending', 'excluded', 'ineligible')
    totals = {arm: {state: sum(r[arm] == state for r in rows) for state in states} for arm in batch.study.vb.ARMS}
    complete = not any(t['pending'] for t in totals.values())
    output = results / 'verusbench-sonnet46-150-overview'
    write_json(output / 'overview.json', {'selected': 150, 'complete': complete,
        'mixed_resource_policies': True, 'totals': totals, 'rows': rows})
    lines = ['# Sonnet 4.6: 150 VerusBench IDs', '',
             'Exploratory aggregate with different resource limits across cohorts. Ineligible original inputs are not model failures.', '',
             '| Cohort | IDs | With through 2 | Without through 2 | With through 3 | Without through 3 | Pending | Ineligible |',
             '|---|---|---|---|---|---|---|---|']
    for policy in dict.fromkeys(r['policy'] for r in rows):
        part = [r for r in rows if r['policy'] == policy]
        a, b = batch.study.vb.ARMS
        lines.append(f"| {policy} | {len(part)} | {sum(r[a + '_through2'] for r in part)} | {sum(r[b + '_through2'] for r in part)} | {sum(r[a] == 'success' for r in part)} | {sum(r[b] == 'success' for r in part)} | {sum(any(r[x] == 'pending' for x in (a,b)) for r in part)} | {sum(r.get('ineligible', False) for r in part)} |")
    lines += ['', f'Complete: {complete}', str(totals)]
    write_text(output / 'overview.md', '\n'.join(lines) + '\n')
    print('\n'.join(lines))
    print('Saved:', output)


if __name__ == '__main__':
    main()
