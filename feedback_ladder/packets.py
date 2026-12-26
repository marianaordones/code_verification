"""Build one selected superset; derive nested content arms without reselection."""
import copy
import json
from collections import Counter

from baseline.storage import digest
from feedback_diagnostics.formulas import key
from repair_study.relevance import rank
from scope_ablation.selection import order_groups

ARMS=('A0','A1','A2','A3','A4','A5')
API_STATS=('conflicts','decisions','propagations','arith conflicts','rlimit count','time')
TRACE_STATS=('instantiations','ematching_quantifier_events','mbqi_events','theory_solving_events',
    'axiom_events','quantifiers','ground_terms_enodes','given_equalities','given_equalities_nontrivial',
    'transitive_equalities','transitive_equalities_with_errors','proof_steps',
    'nontrivial_non_quantifier_proof_steps','cdcl_tree_nodes')


def behaviours(group):
    """No repeated false flag; preserve weaker detections with a possible_ prefix."""
    levels={}
    for item in group.get('_behaviours',[]):
        name=item['kind'].lower().replace(' ','_').replace('-','_')
        levels[name]=levels.get(name,True) and item['suspicious']
    return [('possible_' if suspicious else '')+name for name,suspicious in levels.items()]


class Pool:
    def __init__(self,rows):self.rows=rows
    def get(self,q):
        row=copy.deepcopy(self.rows[q['query_sha256']])
        # The legacy ordering helper requires a numeric sorting key for alerts.
        # This fallback is only for ranking; exposed metrics retain their nulls.
        for g in row['groups']:
            if g['metrics']['observed_instantiation_events'] is None:g['metrics']['observed_instantiation_events']=0
        return row


def token_count(tokenizer,value):
    text=json.dumps(value,ensure_ascii=False,indent=2)
    return tokenizer.count_text(text) if hasattr(tokenizer,'count_text') else len(tokenizer.encode(text,add_special_tokens=False))


def select(base,pools,tokenizer,config):
    """Select formulas even if no cross-replay callback sample was recovered."""
    result=copy.deepcopy(base);groups=[];seen=set();audit={'policy':'behaviour/relevance/activity; formulas need not have callback samples','budget_omissions':0}
    for query in result['queries']:
        for g in Pool(pools).get(query)['groups']:
            identity=(query['id'],g['quantifier_smt'])
            if identity in seen:continue
            seen.add(identity);g['query_id']=query['id'];g['id']=query['id']+'/'+digest(g['quantifier_smt'].encode())
            groups.append(g)
    ordered=order_groups(groups);selected={}
    for g in ordered:
        if len(selected)>=config.get('max_quantifiers',50):break
        trial=copy.deepcopy(result);query=next(q for q in trial['queries'] if q['id']==g['query_id'])
        query['quantifiers'].append({'selection_category':g['origin'],'quantifier_smt':g['quantifier_smt'],
            'instances':copy.deepcopy(g['_instances'][:1])})
        if token_count(tokenizer,trial)<=config['base_token_budget']:result=trial;selected[g['id']]=g
        else:audit['budget_omissions']+=1
    for depth in range(1,config.get('max_instances_each',3)):
        for g in selected.values():
            if len(g['_instances'])<=depth:continue
            trial=copy.deepcopy(result);query=next(q for q in trial['queries'] if q['id']==g['query_id'])
            row=next(q for q in query['quantifiers'] if q['quantifier_smt']==g['quantifier_smt'])
            event=g['_instances'][depth]
            if event in row['instances']:continue
            row['instances'].append(copy.deepcopy(event))
            if token_count(tokenizer,trial)<=config['base_token_budget']:result=trial
            else:audit['budget_omissions']+=1
    exact=len(tokenizer.encode(json.dumps(result,ensure_ascii=False,indent=2),add_special_tokens=False))
    if exact>config['base_token_budget']:raise ValueError('Exact base-selection token budget exceeded')
    audit.update(available_groups=len(groups),selected_groups=len(selected),
        selected_instances=sum(len(g['instances']) for q in result['queries'] for g in q['quantifiers']),
        selected_groups_without_samples=sum(not g['instances'] for q in result['queries'] for g in q['quantifiers']))
    return result,audit


def build(reader,prefix,context,assets,tokenizer,config):
    """Same saved query inputs/API/trace evidence for every initial arm and seed.

    Later repairs use this same function on the current candidate's cached replay.
    No API count is substituted for missing trace quantifier metrics.
    """
    root=prefix.rstrip('/')+'/' if prefix else ''
    report=reader.read(root+'solver/report.json') if reader.exists(root+'solver/report.json') else {'queries':[]}
    failed=[q for q in report['queries'] if q['result'] in ('sat','unknown')]
    evidence=assets.evidence
    base={'captured_failing_queries':len(failed),'query_limit':config['max_queries'],'queries':[]}
    pools={};inventories=[];audit={'queries':[],'behaviour_policy':config['behaviour_policy']}
    for q in failed[:config['max_queries']]:
        filename=root+'solver/'+q['file']
        if not reader.exists(filename):continue
        sha=digest(reader.raw(filename));meta={'id':q['id'],'query_sha256':sha}
        data=assets.get(meta)
        api=data['api_report']
        replay_id=data.get('reference_query_id') or q['id']
        process_path=root+'scope-collection/'+replay_id+'/api/process.json'
        process=reader.read(process_path) if reader.exists(process_path) else None
        process_failed=process is not None and (process.get('returncode')!=0 or process.get('timed_out'))
        if process_failed or not api or api.get('error') or api.get('status')!='completed' or api.get('result')!=q['result']:
            audit['queries'].append({'id':q['id'],'omitted':'callback_unavailable_or_discordant'});continue
        canonical={k.replace('-',' ').replace('_',' '):v for k,v in api.get('statistics',{}).items()}
        trace=data['scope_statistics'] or {}
        statistics={**{k:canonical.get(k) for k in API_STATS},**{k:trace.get(k) for k in TRACE_STATS}}
        groups=copy.deepcopy(data['groups'])
        # The trace can be unavailable while valid API evidence remains. Retain
        # those formulas with null metrics, not invented zero counts.
        if not groups:
            events_path=root+'scope-collection/'+replay_id+'/api/instantiations.jsonl'
            grouped={}
            if reader.exists(events_path):
                for line in reader.raw(events_path).decode('utf-8').splitlines():
                    if not line.strip():continue
                    event=json.loads(line);formula=event['quantifier_smt']
                    grouped.setdefault(formula,[])
                    row={k:event[k] for k in ('binding_terms_callback_order','clause_literals_smt')}
                    if row not in grouped[formula]:grouped[formula].append(row)
            for formula,samples in grouped.items():
                priority,category=rank(formula,context)
                groups.append({'id':q['id']+'/api-'+digest(formula.encode()),'query_id':q['id'],
                    'quantifier_smt':formula,'origin':category,'_rank':priority,'_behaviours':[],
                    '_instances':samples,'metrics':{'observed_instantiation_events':None,'average_cost':None,'multiplicativity':None}})
        data={**data,'groups':groups};pools[sha]=data
        base['queries'].append({**meta,'original_result':q['result'],'replay_result':api['result'],
            'reason_unknown':api.get('reason_unknown'),'diagnostic_timeout_ms':5000,
            'statistics':statistics,'callback_errors':api.get('callback_errors'),'quantifiers':[]})
        inventory_path=root+'scope-collection/'+replay_id+'/api/input-quantifiers.json'
        if reader.exists(inventory_path):
            inv=reader.read(inventory_path);frequency=Counter(x.get('qid') for x in inv['quantifiers'] if x.get('qid'))
            absent=sum(bool(x.get('qid')) and frequency[x['qid']]==1 and
                not api.get('instantiations_by_exact_formula',{}).get(x['formula_sha256'],0) and
                not api.get('instantiations_by_outer_qid',{}).get(x['qid'],0) for x in inv['quantifiers'])
            inventories.append({'id':q['id'],'input_quantifiers_found':inv['quantifiers_found'],
                'inventory_incomplete':bool(inv['ast_node_limit_hit'] or inv['quantifiers_not_saved']),
                'no_events_observed_with_unique_qid':absent,'callback_errors':api.get('callback_errors')})
        audit['queries'].append({'id':q['id'],'query_sha256':sha,'trace_metrics_available':bool(trace),
            'available_groups':len(groups),'fragment_available':bool(data['fragment'])})
    if not base['queries']:return None,{**audit,'availability':'no_concordant_callback_queries'}
    base,selection=select(base,pools,tokenizer,config);audit['selection']=selection
    for q in base['queries']:
        pool=pools[q['query_sha256']]['groups'];index={};exact_index={}
        for g in pool:
            exact_index.setdefault(g['quantifier_smt'],[]).append(g)
            fingerprint=key(g['quantifier_smt'])
            if fingerprint:index.setdefault(fingerprint,[]).append(g)
        for g in q['quantifiers']:
            g['formula_sha256']=digest(g['quantifier_smt'].encode())
            matches=exact_index.get(g['quantifier_smt'],[]) or index.get(key(g['quantifier_smt']),[])
            matched=matches[0] if len(matches)==1 else None
            g['quantifier_metrics']=copy.deepcopy(matched['metrics']) if matched else {
                'observed_instantiation_events':None,'average_cost':None,'multiplicativity':None}
            detected=behaviours(matched) if matched else []
            if detected:g['detected_behaviours']=detected
    exposed=[g for q in base['queries'] for g in q['quantifiers']]
    audit['selected_groups_with_behaviour']=sum(bool(g.get('detected_behaviours')) for g in exposed)
    audit['selected_groups_without_trace_count']=sum(g['quantifier_metrics']['observed_instantiation_events'] is None for g in exposed)
    complement={'queries':inventories,'quantifiers_without_observed_events':[]}
    valid_ids={q['id'] for q in base['queries']}
    candidates=[g for g in evidence.get('unobserved',[]) if g['query_id'] in valid_ids]
    for g in candidates:
        if len(complement['quantifiers_without_observed_events'])>=config['max_unobserved_quantifiers']:break
        row=copy.deepcopy(g)
        for field in ('observed_exact_formula_events','observed_unique_qid_events','scope','absence_meaning'):row.pop(field,None)
        trial=copy.deepcopy(complement);trial['quantifiers_without_observed_events'].append(row)
        if token_count(tokenizer,trial)<=config['complement_token_budget']:complement=trial
    while complement['quantifiers_without_observed_events'] and len(tokenizer.encode(json.dumps(complement,ensure_ascii=False,indent=2),add_special_tokens=False))>config['complement_token_budget']:
        complement['quantifiers_without_observed_events'].pop()
    audit['unobserved_candidates']=len(candidates)
    audit['unobserved_selected']=len(complement['quantifiers_without_observed_events'])
    fragments=[]
    for q in base['queries']:
        fragment=pools[q['query_sha256']]['fragment']
        if fragment:fragments.append({'query_id':q['id'],'query_sha256':q['query_sha256'],**copy.deepcopy(fragment)})
    # Insertion order intentionally puts fragments before any query statistics.
    full={'base':{'query_fragments':fragments,**base},'complement':complement}
    return full,audit


def derive(full,arm):
    if arm not in ARMS:raise ValueError('Unknown arm: '+arm)
    if arm=='A0' or full is None:return None
    result=copy.deepcopy(full)
    if arm!='A5':result['base'].pop('query_fragments',None)
    if arm in ('A1','A2','A3'):result['complement']=None
    for q in result['base']['queries']:
        if arm=='A1':q.pop('quantifiers',None)
        elif arm=='A2':
            for g in q['quantifiers']:g.pop('instances',None)
    return result
