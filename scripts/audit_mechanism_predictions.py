"""Saved-response agreement with Solver Needs paper labels; standard library only."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re

LABELS = ('AX', 'INST-forall', 'INST-witness', 'NLA', 'FUEL', 'Other')


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def prediction(text):
    """Read the original answer, never an inherited fallback action."""
    text = text.strip()
    try:
        value = json.loads(text)
    except (ValueError, TypeError):
        fences = list(re.finditer(r'(?ms)^\s*```(?:json)?\s*\n(.*?)^\s*```\s*$', text))
        if len(fences) != 1: return None, 'unreadable_response'
        rest = text[:fences[0].start()] + text[fences[0].end():]
        if '{' in rest or '}' in rest: return None, 'ambiguous_response'
        try: value = json.loads(fences[0].group(1))
        except ValueError: return None, 'unreadable_response'
    if not isinstance(value, dict) or value.get('mechanism') not in LABELS:
        return None, 'missing_or_invalid_mechanism'
    return value['mechanism'], 'label_read_from_response'


def locate(results, name, arm):
    for base in (results, results.parent.parent / 'code_verification/results'):
        root = base / name
        for suffix in ('', 'seed-20261018/study', 'seed-20261018'):
            study = root / suffix
            if (study / arm).is_dir(): return study
    return None


def collect(study, arm, labels, warnings):
    rows = []
    for folder in sorted((study / arm).iterdir()):
        if not folder.is_dir() or folder.name not in labels: continue
        for attempt in sorted(folder.iterdir()):
            match = re.fullmatch(r'(?:attempt|proposal)_(\d+)', attempt.name)
            if not match or not 1 <= int(match[1]) <= 3: continue
            n = int(match[1]); result = {}
            try:
                if (attempt / 'result.json').exists(): result = read(attempt / 'result.json')
                if (attempt / 'response.json').exists():
                    response = read(attempt / 'response.json')
                    predicted, evidence = prediction(response.get('text', ''))
                elif result.get('mechanism') in LABELS and not result.get('edit_error'):
                    predicted, evidence = result['mechanism'], 'result_only_no_edit_error'
                else:
                    predicted, evidence = None, 'response_missing'
                if not result and evidence == 'response_missing': continue
                donor = None
                if (attempt / 'request.json').exists(): donor = read(attempt / 'request.json').get('donor_id')
                rows.append({'id': folder.name, 'proposal': n, 'truth': labels[folder.name],
                    'prediction': predicted, 'agrees': predicted == labels[folder.name],
                    'evidence': evidence, 'success': bool(result.get('success')),
                    'edit_error': result.get('edit_error'), 'donor_id': donor,
                    'donor_category': labels.get(donor), 'source': str(attempt)})
            except (OSError, ValueError, TypeError) as error:
                warnings.append(str(attempt) + ': ' + str(error))
    return rows


def summarize(rows, expected):
    output = {}
    for n in (1, 2, 3):
        selected = [r for r in rows if r['proposal'] == n]
        valid = [r for r in selected if r['prediction'] is not None]
        correct = sum(r['agrees'] for r in selected)
        confusion = {truth: {guess: 0 for guess in (*LABELS, 'invalid_or_unavailable')} for truth in LABELS}
        for r in selected: confusion[r['truth']][r['prediction'] or 'invalid_or_unavailable'] += 1
        output[str(n)] = {'recorded': len(selected), 'valid_labels': len(valid), 'correct': correct,
            'agreement_among_valid': correct / len(valid) if valid else None,
            'agreement_among_recorded': correct / len(selected) if selected else None,
            'agreement_over_expected_first_proposal': correct / expected if n == 1 and expected else None,
            'invalid_or_unavailable': len(selected)-len(valid),
            'missing_first_proposals': expected-len(selected) if n == 1 else None,
            'by_category': {c: {'recorded': sum(r['truth']==c for r in selected),
                              'correct': sum(r['truth']==c and r['agrees'] for r in selected)} for c in LABELS},
            'confusion': confusion,
            'evidence': dict(Counter(r['evidence'] for r in selected)),
            'matches_donor_category': sum(r['prediction']==r['donor_category'] for r in valid if r['donor_category']),
            'valid_labels_with_donor_category': sum(bool(r['donor_category']) for r in valid),
            'repair_success_and_label_agreement': dict(Counter(f'success={r["success"]},agreement={r["agrees"]}' for r in valid))}
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results', type=Path, default=Path('results'))
    p.add_argument('--output', type=Path, default=Path('analysis/mechanism-predictions'))
    args = p.parse_args(); repo = Path(__file__).resolve().parents[1]
    warnings, labels = [], {}
    label_source = repo / 'data/solver-needs-feedback-controls462/cases'
    if label_source.is_dir():
        for file in label_source.glob('*.json'):
            item = read(file); labels[item['id']] = item['paper_label']
    if len(labels) != 462:
        for file in (repo / '.cluster/solver-needs-source').glob('*/data/benchmark_sets/verus_tasks.json'):
            labels = read(file).get('fine_labels', {})
            if len(labels) == 462: break
    if len(labels) != 462 or any(v not in LABELS for v in labels.values()):
        p.error('Need the 462 labels: data/solver-needs-feedback-controls462/cases or pinned .cluster/solver-needs-source benchmark')
    definitions = {
        'wrong_same_donors2': [('solver-needs-sequenced-feedback462-seed20261209-donors2','wrong_same')],
        'wrong_different_donors2': [('solver-needs-sequenced-feedback462-seed20261209-donors2','wrong_different')],
        'wrong_same_donors3': [('solver-needs-sequenced-feedback462-seed20261209-donors3','wrong_same')],
        'wrong_different_donors3': [('solver-needs-sequenced-feedback462-seed20261209-donors3','wrong_different')],
        'correct_sequenced': [('solver-needs-sequenced-feedback462-seed20261209','correct')],
        'correct_feedback_controls': [('solver-needs-feedback-controls462-seed20261205','correct')],
        'without_internals_94': [('solver-needs-qwen14b-100','without_internals'),('solver-needs-qwen14b-remaining362','without_internals')],
        'without_internals_99': [('solver-needs-qwen14b-100-internals24k','without_internals'),('solver-needs-qwen14b-remaining362-internals24k','without_internals')]}
    summaries, all_rows, sources, data = {}, [], {}, {}
    for name, components in definitions.items():
        rows, used = [], []
        for directory, arm in components:
            folder = locate(args.results.resolve(), directory, arm)
            if folder is None:
                warnings.append(f'Missing {name}: {directory}/{arm}'); continue
            used.append(str(folder / arm)); rows += collect(folder, arm, labels, warnings)
        if not used: continue
        keys = [(r['id'],r['proposal']) for r in rows]
        if len(keys) != len(set(keys)): raise ValueError('Duplicate task/proposal: '+name)
        sources[name] = used; data[name] = rows
        summaries[name] = summarize(rows, 462)
        all_rows += [{**r,'configuration':name} for r in rows]
    paired = {}
    for suffix in ('donors2','donors3'):
        a,b = (f'wrong_same_{suffix}',f'wrong_different_{suffix}')
        if a not in data or b not in data: continue
        x,y = ({r['id']:r for r in data[k] if r['proposal']==1} for k in (a,b))
        common = sorted(x.keys() & y.keys())
        paired[suffix] = {'common_first_proposals':len(common),
            'same_correct':sum(x[k]['agrees'] for k in common),'different_correct':sum(y[k]['agrees'] for k in common),
            'only_same_correct':sum(x[k]['agrees'] and not y[k]['agrees'] for k in common),
            'only_different_correct':sum(y[k]['agrees'] and not x[k]['agrees'] for k in common)}
    output=args.output.resolve()
    if output==args.results.resolve() or args.results.resolve() in output.parents:
        p.error('Output must be outside results')
    output.mkdir(parents=True,exist_ok=True)
    report={'scope':'Agreement with paper labels, not proof of unique causal diagnosis. Saved records only; no inference/Verus/Z3. First proposal is primary; later proposals are conditional on previous failures. Donors2/donors3 share generation seed and differ in donor assignment; correct is a shared reference, not two independent reruns.',
        'summaries':summaries,'sources':sources,'paired_first_proposal':paired,'warnings':warnings}
    (output/'audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    with (output/'predictions.jsonl').open('w',encoding='utf-8') as f:
        for r in all_rows: f.write(json.dumps(r,ensure_ascii=False)+'\n')
    with (output/'counts.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['configuration','proposal','recorded','valid_labels','correct','agreement_among_recorded'])
        for name,summary in summaries.items():
            for n,s in summary.items(): w.writerow([name,n,*[s[k] for k in ('recorded','valid_labels','correct','agreement_among_recorded')]])
    lines=['# Mechanism predictions: agreement with Solver Needs labels','',report['scope'],'',
        '| Configuration | Proposal | Recorded | Valid labels | Agreement | Correct / 462 (first only) |','|---|---:|---:|---:|---:|---:|']
    for name,summary in summaries.items():
        for n,s in summary.items():
            rate=f'{100*s["agreement_among_recorded"]:.1f}%' if s['recorded'] else 'NA'
            lines.append(f'| {name} | {n} | {s["recorded"]} | {s["valid_labels"]} | {s["correct"]} ({rate}) | '+(f'{s["correct"]}/462' if n=='1' else '—')+' |')
    lines += ['','## First-proposal category breakdown','','| Configuration | '+' | '.join(LABELS)+' |','|---|'+'---:|'*len(LABELS)]
    for name,summary in summaries.items():
        lines.append('| '+name+' | '+' | '.join(f'{summary["1"]["by_category"][c]["correct"]}/{summary["1"]["by_category"][c]["recorded"]}' for c in LABELS)+' |')
    lines += ['','## Warnings','',*warnings]
    (output/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('Report:',output/'report.md','; available configurations:',len(summaries),'; warnings:',len(warnings))


if __name__=='__main__': main()
