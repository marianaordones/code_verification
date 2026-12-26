"""Indexed evidence selection with bounded per-item tokenization."""
from collections import Counter, defaultdict
import copy
import json
from pathlib import Path
import sys

from baseline.storage import digest, read_json, write_json
from baseline.verifier import execute
from diagnostics.z3_internals import api_env
from repair_study.relevance import rank as historical_rank, qids, source_context
from solver_needs_study.feedback import selected_statistics
from scope_study.packets import dump, structure, restore


def rank(formula, context):
    """Retain historical ranking, recognizing the approved original.rs fallbacks."""
    names = qids(formula)
    if any(name.startswith('user_original') for name in names):
        return 0, 'candidate_annotation'
    score, category = historical_rank(formula, context)
    if score > 1 and category != 'representation' and any(
            name.startswith(('internal_original!', 'internal_ens__original!')) for name in names):
        return 1, 'candidate_definition'
    return score, category


def tokens(tokenizer, value):
    return len(tokenizer.encode(dump(value), add_special_tokens=False))


class ListBudget:
    """Tokenize each row once, then exactly check the final serialized list."""
    def __init__(self, tokenizer, budget):
        self.tokenizer = tokenizer
        self.budget = budget
        self.rows = []
        self.used = 2
        self.omitted = Counter()

    def add(self, row):
        text = dump(row)
        if len(text) > self.budget * 8:
            self.omitted['character_cap'] += 1
            return False
        cost = len(self.tokenizer.encode(text, add_special_tokens=False)) + 8
        if self.used + cost > self.budget:
            self.omitted['budget'] += 1
            return False
        self.rows.append(row)
        self.used += cost
        return True

    def finish(self):
        while self.rows and tokens(self.tokenizer, self.rows) > self.budget:
            self.rows.pop()
            self.omitted['final_budget'] += 1
        return self.rows


def run_replays(folder, config):
    report = read_json(folder / 'solver/report.json')
    records = []
    for query in [q for q in report['queries'] if q['result'] in ('sat', 'unknown')][:config['max_queries']]:
        source = (folder / 'solver' / query['file']).resolve()
        if not source.is_relative_to((folder / 'solver').resolve()):
            raise ValueError('Query outside solver directory')
        for kind, timeout in (('base', 20), ('scope', 20)):
            output = folder / kind / query['id']
            process_path = output / 'process.json'
            if not process_path.exists():
                print('COLLECT', folder.name, query['id'], kind, flush=True)
                command = [sys.executable, '-m', 'claude_scope', 'worker-' + kind,
                           '--query', str(source), '--output', str(output.resolve())]
                write_json(process_path, execute(command, timeout, env=api_env()))
        records.append(query)
    return records


def base_packet(folder, queries, context, tokenizer, config):
    payload = {'scope': 'separate diagnostic API replays, not original Verus search',
               'query_to_source_alignment': 'not established', 'queries': []}
    grouped = {}
    available = []
    omissions = Counter()
    for query in queries:
        output = folder / 'base' / query['id']
        call = read_json(output / 'process.json')
        path = output / 'report.json'
        if call['returncode'] or call['timed_out'] or not path.exists():
            omissions['failed_replay'] += 1
            continue
        report = read_json(path)
        if report.get('status') != 'completed' or report.get('result') != query['result']:
            omissions['discordant_or_incomplete'] += 1
            continue
        item = {'id': query['id'], 'namespace': 'base:' + query['id'] + ':' + digest(path.read_bytes())[:16],
                'query_sha256': digest((folder / 'solver' / query['file']).read_bytes()),
                'original_result': query['result'], 'replay_result': report['result'],
                'reason_unknown': report.get('reason_unknown'), 'diagnostic_timeout_ms': 5000,
                'statistics': selected_statistics(report.get('statistics', {}), normalize=True),
                'observed_instances': report.get('instantiations_observed'),
                'saved_instances': report.get('instantiations_saved'),
                'callback_errors': report.get('callback_errors'), 'quantifiers': []}
        payload['queries'].append(item)
        available.append((query, report))
        path = output / 'instantiations.jsonl'
        if path.exists():
            for line in path.read_text(encoding='utf-8').splitlines():
                event = json.loads(line)
                key = (query['id'], event['quantifier_smt'])
                if key not in grouped:
                    score, category = rank(key[1], context)
                    grouped[key] = {'rank': score, 'category': category, 'events': []}
                if event not in grouped[key]['events']:
                    grouped[key]['events'].append(event)
    used = tokens(tokenizer, payload) + 256
    if used > config['internals_token_budget']:
        raise ValueError('Base metadata alone exceeds budget')
    selected, costs, background, order = {}, {}, Counter(), []
    lookup = {q['id']: q for q in payload['queries']}
    for depth in range(config['max_instances_each']):
        for key, group in sorted(grouped.items(), key=lambda pair: (pair[1]['rank'], pair[0])):
            if len(group['events']) <= depth:
                continue
            if key not in selected and (len(selected) >= config['max_quantifiers'] or
                    group['category'] in ('representation', 'other_background') and background[group['category']] >= 2):
                omissions['group_limit'] += 1
                continue
            old = selected.get(key)
            trial = copy.deepcopy(old) if old else {
                'id': 'Q' + str(len(selected) + 1), 'quantifier_smt': key[1],
                'formula_sha256': digest(key[1].encode()), 'selection_category': group['category'], 'instances': []}
            trial['instances'].append({name: group['events'][depth][name] for name in
                                      ('binding_terms_callback_order', 'clause_literals_smt')})
            if len(dump(trial)) > config['internals_token_budget'] * 8:
                omissions['character_cap'] += 1
                continue
            cost = tokens(tokenizer, trial) + 8
            if used + cost - costs.get(key, 0) > config['internals_token_budget']:
                omissions['event_budget'] += 1
                continue
            used += cost - costs.get(key, 0)
            costs[key] = cost
            if old is None:
                lookup[key[0]]['quantifiers'].append(trial)
                background[group['category']] += 1
            else:
                lookup[key[0]]['quantifiers'][lookup[key[0]]['quantifiers'].index(old)] = trial
            selected[key] = trial
            order.append((key[0], trial))
    while tokens(tokenizer, payload) > config['internals_token_budget']:
        query_id, group = order.pop()
        if group in lookup[query_id]['quantifiers']:
            lookup[query_id]['quantifiers'].remove(group)
            omissions['final_budget_group'] += 1
    return payload, available, dict(omissions)


def complement_packet(folder, base, available, context, tokenizer, config):
    query_rows, candidates = [], []
    omissions = Counter()
    for query, report in available:
        path = folder / 'base' / query['id'] / 'input-quantifiers.json'
        if not path.exists():
            omissions['inventory_missing'] += 1
            continue
        data = read_json(path)
        incomplete = data['ast_node_limit_hit'] or bool(data['quantifiers_not_saved'])
        exact, outer = report['instantiations_by_exact_formula'], report['instantiations_by_outer_qid']
        frequency = Counter(q['qid'] for q in data['quantifiers'] if q['qid'])
        matching = {m['formula_sha256']: m for m in data['matching']}
        base_query = next(q for q in base['queries'] if q['id'] == query['id'])
        query_rows.append({'id': query['id'], 'namespace': base_query['namespace'],
            'inventory_incomplete': incomplete, 'callback_errors': report['callback_errors'],
            'input_quantifiers_found': data['quantifiers_found'],
            'observed_profile_for_base_groups': [{
                'group_id': q['id'], 'formula_sha256': q['formula_sha256'],
                'observed_exact_formula_events': exact.get(q['formula_sha256'], 0),
                'saved_instances_exposed_in_base': len(q['instances'])} for q in base_query['quantifiers']]})
        if incomplete or report['callback_errors']:
            omissions['incomplete_observation_query'] += 1
            continue
        for q in data['quantifiers']:
            if exact.get(q['formula_sha256'], 0) or outer.get(q['qid'], 0):
                continue
            if not q['qid'] or frequency[q['qid']] != 1:
                omissions['ambiguous_or_missing_qid'] += 1
                continue
            score, category = rank(q['quantifier_smt'] or '', context)
            if category not in ('candidate_annotation', 'candidate_definition', 'operation_related_library'):
                continue
            if not q['quantifier_smt']:
                omissions['formula_not_saved'] += 1
                continue
            item = {**q, 'query_id': query['id'], 'namespace': base_query['namespace'],
                    'selection_category': category, 'observed_exact_formula_events': 0,
                    'observed_unique_qid_events': 0, 'observation_status': 'no_event_observed',
                    'input_term_examples': [{**t, 'examples_smt': t['examples_smt'][:2]}
                        for t in matching[q['formula_sha256']]['terms_by_same_root_symbol']]}
            item.pop('explicit_patterns_smt', None)
            candidates.append(((score, query['id'], q['formula_sha256']), item))
    result = {'scope': 'loaded replay input, not active E-matching database',
              'absence_meaning': 'no callback event observed; activation/elimination unknown',
              'queries': query_rows, 'quantifiers_without_observed_events': []}
    remaining = config['complement_token_budget'] - tokens(tokenizer, result) - 128
    if remaining < 0:
        raise ValueError('Complement metadata exceeds budget')
    budget = ListBudget(tokenizer, remaining)
    library = 0
    for _, row in sorted(candidates, key=lambda pair: pair[0]):
        if len(budget.rows) >= config['max_unobserved_quantifiers'] or (
                row['selection_category'] == 'operation_related_library' and library >= 2):
            omissions['quantifier_limit'] += 1
            continue
        if budget.add(row):
            library += row['selection_category'] == 'operation_related_library'
    result['quantifiers_without_observed_events'] = budget.finish()
    while tokens(tokenizer, result) > config['complement_token_budget']:
        result['quantifiers_without_observed_events'].pop()
        omissions['final_budget'] += 1
    omissions.update(budget.omitted)
    return result, dict(omissions)


def scope_blocks(exports, base, context, tokenizer, config):
    x, y = ListBudget(tokenizer, config['x_budget']), ListBudget(tokenizer, config['y_budget'])
    omissions = Counter()
    base_formulas = defaultdict(list)
    for query in base['queries']:
        for q in query['quantifiers']:
            base_formulas[(query['query_sha256'], q['formula_sha256'])].append(query['namespace'] + '/' + q['id'])
    crosswalk = []
    for evidence in exports:
        data, query = evidence['data'], evidence['query']
        quants = {q['id']: q for q in data['quantifiers']}
        nodes = {n['id']: n for n in data['nodes']}
        by_reference, adjacency = defaultdict(list), defaultdict(list)
        for node in data['nodes']:
            by_reference[node['reference']].append(node['id'])
        for index, edge in enumerate(data['edges']):
            adjacency[edge['from']].append(index)
            adjacency[edge['to']].append(index)
        instances, behaviours = defaultdict(list), defaultdict(list)
        for inst in data['instances']:
            instances[inst['quantifier']].append(inst)
        for behaviour in data['behaviours']:
            for qid in behaviour['quantifiers']:
                behaviours[qid].append(behaviour)
        linked = {}
        for qid, quant in quants.items():
            sha = digest(quant['formula'].encode())
            linked[qid] = base_formulas.get((query['query_sha256'], sha), [])
            if linked[qid]:
                crosswalk.append({'scope_namespace': query['namespace'], 'scope_quantifier': qid,
                    'base_groups': linked[qid], 'relation': 'exact printed formula only, separate replays'})
        profiles = sorted(data['profiles'], key=lambda p: (
            not bool(linked.get(p['quantifier'])), rank(quants.get(p['quantifier'], {}).get('formula', ''), context)[0],
            -p['total_cost'], p['quantifier'], str(p.get('pattern'))))
        omissions['unexamined_profiles'] += max(0, len(profiles) - config['scope_profile_limit'])
        for profile in profiles[:config['scope_profile_limit']]:
            qid = profile['quantifier']
            sample = instances[qid][:3]
            known = {node for inst in sample for node in by_reference[inst['id']]}
            edge_ids, frontier = set(), set(known)
            for _ in range(2):
                following = set()
                for node in sorted(frontier):
                    for index in adjacency[node]:
                        if len(edge_ids) >= 24:
                            break
                        edge = data['edges'][index]
                        edge_ids.add(index)
                        following.update((edge['from'], edge['to']))
                frontier = following - known
                known.update(following)
            row = {'query': query, 'quantifier': quants.get(qid), 'profile': profile,
                   'base_formula_groups': linked.get(qid, []),
                   'behaviours': behaviours[qid], 'instances': sample,
                   'behaviour_analysis': data.get('behaviour_analysis', 'completed'),
                   'instance_sample_scope': 'quantifier-level, not necessarily this profile pattern',
                   'nodes': [nodes[n] for n in sorted(known)],
                   'edges': [data['edges'][i] for i in sorted(edge_ids)],
                   'graph_scope': 'two hops, at most 24 edges; other dependencies omitted',
                   'native_reference_scope': 'matching IDs outside retained graph may be unresolved'}
            x.add(row)
        proofs = {p['id']: p for p in data['proofs']}
        roots = sorted(enumerate(data['proofs']), key=lambda pair: (
            pair[1]['rule'] in ('PR_ASSERTED', 'PR_HYPOTHESIS', 'PR_REFL'), -pair[0]))
        omissions['unexamined_proof_roots'] += max(0, len(roots) - config['scope_proof_root_limit'])
        for _, step in roots[:config['scope_proof_root_limit']]:
            todo, closure = [step['id']], {}
            complete = True
            while todo:
                key = todo.pop()
                if key in closure:
                    continue
                if key not in proofs or len(closure) >= config['scope_proof_closure_limit']:
                    complete = False
                    break
                closure[key] = proofs[key]
                todo.extend(proofs[key]['prerequisites'])
            if complete:
                y.add({'query': query, 'root': step['id'], 'steps': list(closure.values()),
                       'frame_context': 'native frame IDs; active-frame lifecycle is not reconstructed',
                       'scope': 'partial replay proof; hypotheses and frames remain local'})
            else:
                omissions['incomplete_proof_closure'] += 1
    return {'X': x.finish(), 'Y': y.finish(), 'crosswalk': crosswalk,
            'omissions': {**dict(omissions), 'X': dict(x.omitted), 'Y': dict(y.omitted)}}


def build(folder, original, candidate, verification, tokenizer, config, exporter):
    destination = folder / 'evidence.json'
    if destination.exists():
        return read_json(destination)
    context = source_context(candidate, verification)
    write_json(folder / 'source-context.json', context)
    queries = run_replays(folder, config)
    base, available, base_omissions = base_packet(folder, queries, context, tokenizer, config)
    complement, complement_omissions = complement_packet(folder, base, available, context, tokenizer, config)
    common = structure({'internals': base, 'complement': complement})
    assert restore(common) == {'internals': base, 'complement': complement}
    exports, collection = [], []
    for query in queries:
        output = folder / 'scope' / query['id']
        call = read_json(output / 'process.json')
        path = output / 'replay.json'
        status = {'query_id': query['id'], 'original_result': query['result']}
        if call['returncode'] or call['timed_out'] or not path.exists():
            status['status'] = 'replay_failed_or_resource_limit'
        else:
            replay = read_json(path)
            status['replay'] = replay
            if replay['result'] != query['result']:
                status['status'] = 'discordant_result_withheld'
            else:
                trace_sha = digest((output / 'trace.log').read_bytes())
                if not (output / 'export-process.json').exists():
                    print('EXPORT', folder.name, query['id'], 'Scope', flush=True)
                    export_command = [sys.executable, '-m', 'claude_scope', 'worker-export', '--query', str(output / 'trace.log')]
                    full = execute(export_command + ['--output', str(output / 'export-full.json')], 30)
                    write_json(output / 'export-full-process.json', full)
                    if full['timed_out'] or full['returncode'] in (-6, -9, -25):
                        parsed = execute(export_command + ['--output', str(output / 'export.json'), '--without-behaviours'], 60)
                        parsed['mode'] = 'without_behaviours_after_full_timeout'
                        parsed['full_attempt_seconds'] = full['seconds']
                        write_json(output / 'export-core-process.json', parsed)
                    else:
                        parsed = {**full, 'mode': 'full'}
                        if not full['returncode'] and (output / 'export-full.json').exists():
                            write_json(output / 'export.json', read_json(output / 'export-full.json'))
                    write_json(output / 'export-process.json', parsed)
                parsed = read_json(output / 'export-process.json')
                if parsed['returncode'] or parsed['timed_out'] or not (output / 'export.json').exists():
                    status['status'] = 'parser_failed_or_timeout'
                else:
                    status['status'] = 'available'
                    data = read_json(output / 'export.json')
                    status['inventory'] = {name: len(data[name]) for name in
                        ('quantifiers', 'instances', 'profiles', 'behaviours', 'nodes', 'edges', 'proofs')}
                    status['inventory']['behaviour_analysis'] = data.get('behaviour_analysis', 'completed')
                    status['inventory']['native_counts'] = data.get('native_counts')
                    status['inventory']['export_limits'] = data.get('export_limits')
                    namespace = 'scope:' + query['id'] + ':' + trace_sha[:16]
                    exports.append({'query': {'id': query['id'], 'namespace': namespace,
                        'query_sha256': replay['query_sha256'], 'trace_sha256': trace_sha,
                        'rendering': data.get('rendering'),
                        'parser_errors': data.get('parser_errors', []),
                        'original_result': query['result'], 'replay_result': replay['result']},
                        'data': data})
        collection.append(status)
    extras = scope_blocks(exports, base, context, tokenizer, config)
    value = {'common': common, 'common_sha256': digest(dump(common).encode()), 'scope': extras,
             'scope_collection': collection,
             'base_omissions': base_omissions, 'complement_omissions': complement_omissions,
             'selected_base_groups': sum(len(q['quantifiers']) for q in base['queries']),
             'selected_instances': sum(len(g['instances']) for q in base['queries'] for g in q['quantifiers']),
             'selected_unobserved': len(complement['quantifiers_without_observed_events']),
             'tokens': {'raw_base': tokens(tokenizer, base), 'raw_complement': tokens(tokenizer, complement),
                       'common': tokens(tokenizer, common), 'X': tokens(tokenizer, extras['X']),
                       'Y': tokens(tokenizer, extras['Y'])}}
    write_json(destination, value)
    return value
