"""Lossless base serialization and reference-closed, bounded Scope additions."""
import copy
import json

ARMS = ('C', 'CX', 'CY', 'G')


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), sort_keys=True)


def structure(value):
    # Every string is retained exactly. Repeated formulas/terms become references.
    table, reverse = {}, {}
    def visit(item):
        if isinstance(item, str):
            if item not in reverse:
                key = f's{len(table)+1}'
                reverse[item] = key
                table[key] = item
            return {'$ref': reverse[item]}
        if isinstance(item, list):
            return [visit(v) for v in item]
        if isinstance(item, dict):
            return {k: visit(v) for k, v in item.items()}
        return item
    root = visit(value)
    return {'schema': 'lossless-base-v1', 'strings': table, 'base': root}


def restore(packet):
    def visit(item):
        if isinstance(item, dict) and set(item) == {'$ref'} and isinstance(item['$ref'], str):
            return packet['strings'][item['$ref']]
        if isinstance(item, dict):
            return {k: visit(v) for k, v in item.items()}
        if isinstance(item, list):
            return [visit(v) for v in item]
        return item
    return visit(packet['base'])


def bounded(rows, budget, encode):
    selected = []
    for row in rows:
        trial = selected + [row]
        if len(encode(dump(trial))) <= budget:
            selected = trial
    return selected


def blocks(exports, tokenizer, config):
    """Bundles never cross replay/query boundaries. No undefined external edges."""
    x, y = [], []
    for evidence in exports:
        query = evidence['query']
        data = evidence['data']
        quants = {q['id']: q for q in data['quantifiers']}
        # Candidate quantifiers first, then largest observed search cost.
        profiles = sorted(data['profiles'], key=lambda p: (
            'user_candidate' not in str(quants.get(p['quantifier'], {})),
            -p['total_cost'], p['quantifier']))
        nodes = {n['id']: n for n in data['nodes']}
        for profile in profiles:
            qid = profile['quantifier']
            inst = [i for i in data['instances'] if i['quantifier'] == qid][:3]
            seed = {n['id'] for n in data['nodes'] if n['reference'] in {i['id'] for i in inst}}
            # Two edge hops, preserving all selected endpoint nodes.
            chosen_edges, known = [], set(seed)
            for _ in range(2):
                candidates = [e for e in data['edges'] if e['from'] in known or e['to'] in known]
                for e in candidates:
                    if e not in chosen_edges and len(chosen_edges) < 24:
                        chosen_edges.append(e)
                        known.update((e['from'], e['to']))
            x.append({'query': query, 'quantifier': quants.get(qid), 'profile': profile,
                'behaviours': [b for b in data['behaviours'] if qid in b['quantifiers']],
                'instances': inst, 'nodes': [nodes[k] for k in sorted(known)], 'edges': chosen_edges,
                'graph_scope': 'two-hop bounded neighbourhood; other dependencies omitted',
                'native_reference_scope': 'native match/instance IDs outside retained nodes may remain unresolved'})
        proofs = {p['id']: p for p in data['proofs']}
        # Prefer later intermediate inferences over a wall of input assertions.
        roots = sorted(enumerate(data['proofs']), key=lambda row: (
            row[1]['rule'] in ('PR_ASSERTED','PR_HYPOTHESIS','PR_REFL'), -row[0]))
        for _, step in roots:
            # Complete prerequisite closure or omit the entire proof bundle.
            todo, closure, incomplete = [step['id']], {}, False
            while todo:
                key = todo.pop()
                if key in closure:
                    continue
                if key not in proofs or len(closure) >= 128:
                    incomplete = True
                    break
                closure[key] = proofs[key]
                todo.extend(proofs[key]['prerequisites'])
            if not incomplete:
                y.append({'query': query, 'root': step['id'], 'steps': list(closure.values()),
                    'scope': 'partial replay derivation; keep hypotheses and frames; not an unconditional lemma'})
    encode = lambda s: tokenizer.encode(s, add_special_tokens=False)
    return {'X': bounded(x, config['x_budget'], encode), 'Y': bounded(y, config['y_budget'], encode),
        'availability': {'X_available_bundles': len(x), 'Y_available_bundles': len(y),
                         'queries': [e['query'] for e in exports]}}


def payload(base, extras, arm):
    if arm not in ARMS:
        raise ValueError('Unknown arm')
    result = {'C': copy.deepcopy(base)}
    if arm in ('CX', 'G'):
        result['X'] = extras['X']
    if arm in ('CY', 'G'):
        result['Y'] = extras['Y']
    result['availability'] = extras['availability'] if arm != 'C' else {'new_evidence': 'withheld_by_design'}
    return result
