"""Read saved evaluations only: no project imports, model, verifier, or solver."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re

CATEGORIES = ('success', 'no_effect', 'response_or_edit_rejected', 'syntax',
              'compilation', 'verification', 'timeout', 'infrastructure_or_context', 'indeterminate')
ARMS = ('without_internals', 'with_internals', 'correct', 'wrong', 'irrelevant', 'wrong_internals')


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def classify(record):
    """Gate failures take precedence over a verification result of the old candidate."""
    category = record.get('category') or record.get('error_type') or record.get('error') or ''
    category = str(category)
    edit = str(record.get('edit_error') or '')
    gate = record.get('integrity_status')
    text = (edit + ' ' + category).lower()
    if category in ('context_budget', 'verifier_error', 'integrity_checker_error') or gate == 'checker_error':
        return 'infrastructure_or_context', category or 'integrity_checker_error'
    if edit:
        if 'no effective' in edit.lower() or 'no change' in edit.lower():
            return 'no_effect', 'no_effect'
        return 'response_or_edit_rejected', 'edit_error'
    if category in ('no_effect', 'unchanged'):
        return 'no_effect', category
    if gate in ('invalid', 'unparseable') or category.startswith('integrity_'):
        return 'response_or_edit_rejected', 'integrity_' + gate if gate else category
    if category in ('json_error', 'editor_error', 'editor_unavailable', 'editor_unparseable', 'forbidden_edit'):
        return 'response_or_edit_rejected', category
    if record.get('accepted') is False and category != 'context_budget':
        return 'response_or_edit_rejected', 'rejected_unspecified'
    # unchanged is only a no-op when code AND solver settings are unchanged.
    # Some historical results set unchanged=True on parser rejection: handled above.
    if record.get('unchanged') and not record.get('success'):
        return 'no_effect', 'unchanged_flag'
    if record.get('success'):
        return 'success', 'success'
    for name in ('syntax', 'compilation', 'verification', 'timeout'):
        if category == name:
            return name, name
    return 'indeterminate', category[:200] or 'missing_outcome'


def study(root, label, warnings, limit):
    manifest = root / 'manifest.json'
    plan = load(manifest) if manifest.exists() else {}
    task_specs = plan.get('tasks', [])
    specs = {t['id']: t for t in task_specs if isinstance(t, dict) and 'id' in t}
    rows, coverage = [], {}
    for arm in ARMS:
        base = root / arm
        if not base.is_dir():
            continue
        completed, seen = set(), set()
        folders = {p.name: p for p in base.iterdir() if p.is_dir()}
        eligible = {k for k, t in specs.items() if t.get('status', 'eligible') == 'eligible'}
        if not specs:
            eligible = set(plan.get('ids', []))
        for key, folder in sorted(folders.items()):
            if key in specs and specs[key].get('status', 'eligible') != 'eligible':
                continue
            task_path = folder / 'task.json'
            attempts = []
            if task_path.exists():
                try:
                    task = load(task_path)
                    attempts = task.get('attempts', task.get('repairs', []))
                    completed.add(key)
                except (ValueError, OSError) as error:
                    warnings.append(f'{task_path}: {error}')
            # Recover proposals saved before an interrupted task.json write.
            known = {int(a.get('proposal', a.get('attempt', a.get('repair', a.get('overall_proposal', 0))))) for a in attempts}
            for child in sorted(folder.iterdir()):
                match = re.fullmatch(r'(?:proposal|attempt|repair)_(\d+)', child.name)
                if not match or not (child / 'result.json').exists():
                    continue
                n = int(match.group(1))
                if n in known:
                    continue
                try:
                    recovered = {'proposal': n, **load(child / 'result.json')}
                    if child.name.startswith('repair_') and plan.get('benchmark') == 'verusbench':
                        recovered.update(repair=n, overall_proposal=n + 1)
                    attempts.append(recovered)
                except (ValueError, OSError) as error:
                    warnings.append(f'{child}: {error}')
            numbers = set()
            for position, saved in enumerate(attempts, 1):
                n = int(saved.get('overall_proposal', saved.get('proposal', saved.get('attempt', saved.get('repair', position)))))
                if n > limit:
                    continue
                if n in numbers:
                    warnings.append(f'Duplicate proposal {label}/{arm}/{key}/{n}')
                    continue
                numbers.add(n)
                r = dict(saved)
                # Individual records normally contain everything; integrity file is a fallback.
                path = saved.get('path')
                if path:
                    proposal = root.joinpath(*str(path).replace('\\', '/').split('/'))
                else:
                    local_n = int(saved.get('repair', saved.get('proposal', saved.get('attempt', n))))
                    proposal = next((folder / f'{prefix}_{local_n:02d}' for prefix in ('proposal', 'attempt', 'repair')
                                     if (folder / f'{prefix}_{local_n:02d}').is_dir()), folder / f'proposal_{local_n:02d}')
                if 'integrity_status' not in r and (proposal / 'integrity.json').exists():
                    try:
                        r['integrity_status'] = load(proposal / 'integrity.json').get('status')
                    except (ValueError, OSError) as error:
                        warnings.append(f'{proposal}: {error}')
                category, reason = classify(r)
                rows.append({'study': label, 'benchmark': plan.get('benchmark', 'solver-needs'),
                    'arm': arm, 'id': key, 'proposal': n, 'paper_category': specs.get(key, {}).get('category'),
                    'category': category, 'reason': reason, 'original_category': saved.get('category', saved.get('error_type', saved.get('error'))),
                    'truncated': bool(saved.get('truncated')), 'source': str(proposal),
                    'shared': bool(path and str(path).replace('\\', '/').startswith('shared/'))})
                seen.add(key)
        coverage[arm] = {'expected': len(eligible) if eligible else None,
                         'completed_tasks': len(completed), 'tasks_with_proposals': len(seen),
                         'missing_task_records': sorted(eligible - completed),
                         'scope': plan.get('scope'), 'first_proposal_shared': plan.get('first_proposal_shared', False)}
    if not coverage:
        warnings.append(f'No arm directories: {root}')
    return rows, coverage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, default=Path('results'))
    parser.add_argument('--output', type=Path, default=Path('analysis/saved-outcomes-reclassified'))
    parser.add_argument('--proposals', type=int, default=3)
    args = parser.parse_args()
    if args.proposals < 1:
        parser.error('--proposals must be positive')
    # Keep all writes outside source result directories.
    output, results = args.output.resolve(), args.results.resolve()
    if output == results or results in output.parents:
        parser.error('--output must be outside the results source tree')
    warnings, datasets, coverage = [], {}, {}
    studies = []
    for name in ('safe-sft-eval-v1', 'safe-sft-local-v1', 'safe-multiedit-eval-v1', 'safe-aux-eval-v2'):
        for benchmark in ('solver-needs', 'verusbench'):
            studies.append((f'{name}/{benchmark}', results / name / benchmark))
    studies += [(name, results / name) for name in ('safe-multiedit-nla-settings-v1', 'safe-aux-nla-required-v1',
        'solver-needs-feedback-controls462-seed20261205')]
    for name in ('solver-needs-qwen14b-wrong-internals100', 'solver-needs-qwen14b-wrong-internals362'):
        folder = results / name
        candidates = [folder, folder / 'seed-20261018', folder / 'seed-20261018/study']
        found = next((p for p in candidates if any((p / arm).is_dir() for arm in ('wrong_internals', 'wrong'))), folder)
        studies.append((name, found))
    for label, root in studies:
        if not root.is_dir():
            warnings.append('Missing study: ' + str(root))
            continue
        datasets[label], coverage[label] = study(root, label, warnings, args.proposals)
    for base, replacement in [('safe-multiedit-eval-v1', 'safe-multiedit-nla-settings-v1'),
                               ('safe-aux-eval-v2', 'safe-aux-nla-required-v1')]:
        label = base + '/solver-needs'
        if label not in datasets or replacement not in datasets:
            continue
        if not any(r['paper_category'] == 'NLA' for r in datasets[label]):
            warnings.append('Cannot construct NLA replacement without saved category labels: ' + label)
            continue
        name = base + '/solver-needs-NLA-replaced'
        # No fallback to old NLA records if a rerun is incomplete.
        datasets[name] = [{**r, 'study': name} for r in datasets[label] if r['paper_category'] != 'NLA'] + [
            {**r, 'study': name} for r in datasets[replacement]]
        coverage[name] = {'scope': 'Hybrid: original non-NLA records plus NLA-only rerun; inspect component coverage.',
                          'components': [label, replacement]}
    summaries = {}
    for label, rows in datasets.items():
        summaries[label] = {}
        for arm in sorted({r['arm'] for r in rows}):
            subset = [r for r in rows if r['arm'] == arm]
            counts = Counter(r['category'] for r in subset)
            summaries[label][arm] = {'proposals': len(subset), 'counts': {c: counts[c] for c in CATEGORIES},
                'solved_tasks': len({r['id'] for r in subset if r['category'] == 'success'}),
                'rejection_reasons': dict(Counter(r['reason'] for r in subset if r['category'] == 'response_or_edit_rejected')),
                'truncated': sum(r['truncated'] for r in subset), 'shared_records': sum(r['shared'] for r in subset)}
            assert sum(counts.values()) == len(subset)
    output.mkdir(parents=True, exist_ok=True)
    report = {'scope': 'Saved records only; no inference, solver, or historical code-hash validation. One category per proposal. Shared proposals appear in both arms, not twice in physical cost.',
        'proposal_limit': args.proposals, 'summaries': summaries, 'coverage': coverage, 'warnings': warnings}
    (output / 'audit.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    all_rows = [r for rows in datasets.values() for r in rows]
    with (output / 'proposals.jsonl').open('w', encoding='utf-8') as stream:
        for row in all_rows:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    with (output / 'counts.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.writer(stream)
        writer.writerow(['study', 'arm', 'proposals', 'solved_tasks', *CATEGORIES])
        for label, arms in summaries.items():
            for arm, value in arms.items():
                writer.writerow([label, arm, value['proposals'], value['solved_tasks'], *[value['counts'][c] for c in CATEGORIES]])
    lines = ['# Reclassified saved proposal outcomes', '', report['scope'], '',
        'Gate/parser rejection overrides diagnostics of a retained old candidate. Unknown cases are not guessed.',
        'Syntax and compilation retain saved distinctions; no diagnostic text is automatically reinterpreted.',
        'Totals across studies/arms/hybrids must not be added as physical execution cost.', '']
    for label, arms in summaries.items():
        lines += ['## ' + label, '', '| Arm | Proposals | Solved tasks | ' + ' | '.join(CATEGORIES[1:]) + ' |',
                  '|---|---:|---:|' + '---:|' * (len(CATEGORIES)-1)]
        for arm, value in arms.items():
            lines.append('| ' + arm + ' | ' + str(value['proposals']) + ' | ' + str(value['solved_tasks']) + ' | ' + ' | '.join(str(value['counts'][c]) for c in CATEGORIES[1:]) + ' |')
        lines += ['']
    lines += ['## Warnings', '', *warnings]
    (output / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f'Report: {output / "report.md"}; studies: {len(summaries)}; warnings: {len(warnings)}')


if __name__ == '__main__':
    main()
