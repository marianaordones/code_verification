"""Deterministic selection and paired packet construction; no solver dependencies."""
import copy
import json

from diagnostics.z3_probe import commands, head
from repair_study.relevance import rank
from .formulas import parse

ARMS = ('no_internals', 'quantifiers', 'instances', 'instances_unobserved')
INSTANCE_FIELDS = ('binding_terms_callback_order', 'clause_literals_smt')


def fragment(text, tokenizer, limit=4096):
    scopes = [[]]
    for cmd in commands(text):
        kind = head(cmd)
        if kind == 'push':
            args=parse(cmd)
            for _ in range(int(args[1]) if len(args)>1 else 1): scopes.append([])
        elif kind == 'pop':
            args=parse(cmd); n=int(args[1]) if len(args)>1 else 1
            if n >= len(scopes): raise ValueError('Invalid SMT scope stack')
            if n: del scopes[-n:]
        elif kind == 'reset': scopes = [[]]
        elif kind == 'reset-assertions': scopes = [[]]
        elif kind == 'assert': scopes[-1].append(cmd)
        elif kind == 'check-sat': break
    assertions = [c for scope in scopes for c in scope]
    if not assertions: return None
    value = assertions[-1]
    ids = tokenizer.encode(value, add_special_tokens=False)
    marker = '\n; [... middle omitted: textual fragment, not standalone SMT ...]\n'
    complete = len(ids) <= limit
    if not complete:
        budget = max(0, limit-len(tokenizer.encode(marker, add_special_tokens=False))-16)
        left = budget//2; right = budget-left
        while True:
            value = tokenizer.decode(ids[:left]) + marker + tokenizer.decode(ids[-right:])
            if len(tokenizer.encode(value, add_special_tokens=False)) <= limit: break
            left -= 1; right -= 1
            if min(left, right) < 1: raise ValueError('Fragment budget too small')
    return {'selection': 'last_active_assertion_before_check_sat', 'complete': complete, 'smt': value}


def order_groups(groups):
    by_id = {q['id']: q for q in groups}
    key = lambda q: (q['query_id'], q['id'])
    used, output = set(), []
    def take(q):
        if q['id'] in used: return False
        used.add(q['id']); output.append(q); return True
    # Round-robin between behaviour records; confirmed before suspicious.
    queues = {}
    for q in groups:
        for b in q.get('_behaviours', []):
            queues.setdefault((b['suspicious'], b['key']), []).append(q)
    for queue in queues.values():
        queue.sort(key=lambda q: (-q['metrics']['observed_instantiation_events'], key(q)))
    for suspicious in (False, True):
        labels=[label for label in sorted(queues) if label[0]==suspicious]
        while any(queues[label] for label in labels):
            for label in labels:
                if queues[label]: take(queues[label].pop(0))
    relevant = sorted((q for q in groups if q['origin'] in (
        'candidate_annotation','candidate_definition','operation_related_library')),
        key=lambda q: (q['_rank'], key(q)))
    rankings = []
    for field in ('observed_instantiation_events','average_cost','multiplicativity'):
        rankings.append(sorted((q for q in groups if q['metrics'].get(field) is not None and q['metrics'][field] > 0),
                               key=lambda q: (-q['metrics'][field], key(q))))
    dynamics = []
    seen = set()
    while any(rankings):
        for queue in rankings:
            while queue and queue[0]['id'] in seen: queue.pop(0)
            if queue:
                q = queue.pop(0); seen.add(q['id']); dynamics.append(q)
    # Alternate source relevance / activity. Duplicates do not consume a turn.
    queues = [relevant, dynamics]
    while any(queues):
        for queue in queues:
            while queue and queue[0]['id'] in used: queue.pop(0)
            if queue: take(queue.pop(0))
    for q in sorted(groups, key=lambda q: (q['origin']=='representation',q['_rank'],key(q))): take(q)
    assert len(output) == len(by_id)
    return output


def public(q):
    return {k: copy.deepcopy(v) for k,v in q.items() if not k.startswith('_')}


def build_packets(evidence, fits, config):
    """Construct the largest common core using the instances arm's actual prompt.

    Complement is appended only afterwards, so it never displaces core content.
    All fit checks include the same output reservation.
    """
    core = {k: copy.deepcopy(evidence[k]) for k in ('scope','queries','problem_behaviours')}
    core['quantifiers'] = []
    audit = {'available_groups':len(evidence['groups']), 'group_limit_omissions':0,
             'budget_group_omissions':0, 'instance_budget_omissions':0,
             'complement_budget_omissions':0, 'metadata_reduced':False}
    if not fits(core):
        # Drop whole optional query fragments, never the program or diagnostics.
        for q in reversed(core['queries']):
            if q.get('query_fragment'):
                q['query_fragment'] = None; audit['metadata_reduced'] = True
                if fits(core): break
    if not fits(core):
        raise ValueError('Program + diagnostics + minimal query metadata exceed context')
    selected = []
    for group in order_groups(evidence['groups']):
        if len(selected) >= config['max_quantifiers']:
            audit['group_limit_omissions'] += 1; continue
        q = public(group); q['instances'] = []
        # The first instance is tried with the new group: later rounds cannot
        # be crowded out by first selecting many instance-free formulas.
        if group['_instances']: q['instances'].append(copy.deepcopy(group['_instances'][0]))
        trial = copy.deepcopy(core); trial['quantifiers'].append(q)
        if fits(trial): core = trial; selected.append(group)
        else: audit['budget_group_omissions'] += 1
    for depth in range(1, config['max_instances_each']):
        for group, row in zip(selected, core['quantifiers']):
            if len(group['_instances']) <= depth: continue
            trial = copy.deepcopy(core)
            next(q for q in trial['quantifiers'] if q['id']==row['id'])['instances'].append(
                copy.deepcopy(group['_instances'][depth]))
            if fits(trial): core = trial
            else: audit['instance_budget_omissions'] += 1
    selected_ids = {q['id'] for q in core['quantifiers']}
    # Behaviours keep a compact catalogue even when a formula was omitted.
    for behaviour in core['problem_behaviours']:
        behaviour['not_exposed_quantifier_ids'] = [q for q in behaviour['quantifier_ids'] if q not in selected_ids]
    while core['quantifiers'] and not fits(core):
        core['quantifiers'].pop(); audit['budget_group_omissions'] += 1
        selected_ids = {q['id'] for q in core['quantifiers']}
        for b in core['problem_behaviours']:
            b['not_exposed_quantifier_ids']=[q for q in b['quantifier_ids'] if q not in selected_ids]
    if not fits(core): raise ValueError('Behaviour references exceed context')
    with_extra = copy.deepcopy(core)
    with_extra['quantifiers_without_observed_events'] = []
    for item in evidence.get('unobserved', []):
        if len(with_extra['quantifiers_without_observed_events']) >= config['max_unobserved_quantifiers']: break
        trial = copy.deepcopy(with_extra); trial['quantifiers_without_observed_events'].append(item)
        if fits(trial): with_extra = trial
        else: audit['complement_budget_omissions'] += 1
    if not fits(with_extra): with_extra = copy.deepcopy(core)
    bare = copy.deepcopy(core)
    for q in bare['quantifiers']: q.pop('instances', None)
    packets = {'no_internals':None, 'quantifiers':bare, 'instances':core, 'instances_unobserved':with_extra}
    audit.update(selected_groups=len(core['quantifiers']), selected_instances=sum(len(q['instances']) for q in core['quantifiers']),
                 selected_unobserved=len(with_extra.get('quantifiers_without_observed_events', [])))
    return packets, audit
