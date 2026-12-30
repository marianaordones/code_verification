"""Offline feedback audit: curves, categories, paired outcomes, costs and mechanisms."""
import argparse
from collections import Counter
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
import statistics
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from baseline.storage import write_json, write_text
from solver_needs_study.actions import extract_response

LABELS = ('AX', 'INST-forall', 'INST-witness', 'NLA', 'FUEL', 'Other')
ARMS = tuple('A'+str(i) for i in range(6))
CATEGORY_N = dict(zip(LABELS, (173, 79, 49, 107, 26, 28)))
COSTS = ('input_tokens', 'output_tokens', 'inference_seconds', 'feedback_seconds', 'verification_seconds')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def ratio(a, b): return a/b if b else None


def exact_mcnemar(a, b):
    """Two-sided exact binomial test on discordant tasks, separately per seed."""
    n = a+b
    return min(1., 2*sum(math.comb(n, k) for k in range(min(a,b)+1))/2**n) if n else 1.


def pair(a, b):
    # Restrict to jointly completed cases, never fill missing cases with failures.
    def completed(s):
        if '_completed_ids' in s: return set(s['_completed_ids'])
        if s.get('_ids') is None: return None
        if s['completed'] == s['expected']: return set(s['_ids'])
        if 'missing' in s: return set(s['_ids'])-set(s['missing'])
        return None
    ca, cb = completed(a), completed(b)
    if ca is None or cb is None: return {'available': False, 'reason': 'Completed task IDs unavailable'}
    universe = ca & cb
    x, y = set(a['solved_ids']) & universe, set(b['solved_ids']) & universe
    only_a, only_b = sorted(x-y), sorted(y-x)
    return {'available': True, 'jointly_completed': len(universe), 'both': len(x & y),
            'only_left': only_a, 'only_right': only_b, 'net_right_minus_left': len(y)-len(x),
            'jaccard': ratio(len(x & y), len(x | y)),
            'mcnemar_exact_two_sided_unadjusted': exact_mcnemar(len(only_a), len(only_b))}


def mechanism(rows, expected):
    output = {}
    for n in (1,2,3):
        selected = [r for r in rows if r['proposal'] == n and r['model_called']]
        valid = [r for r in selected if r['prediction'] in LABELS]
        confusion = {c: dict.fromkeys((*LABELS, 'invalid_or_missing'), 0) for c in LABELS}
        for r in selected: confusion[r['truth']][r['prediction'] or 'invalid_or_missing'] += 1
        by_category = {c: {'recorded': sum(r['truth']==c for r in selected),
                           'correct': sum(r['truth']==c and r['prediction']==c for r in selected),
                           'proposed_nla_true': sum(r['truth']==c and r['proposed_nla'] is True for r in selected)} for c in LABELS}
        correct = sum(r['truth']==r['prediction'] for r in valid)
        recalls = [ratio(v['correct'], v['recorded']) for v in by_category.values() if v['recorded']]
        joint = Counter(f'accepted_success={r["success"]},label_agrees={r["truth"]==r["prediction"]}' for r in valid)
        output[str(n)] = {'recorded_model_calls': len(selected), 'valid_labels': len(valid), 'correct': correct,
            'agreement_among_valid': ratio(correct,len(valid)), 'agreement_among_recorded': ratio(correct,len(selected)),
            'correct_over_expected_first_only': ratio(correct,expected) if n==1 else None,
            'missing_first_model_calls': expected-len(selected) if n==1 else None,
            'macro_recall_recorded_categories': statistics.mean(recalls) if recalls else None,
            'majority_label_baseline_recorded': ratio(max((v['recorded'] for v in by_category.values()), default=0),len(selected)),
            'predicted_distribution': dict(Counter(r['prediction'] or 'invalid_or_missing' for r in selected)),
            'evidence': dict(Counter(r['prediction_status'] for r in selected)),
            'by_category': by_category, 'confusion': confusion, 'success_vs_agreement': dict(joint)}
    return output


def load_study(root, warnings):
    """No current-code validation, solver, inference or result mutation."""
    plan = read(root/'inputs/manifest.json')
    ids = plan['ids']; labels = {}
    for key in ids:
        labels[key] = read(root/'inputs/cases'/f'{key}.json')['paper_label']
        if labels[key] not in LABELS: raise ValueError('Invalid paper label: '+key)
    signatures = {key: hashlib.sha256((root/'inputs/cases'/f'{key}.json').read_bytes()).hexdigest() for key in ids}
    config = {k:v for k,v in plan['config'].items() if k != 'seed'}
    protocol = {'cases_sha256': signatures, 'config': config, 'tools': plan.get('tools'),
                'implementation': plan.get('implementation')}
    records, rows = {}, []
    for seed in plan['seeds']:
        for arm in plan.get('arms', ARMS):
            directory = root/f'seed-{seed}'/arm
            if not directory.exists():
                warnings.append(f'Not yet present: {directory}'); continue
            attempts, completed, solved, curves = [], [], [], Counter()
            local_rows = []
            for key in ids:
                task_path = directory/key/'task.json'
                if task_path.exists():
                    task = read(task_path); completed.append(key)
                    if task['success']: solved.append(key)
                    values = task['attempts']
                    for n in (1,2,3): curves[str(n)] += any(a['success'] and a['attempt']<=n for a in values)
                else:
                    values = [read(p) for p in sorted((directory/key).glob('attempt_*/result.json'))]
                # Partial attempts are audited, but totals below use completed tasks only.
                for result in values:
                    n = result['attempt']; folder = directory/key/f'attempt_{n:02d}'
                    called = result.get('model_called', True)
                    prediction, status, proposed_nla = None, 'model_not_called', None
                    if called:
                        status = 'response_missing'
                        if (folder/'response.json').exists():
                            try:
                                value, _ = extract_response(read(folder/'response.json').get('text',''))
                                if isinstance(value, dict):
                                    proposed_nla = value.get('nla') if isinstance(value.get('nla'),bool) else None
                                    prediction = value.get('mechanism') if value.get('mechanism') in LABELS else None
                                status = 'valid_label' if prediction else 'invalid_or_missing_label'
                            except (ValueError, TypeError, AttributeError): status = 'unreadable_response'
                    row = {'seed':seed,'arm':arm,'id':key,'proposal':n,'truth':labels[key],
                        'prediction':prediction,'prediction_status':status,'proposed_nla':proposed_nla,
                        'accepted_nla_setting':result.get('nla_enabled'), 'success':bool(result['success']),
                        'model_called':called,'error_type':result.get('error_type'), 'edit_error':result.get('edit_error'),
                        'task_complete':task_path.exists()}
                    local_rows.append(row)
                if task_path.exists(): attempts.extend(values)
            s = {'expected':len(ids),'completed':len(completed),'solved':len(solved),'solved_ids':sorted(solved),
                'through_proposal':{str(n):curves[str(n)] for n in (1,2,3)},
                'by_category':dict(Counter(labels[k] for k in solved)),
                'errors':dict(Counter(str(a.get('error_type')) if a.get('error_type') is not None else 'null' for a in attempts)),
                'edit_errors':dict(Counter(a['edit_error'] for a in attempts if a.get('edit_error'))),
                'model_calls':sum(a.get('model_called',True) for a in attempts),
                'nla_enabled_attempts':sum(bool(a.get('nla_enabled')) for a in attempts),
                'internals_trimmed_attempts':sum(bool(a.get('context_trimmed')) for a in attempts),
                'exposure_totals':{k:sum(a.get('exposure_counts',{}).get(k,0) for a in attempts) for k in ('groups','instances','unobserved_formulas','query_fragments','behaviour_groups')},
                'truncated':sum(bool(a.get('truncated')) for a in attempts),
                **{k:sum(a.get(k,0) for a in attempts) for k in COSTS},
                'missing':sorted(set(ids)-set(completed)), '_ids':ids,'_completed_ids':completed,
                'mechanisms':mechanism(local_rows,len(ids)), '_source':str(root)}
            records[(str(seed),arm)] = s; rows.extend(local_rows)
    return records, rows, protocol


def add_records(dest, incoming):
    for key, value in incoming.items():
        if key in dest:
            fields = ('expected','completed','solved','through_proposal','by_category')
            if any(dest[key].get(f) != value.get(f) for f in fields) or set(dest[key]['solved_ids']) != set(value['solved_ids']):
                raise ValueError('Conflicting duplicate seed/arm: '+str(key))
            if 'mechanisms' not in value: continue
        dest[key] = value


def load_comparison(path):
    data = read(path)
    by_seed = data.get('by_seed') or {str(data['seed']): data['summaries']}
    records = {}
    for seed, arms in by_seed.items():
        # Full expected universe can be reconstructed if every record has solved_ids and missing,
        # but those lists alone omit never-solved completed tasks. Placeholder IDs are safe only
        # when ALL selected tasks are complete; paired successes still use real IDs.
        for arm, original in arms.items():
            s = dict(original)
            if 'solved_ids' not in s: raise ValueError('Need solved_ids for paired analysis: '+str(path))
            if len(s['solved_ids']) != len(set(s['solved_ids'])) or len(s['solved_ids']) != s['solved']:
                raise ValueError('Inconsistent solved IDs: '+str((seed,arm)))
            if sum(s.get('by_category',{}).values()) != s['solved']:
                raise ValueError('Category totals disagree with solved: '+str((seed,arm)))
            s['_ids'] = None  # Aggregate summaries do not enumerate all completed failures.
            s['_source'] = str(path)
            records[(str(seed),arm)] = s
    return records


def table(lines, headers, rows):
    lines += ['| '+' | '.join(headers)+' |','|'+'|'.join('---' for _ in headers)+'|']
    lines += ['| '+' | '.join(str(x) for x in row)+' |' for row in rows]
    lines.append('')


def fmt(value): return '—' if value is None else f'{100*value:.1f}%'


def aggregate_rates(records):
    """Equal weight per complete seed; pooled rates reported separately."""
    out = {}
    def rates(pairs):
        pairs = [(n,d) for n,d in pairs if d]
        values = [n/d for n,d in pairs]
        return {'seeds':len(values), 'mean':statistics.mean(values) if values else None,
                'count_mean':statistics.mean(n for n,d in pairs) if pairs else None,
                'denominator_mean':statistics.mean(d for n,d in pairs) if pairs else None,
                'min':min(values) if values else None, 'max':max(values) if values else None,
                'pooled':ratio(sum(n for n,d in pairs),sum(d for n,d in pairs)),
                'numerator_total':sum(n for n,d in pairs),'denominator_total':sum(d for n,d in pairs)}
    for arm in sorted({a for _, a in records}):
        selected = [(seed,s) for (seed,a),s in sorted(records.items()) if a==arm and s['completed']==s['expected']]
        if not selected: continue
        ss=[s for _,s in selected]
        errors=sorted(set().union(*(s.get('errors',{}) for s in ss)))
        # One verifier outcome per saved attempt. Includes rejected edits whose old
        # candidate was verified again; these are not all errors in generated code.
        value={'seeds':[seed for seed,_ in selected],
            'verifier_outcomes':{e:rates([(s.get('errors',{}).get(e,0),sum(s.get('errors',{}).values())) for s in ss]) for e in errors},
            'edit_rejections':rates([(sum(s.get('edit_errors',{}).values()),sum(s.get('errors',{}).values())) for s in ss]),
            'mechanism':{}}
        for n in ('1','2','3'):
            ms=[(s,s['mechanisms'][n]) for s in ss if 'mechanisms' in s]
            value['mechanism'][n]={
                'agreement':rates([(m['correct'],s['expected'] if n=='1' else m['recorded_model_calls']) for s,m in ms]),
                'valid_label_fraction':rates([(m['valid_labels'],s['expected'] if n=='1' else m['recorded_model_calls']) for s,m in ms]),
                'macro_recall':rates([(m['macro_recall_recorded_categories'],1) for s,m in ms
                                      if m['macro_recall_recorded_categories'] is not None]),
                'by_category':{c:rates([(m['by_category'][c]['correct'],CATEGORY_N[c] if n=='1' and s['expected']==462 else m['by_category'][c]['recorded']) for s,m in ms]) for c in LABELS},
                'missing_first_calls':sum(m.get('missing_first_model_calls') or 0 for s,m in ms) if n=='1' else None}
        out[arm]=value
    return out


def write_outcome_summary(records, aggregated, output):
    """Compact tables for controls, including future prose runs and pending seeds."""
    lines = ['# Feedback controls: errors and mechanism agreement', '',
        'Read-only audit of saved results and raw model responses; no inference, Verus or Z3.',
        'Means give equal weight to each complete seed of each configuration. Missing or partial seeds are excluded from means, not counted as failures. Compare the seed lists before comparing configurations.', '',
        '## Availability', '']
    table(lines, ['Seed', 'Configuration', 'Completed', 'Used in means', 'Raw responses found / calls'],
          [[seed, arm, f'{s["completed"]}/{s["expected"]}',
            'yes' if s['completed']==s['expected'] else 'no',
            (f'{sum(m["recorded_model_calls"]-m["evidence"].get("response_missing",0) for m in s["mechanisms"].values())}'
             f'/{sum(m["recorded_model_calls"] for m in s["mechanisms"].values())}')
            if 'mechanisms' in s else 'unavailable']
           for (seed,arm),s in sorted(records.items())])
    lines += ['## Recorded verifier outcomes', '',
        'Each cell is mean count per seed (mean percentage of saved attempts). The last row gives the sum over complete seeds. The denominator includes verifier-null outcomes and any non-model-call outcomes. These are recorded verifier outcomes: a rejected edit may cause the old candidate to be checked again. `null` means no verifier error, not necessarily an accepted repair.', '']
    kinds = sorted(set().union(*(v['verifier_outcomes'] for v in aggregated.values()))) if aggregated else []
    error_rows = []
    def cell(metric):
        return f'{metric.get("count_mean",0):.1f} ({fmt(metric.get("mean",0))})'
    for arm,value in aggregated.items():
        runs = [records[seed,arm] for seed in value['seeds']]
        attempts = sum(sum(s.get('errors',{}).values()) for s in runs)
        error_rows.append([arm, ', '.join(value['seeds']), f'{attempts/len(runs):.1f}',
                           *[cell(value['verifier_outcomes'].get(kind,{})) for kind in kinds]])
    table(lines, ['Configuration', 'Complete seeds', 'Mean attempts', *kinds], error_rows)
    table(lines, ['Configuration', 'Total saved attempts', *kinds],
          [[arm, sum(v['numerator_total'] for v in value['verifier_outcomes'].values()),
            *[value['verifier_outcomes'].get(kind,{}).get('numerator_total',0) for kind in kinds]]
           for arm,value in aggregated.items()])
    lines += ['## Edit rejections (overlap verifier outcomes)', '',
        'These counts must not be added to the verifier outcome table. Rejection reasons are preserved verbatim rather than inferred from verifier failures.', '']
    rejection_rows = []
    for arm,value in aggregated.items():
        runs = [records[seed,arm] for seed in value['seeds']]
        reasons = sorted(set().union(*(s.get('edit_errors',{}) for s in runs)))
        for reason in reasons:
            values = [s.get('edit_errors',{}).get(reason,0) for s in runs]
            fractions = [ratio(n,sum(s.get('errors',{}).values())) for n,s in zip(values,runs)]
            fractions = [v for v in fractions if v is not None]
            rejection_rows.append([arm, reason.replace('|','\\|').replace('\n',' '), sum(values),
                                   f'{statistics.mean(values):.1f}', fmt(statistics.mean(fractions) if fractions else None)])
    table(lines, ['Configuration', 'Rejection', 'Total', 'Mean count', 'Mean / attempts'], rejection_rows)
    lines += ['## Mechanism agreement with paper labels', '',
        'Proposal 1 is the primary comparison: denominator = all expected tasks in each complete seed; invalid or missing labels are not correct. Proposals 2 and 3 use recorded model calls and are conditional on previous failures. The raw response is parsed, never an inherited fallback action. Paper labels are probe-based explanations, so agreement is not a proof of a unique causal diagnosis.', '']
    table(lines, ['Configuration', 'Seeds with responses', 'Mean correct at proposal 1',
                  'Proposal 1 agreement', 'Valid labels at proposal 1', 'Proposal 2 agreement', 'Proposal 3 agreement', 'Proposal 1 macro recall'],
          [[arm,value['mechanism']['1']['agreement']['seeds'],
            '—' if value['mechanism']['1']['agreement']['count_mean'] is None else f'{value["mechanism"]["1"]["agreement"]["count_mean"]:.1f}',
            fmt(value['mechanism']['1']['agreement']['mean']), fmt(value['mechanism']['1']['valid_label_fraction']['mean']),
            fmt(value['mechanism']['2']['agreement']['mean']), fmt(value['mechanism']['3']['agreement']['mean']),
            fmt(value['mechanism']['1']['macro_recall']['mean'])]
           for arm,value in aggregated.items()])
    lines += ['## First-proposal agreement by true category', '',
        'Mean percentage correctly classified within each true category, not the number of repaired programs. Macro recall above averages category recalls, giving each category equal weight.', '']
    table(lines, ['Configuration', *LABELS],
          [[arm,*[fmt(value['mechanism']['1']['by_category'][c]['mean']) for c in LABELS]]
           for arm,value in aggregated.items()])
    write_text(output/'outcomes-summary.md', '\n'.join(lines)+'\n')
    with (output/'outcomes-mean.csv').open('w',encoding='utf-8',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['configuration','seeds','outcome','mean_count','total_count','mean_proportion','pooled_proportion','total_attempts'])
        for arm,value in aggregated.items():
            for kind,metric in value['verifier_outcomes'].items():
                writer.writerow([arm,','.join(value['seeds']),kind,metric['count_mean'],metric['numerator_total'],
                                 metric['mean'],metric['pooled'],metric['denominator_total']])


def analyze(records, rows, warnings, output):
    output.mkdir(parents=True,exist_ok=True)
    means = {}; pairs = {}; stability = {}
    lines = ['# Solver Needs: feedback analysis','',
        'Saved records only; no inference or solver. Seeds repeat the same tasks. First-proposal mechanism agreement is primary; later proposals are conditional on failures.',
        'Mechanism labels are probe-based explanations, not unique causal ground truth. A1 includes query outcomes/metadata as well as statistics.', '']
    averaged = []
    for arm in sorted({a for _, a in records}):
        selected = [s for (seed,a),s in sorted(records.items()) if a==arm]
        if not selected: continue
        complete = [s for s in selected if s['completed']==s['expected']]
        if not complete:
            warnings.append('No complete runs for '+arm); continue
        curves = {str(n):statistics.mean(s['through_proposal'][str(n)] for s in complete) for n in (1,2,3)}
        final = [s['solved'] for s in complete]
        means[arm] = {'complete_seeds':len(complete), 'through_proposal_mean':curves,
            'solved_min':min(final),'solved_max':max(final),
            'success_rate_mean':statistics.mean(s['solved']/s['expected'] for s in complete),
            'by_category_mean':{c:statistics.mean(s['by_category'].get(c,0) for s in complete) for c in LABELS}}
        averaged.append([arm,len(complete),*[f'{curves[str(n)]:.1f}' for n in (1,2,3)],fmt(means[arm]['success_rate_mean']),f'{min(final)}–{max(final)}'])
    lines += ['## Across-seed summary','', 'Means use complete runs only; the final range describes observed seed variability, not a confidence interval.','']
    table(lines,['Arm','Seeds','Proposal 1 mean','Through 2 mean','Through 3 mean','Final rate mean','Final range'],averaged)
    lines += ['## Category counts per execution','']
    table(lines,['Seed','Arm',*LABELS,'Total'],[[seed,arm,*[s['by_category'].get(c,0) for c in LABELS],s['solved']] for (seed,arm),s in sorted(records.items())])
    lines += ['## NLA and remaining categories','', 'Category labels describe the benchmark probes. NLA-on counts elsewhere describe solver settings, not these category totals.','']
    table(lines,['Seed','Arm','NLA / 107','Non-NLA / 355'],[[seed,arm,s['by_category'].get('NLA',0),s['solved']-s['by_category'].get('NLA',0)] for (seed,arm),s in sorted(records.items())])
    lines += ['## New repairs by proposal','']
    table(lines,['Seed','Arm','Proposal 1','New at 2','New at 3'],[[seed,arm,s['through_proposal']['1'],s['through_proposal']['2']-s['through_proposal']['1'],s['through_proposal']['3']-s['through_proposal']['2']] for (seed,arm),s in sorted(records.items())])
    lines += ['## Paired comparisons within seed','', 'Positive net values favor the right arm. Exact McNemar p-values are exploratory and unadjusted for multiple comparisons.','']
    pair_rows = []
    for seed in sorted({k[0] for k in records}):
        for left,right in itertools.combinations(sorted({a for _, a in records}),2):
            if (seed,left) not in records or (seed,right) not in records: continue
            a,b = records[seed,left],records[seed,right]
            # Summary-only COMPLETE runs have the full common universe even though failure IDs are unavailable.
            if a['completed']==a['expected']==b['completed']==b['expected']:
                common = set(a['solved_ids']) | set(b['solved_ids'])
                common |= {'__common_failure_'+str(i) for i in range(a['expected']-len(common))}
                a={**a,'_completed_ids':sorted(common)};b={**b,'_completed_ids':sorted(common)}
            p = pair(a,b); pairs[f'{seed}:{left}:{right}']=p
            if p['available']:
                pair_rows.append([seed,f'{left} → {right}',p['jointly_completed'],len(p['only_left']),len(p['only_right']),f'{p["net_right_minus_left"]:+d}',fmt(p['jaccard']),f'{p["mcnemar_exact_two_sided_unadjusted"]:.4g}'])
    table(lines,['Seed','Comparison','Common tasks','Left only','Right only','Net','Jaccard','Exact p'],pair_rows)
    for arm in sorted({a for _, a in records}):
        members = [(seed,s) for (seed,a),s in sorted(records.items()) if a==arm and s['completed']==s['expected']]
        for (x,a),(y,b) in itertools.combinations(members,2):
            left,right=set(a['solved_ids']),set(b['solved_ids'])
            stability[f'{arm}:{x}:{y}']={'intersection':len(left&right),'union':len(left|right),'jaccard':ratio(len(left&right),len(left|right))}
    lines += ['## Stability across seeds','']
    table(lines,['Arm / seeds','Both solved','Jaccard'],[[key,v['intersection'],fmt(v['jaccard'])] for key,v in stability.items()])
    lines += ['## Recorded outcomes and costs','', 'Error counts and edit rejections overlap: do not add these columns. `null` means the verifier returned no error; acceptance may still reject the proposal. Costs exclude setup/model loading and unrecorded failed work.','']
    costs=[];normalized={}
    for (seed,arm),s in sorted(records.items()):
        calls=s.get('model_calls',0)
        normalized[f'{seed}:{arm}']={k+'_per_call':ratio(s.get(k,0),calls) for k in COSTS}
        normalized[f'{seed}:{arm}']['recorded_seconds']=sum(s.get(k,0) for k in COSTS if k.endswith('_seconds'))
        costs.append([seed,arm,calls,s.get('errors',{}).get('syntax',0),fmt(ratio(s.get('errors',{}).get('syntax',0),calls)),s.get('errors',{}).get('compilation',0),sum(s.get('edit_errors',{}).values()),s.get('nla_enabled_attempts','—'),
            round(s.get('input_tokens',0)/calls) if calls else '—',f'{normalized[f"{seed}:{arm}"]["recorded_seconds"]/3600:.2f}',s.get('internals_trimmed_attempts',0)])
    table(lines,['Seed','Arm','Calls','Syntax','Syntax/calls','Compilation','Edit rejections','NLA on','Input tokens/call','Recorded hours','Trimmed'],costs)
    table(lines,['Seed','Arm','Verification','Syntax','Compilation','Timeout','Verifier null','Edit rejections (overlap)'],
        [[seed,arm,*[s.get('errors',{}).get(k,0) for k in ('verification','syntax','compilation','timeout','null')],sum(s.get('edit_errors',{}).values())] for (seed,arm),s in sorted(records.items())])
    lines += ['## Feedback actually exposed','', 'Totals across recorded proposals, not distinct quantifiers; later proposals and their denominators depend on earlier failures.','']
    table(lines,['Seed','Arm','Groups','Instances','Unobserved formulas','Fragments','Groups with alerts'],
        [[seed,arm,*[s.get('exposure_totals',{}).get(k,'—') for k in ('groups','instances','unobserved_formulas','query_fragments','behaviour_groups')]] for (seed,arm),s in sorted(records.items())])
    mechanisms={f'{seed}:{arm}':s['mechanisms'] for (seed,arm),s in records.items() if 'mechanisms' in s}
    lines += ['## Mechanism predictions','']
    if mechanisms:
        table(lines,['Seed:arm','Proposal','Recorded','Valid','Agreement / recorded','Macro recall','Majority baseline'],
            [[key,n,m['recorded_model_calls'],m['valid_labels'],f'{m["correct"]} ({fmt(m["agreement_among_recorded"])})',fmt(m['macro_recall_recorded_categories']),fmt(m['majority_label_baseline_recorded'])] for key,st in sorted(mechanisms.items()) for n,m in st.items()])
        lines += ['First proposal, agreement by true category (correct / recorded; missing responses are not correct):','']
        table(lines,['Seed:arm',*LABELS],[[key,*[f'{st["1"]["by_category"][c]["correct"]}/{st["1"]["by_category"][c]["recorded"]}' for c in LABELS]] for key,st in sorted(mechanisms.items())])
        lines += ['First proposal, explicit `nla: true` predictions by true category (raw response, before acceptance):','']
        table(lines,['Seed:arm',*LABELS],[[key,*[st['1']['by_category'][c]['proposed_nla_true'] for c in LABELS]] for key,st in sorted(mechanisms.items())])
    else:
        lines += ['Unavailable from aggregate comparison JSON alone. Supply the study directories with `attempt_01/response.json`; the saved raw response is required. Never infer mechanism from an inherited fallback action.','']
    aggregated=aggregate_rates(records)
    write_outcome_summary(records, aggregated, output)
    lines += ['## Mean mechanism agreement across seeds','',
        'Arithmetic mean of per-seed rates; complete runs only. Proposal 1 denominator includes all expected tasks (invalid/missing labels are not correct). Proposals 2/3 use recorded model calls and are conditional on earlier failures. Seeds repeat the same tasks.','']
    table(lines,['Arm','Seeds with responses','Proposal 1','Proposal 2','Proposal 3'],
        [[a,v['mechanism']['1']['agreement']['seeds'],*[fmt(v['mechanism'][n]['agreement']['mean']) for n in ('1','2','3')]] for a,v in aggregated.items()])
    table(lines,['Arm',*LABELS],[[a,*[fmt(v['mechanism']['1']['by_category'][c]['mean']) for c in LABELS]] for a,v in aggregated.items()])
    lines += ['## Mean verifier outcome proportions across seeds','',
        'Each seed has equal weight. Denominator: all saved attempts counted in errors, including successes (null) and non-model-call outcomes if present. null is not necessarily an accepted repair. Edit rejections overlap these outcomes and must not be added. Rejected proposals can trigger verification of the previous candidate. These are recorded outcomes, not a reclassification of generated-code defects.','']
    kinds=sorted(set().union(*(v['verifier_outcomes'] for v in aggregated.values()))) if aggregated else []
    table(lines,['Arm','Complete seeds',*kinds,'Edit rejection (overlap)'],
        [[a,len(v['seeds']),*[fmt(v['verifier_outcomes'].get(e,{}).get('mean',0)) for e in kinds],fmt(v['edit_rejections']['mean'])] for a,v in aggregated.items()])
    lines += ['The JSON also reports pooled proportions, per-seed ranges and numerator/denominator totals. Pooled proportions weight seeds by their number of attempts and can differ from the mean above.','']
    lines += ['## Warnings','',*(['- '+w for w in warnings] or ['None.'])]
    serial={f'{seed}:{arm}':{k:v for k,v in s.items() if not k.startswith('_')} for (seed,arm),s in records.items()}
    write_json(output/'analysis.json',{'runs':serial,'across_seeds':means,'aggregate_rates':aggregated,'paired':pairs,'stability':stability,'normalized_costs':normalized,'mechanisms':mechanisms,'warnings':warnings})
    write_text(output/'report.md','\n'.join(lines)+'\n')
    if rows:
        with (output/'attempts.csv').open('w',encoding='utf-8',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print('Report:',output/'report.md')
    print('JSON:',output/'analysis.json')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--studies',type=Path,nargs='+',default=[])
    p.add_argument('--comparisons',type=Path,nargs='+',default=[])
    p.add_argument('--output',type=Path,default=Path('analysis/feedback-ladder'))
    a=p.parse_args()
    if not a.studies and not a.comparisons: p.error('Provide --studies and/or --comparisons')
    records,rows,warnings,protocols={},[],[],[]
    for path in a.comparisons: add_records(records,load_comparison(path))
    for root in dict.fromkeys(p.resolve() for p in a.studies):
        if not (root/'inputs/manifest.json').exists():
            warnings.append('Missing study; skipped: '+str(root));continue
        incoming,local_rows,protocol=load_study(root,warnings)
        if protocols and protocol != protocols[0]:
            warnings.append('Study inputs/configuration/implementation differ: '+str(root))
        protocols.append(protocol);add_records(records,incoming);rows.extend(local_rows)
    if not records: p.error('No readable run records')
    unique_rows = {}
    for row in rows:
        key = (row['seed'],row['arm'],row['id'],row['proposal'])
        if key in unique_rows and unique_rows[key] != row:
            raise ValueError('Conflicting duplicate saved response: '+str(key))
        unique_rows[key] = row
    rows = list(unique_rows.values())
    analyze(records,rows,warnings,a.output)


if __name__=='__main__': main()
