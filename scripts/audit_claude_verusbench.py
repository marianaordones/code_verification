"""Read-only audit of saved Claude requests; never calls a model or verifier."""
import argparse
import difflib
import hashlib
import json
from pathlib import Path
import shutil
import statistics


ARMS = ('with_internals', 'without_internals')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def packet(request):
    text = request['messages'][-1]['content']
    if '<solver_internals>' not in text:
        return None
    return json.loads(text.split('<solver_internals>', 1)[1].split('</solver_internals>', 1)[0])


def summary(records):
    times = [r['seconds'] for r in records]
    return {'n': len(times), 'mean': statistics.mean(times) if times else None,
            'median': statistics.median(times) if times else None,
            'total': sum(times), 'resource_stops': sum(r['resource_stop'] for r in records),
            'successes': sum(r['success'] for r in records),
            'internals_exposed': sum(r['internals_exposed'] for r in records),
            'output_tokens_reported': sum(r['output_tokens'] or 0 for r in records),
            'unknown_output_usage': sum(r['output_tokens'] is None for r in records)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--overview', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--scope-study', type=Path)
    args = parser.parse_args()
    overview = read(args.overview)
    records, pairs, cases = [], [], []
    for row in overview['rows']:
        if row.get('ineligible') or row.get('initially_verified'):
            continue
        root = Path(row['source'])
        common = root / 'shared' / row['id'] / 'task.json'
        if not common.exists() or read(common)['success']:
            continue
        local = {}
        for arm in ARMS:
            for folder in sorted((root / arm / row['id']).glob('attempt_*')):
                if not (folder / 'result.json').exists():
                    continue
                result, response, request = (read(folder / name) for name in ('result.json', 'response.json', 'request.json'))
                receipt = read(folder / 'claude-call.json') if (folder / 'claude-call.json').exists() else {}
                record = {'id': row['id'], 'policy': row['policy'], 'arm': arm,
                    'attempt': result['attempt'], 'seconds': response['inference_seconds'],
                    'success': result['success'], 'error_type': result.get('error_type'),
                    'edit_error': result.get('edit_error'), 'integrity_valid': result.get('integrity_valid'),
                    'resource_stop': bool(response.get('resource_exhausted')),
                    'resource_reason': response.get('resource_stop_reason'),
                    'receipt_state': receipt.get('state'), 'truncated': response.get('truncated'),
                    'internals_exposed': result.get('internals_exposed', False),
                    'input_tokens': response.get('input_tokens'), 'output_tokens': response.get('output_tokens'),
                    'folder': str(folder)}
                records.append(record)
                local[arm, record['attempt']] = (record, request)
        a, b = (local.get((arm, 2)) for arm in ARMS)
        if a and b:
            keys = ('candidate_sha256', 'shared_start_sha256', 'common_messages_sha256')
            checks = {k: a[1].get(k) == b[1].get(k) for k in keys}
            if not all(checks.values()):
                raise ValueError('Initial pair differs: ' + row['id'])
            pairs.append({'id': row['id'], 'policy': row['policy'], 'checks': checks,
                'with_seconds': a[0]['seconds'], 'without_seconds': b[0]['seconds'],
                'difference_with_minus_without': a[0]['seconds'] - b[0]['seconds'],
                'internals_exposed': a[0]['internals_exposed']})
        if row[ARMS[0]] == row[ARMS[1]]:
            continue
        destination = args.output / 'cases' / row['id']
        destination.mkdir(parents=True, exist_ok=True)
        initial = root / 'shared' / row['id'] / 'attempt_01' / 'candidate.rs'
        start = initial.read_text(encoding='utf-8')
        shutil.copy2(initial, destination / 'shared-first.rs')
        shutil.copy2(root / 'inputs' / row['id'] / 'original.rs', destination / 'original.rs')
        case = {'id': row['id'], 'policy': row['policy'],
                'winner': next(arm for arm in ARMS if row[arm] == 'success'), 'proposals': []}
        for (arm, number), (record, request) in local.items():
            source = Path(record['folder'])
            target = destination / arm / source.name
            target.mkdir(parents=True, exist_ok=True)
            for name in ('candidate.rs', 'verification.json', 'integrity.json', 'result.json', 'response.json', 'request.json'):
                shutil.copy2(source / name, target / name)
            candidate = (source / 'candidate.rs').read_text(encoding='utf-8')
            (target / 'change-from-shared.diff').write_text(''.join(difflib.unified_diff(
                start.splitlines(True), candidate.splitlines(True), fromfile='shared-first.rs', tofile='candidate.rs')), encoding='utf-8')
            p = packet(request)
            if p is not None:
                write(target / 'exposed-internals.json', p)
            entry = {**record, 'packet_availability': p.get('availability') if p else None,
                'sampling': p.get('sampling') if p else None, 'quantifier_index': []}
            for q in p.get('quantifiers', []) if p else []:
                import re
                formula = q['quantifier_smt']
                entry['quantifier_index'].append({'id': q['id'], 'category': q['selection_category'],
                    'qids': re.findall(r':qid\s+([^\s)]+)', formula),
                    'formula_sha256': hashlib.sha256(formula.encode()).hexdigest(),
                    'formula': formula, 'instances': q['instances']})
            case['proposals'].append(entry)
        write(destination / 'case.json', case)
        cases.append(case)
    groups = [('All repairs, mixed resource policies', records),
              ('All 120s cohorts', [r for r in records if r['policy'].startswith('bounded 120s')])]
    groups += [(p, [r for r in records if r['policy'] == p]) for p in dict.fromkeys(r['policy'] for r in records)]
    tables = {name: {arm: summary([r for r in values if r['arm'] == arm]) for arm in ARMS} for name, values in groups}
    paired = {}
    for name, selected in [('All matched proposal 2', pairs),
                           ('120s matched proposal 2', [p for p in pairs if p['policy'].startswith('bounded 120s')]),
                           ('Exposed proposal 2', [p for p in pairs if p['internals_exposed']])]:
        paired[name] = {'n': len(selected), 'with_mean': statistics.mean(p['with_seconds'] for p in selected),
            'without_mean': statistics.mean(p['without_seconds'] for p in selected),
            'with_median': statistics.median(p['with_seconds'] for p in selected),
            'without_median': statistics.median(p['without_seconds'] for p in selected),
            'mean_difference': statistics.mean(p['difference_with_minus_without'] for p in selected),
            'median_difference': statistics.median(p['difference_with_minus_without'] for p in selected),
            'with_faster': sum(p['difference_with_minus_without'] < 0 for p in selected)}
    output = {'source': str(args.overview), 'overview_sha256': hashlib.sha256(args.overview.read_bytes()).hexdigest(),
        'records': records, 'pairs': pairs, 'tables': tables, 'paired_statistics': paired,
        'exclusive_ids': {arm: [c['id'] for c in cases if c['winner'] == arm] for arm in ARMS}}
    if args.scope_study:
        output['scope_snapshot'] = read(args.scope_study / 'comparison.json')
    write(args.output / 'audit.json', output)
    lines = ['# Auditoria dos registros Claude / VerusBench', '',
        'Tempos são de inferência por requisição; não incluem coleta nem verificação. Interrupções estão incluídas. Políticas distintas são separadas.', '',
        '| Grupo | Braço | Propostas | Média (s) | Mediana (s) | Resource stops |', '|---|---|---|---|---|---|']
    for name, table in tables.items():
        for arm, v in table.items():
            lines.append(f"| {name} | {arm} | {v['n']} | {v['mean']:.2f} | {v['median']:.2f} | {v['resource_stops']} |")
    lines += ['', '## Primeira proposta de reparo pareada (proposta 2)', '',
              '| Grupo | Pares | Média com (s) | Média sem (s) | Diferença média (s) | Com mais rápido |', '|---|---|---|---|---|---|']
    for name, v in paired.items():
        lines.append(f"| {name} | {v['n']} | {v['with_mean']:.2f} | {v['without_mean']:.2f} | {v['mean_difference']:.2f} | {v['with_faster']} |")
    lines += ['', 'As propostas 3 são condicionadas às falhas anteriores e podem partir de candidatos distintos. A média de todas as propostas mistura trajetórias com comprimentos diferentes. Tempos interrompidos são censurados pelos limites; não são o tempo necessário para uma solução completa.', '',
              '## Casos exclusivos', '', 'Cada pasta contém fontes, diffs, pedidos, respostas, diagnósticos e o pacote efetivamente enviado. O rótulo do braço não garante exposição de internals.', '']
    lines += [f"- {c['id']}: {c['winner']}; exposição no braço with por proposta: " + ', '.join(
        f"{p['attempt']}={p['internals_exposed']}" for p in c['proposals'] if p['arm'] == 'with_internals') for c in cases]
    (args.output / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(json.dumps({'tables': tables, 'paired': paired, 'exclusives': output['exclusive_ids']}, indent=2))


if __name__ == '__main__':
    main()
