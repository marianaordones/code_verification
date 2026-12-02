"""Three-proposal saved-record audit. No solver/model execution or ZIP extraction."""
from collections import Counter
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
ARCHIVES = Path('C:/Users/mario/Downloads/code_veri')
LABELS = ('AX', 'INST-forall', 'INST-witness', 'NLA', 'FUEL', 'Other')


def read_arm(path, arm='with_internals'):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        name = next(n for n in names if n.endswith('/manifest.json') and '/inputs/' not in n and '/shared/' not in n and '/internals/' not in n)
        manifest = json.loads(archive.read(name))
        prefix = name[:-len('manifest.json')]
        config = manifest['config']
        assert config['internals_token_budget'] == 24576 and config['max_quantifiers'] == 50 and config['max_instances_each'] == 3
        tasks = {}
        for case in manifest['cases']:
            key = case['id']
            record = json.loads(archive.read(prefix + arm + '/' + key + '/task.json'))
            attempts = [a for a in record['attempts'] if a['attempt'] <= 3]
            assert len({a['attempt'] for a in attempts}) == len(attempts)
            first = min((a['attempt'] for a in attempts if a['success']), default=None)
            required = set(range(1, (first or 3) + 1))
            assert required <= {a['attempt'] for a in attempts}, key
            tasks[key] = {'label': case['paper_label'], 'solved': first is not None,
                          'first_success': first, 'attempts': attempts}
        return tasks, {'archive': str(path), 'manifest': name, 'arm': arm,
                       'settings': {k: v for k, v in config.items() if k != 'system_prompt_text'}}


def join(*groups):
    result = {}
    for group in groups:
        assert not result.keys() & group.keys()
        result.update(group)
    return result


def summary(tasks):
    attempts = [a for t in tasks.values() for a in t['attempts']]
    return {'expected': len(tasks), 'completed': len(tasks), 'solved': sum(t['solved'] for t in tasks.values()),
            'by_category': {label: sum(t['solved'] and t['label'] == label for t in tasks.values()) for label in LABELS},
            'through_proposal': {str(n): sum(t['first_success'] is not None and t['first_success'] <= n for t in tasks.values()) for n in (1, 2, 3)},
            'attempts': len(attempts), 'errors': dict(Counter(a.get('error_type') or 'null' for a in attempts)),
            'unchanged': sum(bool(a.get('unchanged')) for a in attempts),
            'solved_ids': sorted(key for key, t in tasks.items() if t['solved'])}


def table(caption, label, spec, header, rows):
    # Each complete LaTeX block is one physical line, per the user's preference.
    return r'\begin{table}[htbp]\centering\caption{' + caption + r'}\label{' + label + r'}\resizebox{\textwidth}{!}{\begin{tabular}{' + spec + r'}\toprule ' + header + r' \\ \midrule ' + r' \\ '.join(rows) + r' \\ \bottomrule\end{tabular}}\end{table}'


def main():
    baseline = json.loads((ROOT / 'analysis/solver-needs-finetuning-comparison/comparison.json').read_text())
    base100, p1 = read_arm(ARCHIVES / 'download_2026-12-02_12-39-17.zip')
    base362, p2 = read_arm(ARCHIVES / 'download_2026-12-02_12-39-02.zip')
    comp100, p3 = read_arm(ROOT / 'download_2026-11-30_17-58-54.zip')
    comp362, p4 = read_arm(ARCHIVES / 'download_2026-12-02_12-53-31.zip')
    none100, p5 = read_arm(ARCHIVES / 'download_2026-12-02_12-39-17.zip', 'without_internals')
    none362, p6 = read_arm(ARCHIVES / 'download_2026-12-02_12-39-02.zip', 'without_internals')
    base_rows, comp_rows, none_rows = join(base100, base362), join(comp100, comp362), join(none100, none362)
    assert set(base_rows) == set(comp_rows) == set(none_rows) and len(base_rows) == 462
    assert all(base_rows[k]['label'] == comp_rows[k]['label'] == none_rows[k]['label'] for k in base_rows)
    base, comp, none = map(summary, (base_rows, comp_rows, none_rows))
    assert (base['solved'], comp['solved'], none['solved']) == (123, 131, 99)
    original = baseline['original_sft']
    old_multi = baseline['multiedit_sft_user_pasted']
    updated = json.loads(json.dumps(old_multi))
    new_nla = {'without_internals': {'1': 30, '2': 50, '3': 56},
               'with_internals': {'1': 30, '2': 44, '3': 54}}
    for arm in new_nla:
        updated[arm]['solved'] += new_nla[arm]['3'] - old_multi[arm]['by_category']['NLA']
        updated[arm]['by_category']['NLA'] = new_nla[arm]['3']
        # Overall errors/resources/curves cannot be updated from this NLA summary.
        for key in ['through_proposal', 'categories', 'input_tokens', 'output_tokens', 'truncated']:
            updated[arm].pop(key, None)
    sizes = dict(Counter(t['label'] for t in base_rows.values()))
    data = {'proposal_limit': 3, 'category_sizes': sizes, 'archives': [p1, p2, p3, p4, p5, p6],
            'untuned_without': none, 'untuned_base24k': base, 'untuned_base24k_complement16k': comp,
            'original_sft': original, 'multiedit_original_evaluation': old_multi,
            'multiedit_hybrid_nla_replaced': updated, 'nla_rerun_user_summary': new_nla,
            'scope_notes': ['Multi-edit updated totals combine 355 original non-NLA tasks and 107 rerun NLA tasks; not a single new full evaluation.',
                            'Multi-edit error counts remain from the original evaluation; new NLA error records were not supplied.',
                            'Full base24k vs complement comparison combines separate batches/runs, not a simultaneous full paired experiment.',
                            'Error counts are attempts, category successes are distinct tasks; old unchanged/edit_error flags can overlap error_type.']}
    data['base_vs_complement'] = {'both': sorted(set(base['solved_ids']) & set(comp['solved_ids'])),
        'only_base': sorted(set(base['solved_ids']) - set(comp['solved_ids'])),
        'only_complement': sorted(set(comp['solved_ids']) - set(base['solved_ids']))}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'comparison.json').write_text(json.dumps(data, indent=2), encoding='utf-8')
    def total(s): return s.get('solved', s.get('repaired'))
    def score(s): return f'{total(s)} ({total(s) / 462 * 100:.1f}\\%)'
    tables = []
    tables.append(table('Solver Needs results within three proposals. Evaluation protocols and feedback packages differ across training conditions. Multi-edit SFT combines the original non-NLA results with the new NLA-only evaluation allowing catalogue laws and explicit NLA activation.',
        'tab:sn-training-overall', 'lrrr', 'Training & Without internals & With internals & Difference',
        [name + ' & ' + score(a) + ' & ' + score(b) + f' & {total(b)-total(a):+d}' for name, a, b in [
            ('No fine-tuning', none, comp), ('Full-file SFT', original['without_internals'], original['with_internals']),
            ('Multi-edit SFT (NLA updated)', updated['without_internals'], updated['with_internals'])]]))
    columns = [none, comp, original['without_internals'], original['with_internals'], updated['without_internals'], updated['with_internals']]
    tables.append(table('Repaired Solver Needs tasks by paper category within three proposals. Untuned internals use base24k plus complement16k. Multi-edit SFT replaces only NLA with the new catalogue/NLA-enabled evaluation.',
        'tab:sn-training-categories', 'lrrrrrrr', r'Category & Tasks & \multicolumn{2}{c}{No fine-tuning} & \multicolumn{2}{c}{Full-file SFT} & \multicolumn{2}{c}{Multi-edit SFT} \\ & & Without & With & Without & With & Without & With',
        [label + ' & ' + str(sizes[label]) + ' & ' + ' & '.join(str(s['by_category'].get(label, 0)) for s in columns) for label in LABELS] + ['Total & 462 & ' + ' & '.join(str(total(s)) for s in columns)]))
    error_sources = [none, comp, original['without_internals'], original['with_internals'], old_multi['without_internals'], old_multi['with_internals']]
    error_keys = ('compilation', 'verification', 'syntax', 'timeout')
    error_counts, attempt_totals, failure_totals, other = [], [], [], []
    for s in error_sources:
        raw = s.get('errors', s.get('categories', {}))
        attempts = s.get('attempts', sum(raw.values()))
        failed = attempts - total(s)
        selected = {k: raw.get(k, 0) for k in error_keys}
        remainder = failed - sum(selected.values())
        assert remainder >= 0
        error_counts.append(selected); attempt_totals.append(attempts)
        failure_totals.append(failed); other.append(remainder)
    error_rows = [label + ' & ' + ' & '.join(str(c[key]) for c in error_counts)
                  for key, label in [('compilation', 'Compilation'), ('verification', 'Verification'), ('syntax', 'Syntax (Verus)'), ('timeout', 'Timeout')]]
    error_rows += ['Other unsuccessful & ' + ' & '.join(map(str, other)),
                   r'\midrule Total unsuccessful & ' + ' & '.join(map(str, failure_totals)),
                   'Total attempts & ' + ' & '.join(map(str, attempt_totals))]
    (OUT / 'error-outcomes.json').write_text(json.dumps({'columns': ['untuned_without', 'untuned_complement', 'original_sft_without', 'original_sft_with', 'original_multiedit_without', 'original_multiedit_with'], 'selected_errors': error_counts, 'other_unsuccessful': other, 'total_unsuccessful': failure_totals, 'total_attempts': attempt_totals}, indent=2), encoding='utf-8')
    tables.append(table('Attempt-level errors within three proposals. Untuned internals use base24k plus complement16k. Syntax denotes the Verus diagnostic classification; other unsuccessful attempts include rejected or unchanged proposals. Multi-edit columns precede the NLA-only rerun. Taxonomies differ.',
        'tab:sn-training-errors', 'lrrrrrr', r'Error & \multicolumn{2}{c}{No fine-tuning} & \multicolumn{2}{c}{Full-file SFT} & \multicolumn{2}{c}{Multi-edit SFT (original)} \\ & Without & With & Without & With & Without & With', error_rows))
    tables.append(table('Untuned Qwen2.5-Coder-14B-Instruct on all 462 Solver Needs tasks within three proposals. Comparison of complete base24k and base24k plus complement16k results from separate runs.',
        'tab:sn-base-complement-categories', 'lrrrr', 'Category & Tasks & Base24k & Base24k + 16k & Difference',
        [label + f' & {sizes[label]} & {base["by_category"][label]} & {comp["by_category"][label]} & {comp["by_category"][label]-base["by_category"][label]:+d}' for label in LABELS] + [r'\midrule Total & 462 & 123 (26.6\%) & 131 (28.4\%) & +8']))
    (OUT / 'tables.tex').write_text('\n\n'.join(tables) + '\n', encoding='utf-8')
    text = ['# Solver Needs updated comparison', '',
            'Saved records only; maximum three proposals. No solver or model execution.', '',
            f'Untuned no-internals: {none["solved"]}; base24k: {base["solved"]}; base24k+16k: {comp["solved"]}.',
            f'Complement attempt errors: {comp["errors"]}; attempts={comp["attempts"]}.',
            'Multi-edit hybrid updated totals: without=116; with=109.',
            'Updated NLA errors/resources not available: the pasted rerun contains only success curves.',
            'Base vs complement exclusive wins: base=' + str(len(data['base_vs_complement']['only_base'])) + '; complement=' + str(len(data['base_vs_complement']['only_complement'])) + '.',
            '', 'Four one-line LaTeX tables are in tables.tex. Detailed provenance/IDs are in comparison.json.']
    (OUT / 'report.md').write_text('\n'.join(text) + '\n', encoding='utf-8')
    print('\n'.join(text))
    print((OUT / 'tables.tex').read_text())


if __name__ == '__main__': main()
