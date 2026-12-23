"""New metadata, but API event universe and historical relevance/caps/rounds."""
from collections import defaultdict
import copy
import json

from baseline.storage import digest
from repair_study.relevance import rank
from .formulas import key


def build(reader,prefix,context,evidence,fits,config):
    packet={k:copy.deepcopy(evidence[k]) for k in ('scope','queries','problem_behaviours')}
    packet['quantifiers']=[]
    audit={'policy':'API events; historical relevance rank; two groups per generic category; round-robin instances',
           'available_api_groups':0,'unmatched_scope_metrics':0,'group_budget_omissions':0,
           'instance_budget_omissions':0,'generic_cap_omissions':0,'group_limit_omissions':0}
    if not fits(packet):
        for q in reversed(packet['queries']):
            q['query_fragment']=None
            if fits(packet):break
    if not fits(packet):raise ValueError('Minimal new metadata does not fit')
    scope_index=defaultdict(list)
    for q in evidence['groups']:
        fingerprint=key(q['quantifier_smt'])
        if fingerprint:scope_index[(q['query_id'],fingerprint)].append(q)
    raw=[]
    for query in packet['queries']:
        name=(prefix+'/' if prefix else '')+'scope-collection/'+query['id']+'/api/instantiations.jsonl'
        if not reader.exists(name):continue
        grouped={}
        for line in reader.raw(name).decode('utf-8').splitlines():
            if not line:continue
            e=json.loads(line);formula=e['quantifier_smt']
            grouped.setdefault(formula,[])
            instance={k:e[k] for k in ('binding_terms_callback_order','clause_literals_smt')}
            if instance not in grouped[formula]:grouped[formula].append(instance)
        frequency=defaultdict(int)
        for formula in grouped:
            fingerprint=key(formula)
            if fingerprint:frequency[fingerprint]+=1
        for i,(formula,events) in enumerate(grouped.items(),1):
            fingerprint=key(formula);matches=scope_index.get((query['id'],fingerprint),[])
            linked=matches[0] if fingerprint and len(matches)==1 and frequency[fingerprint]==1 else None
            score,origin=rank(formula,context)
            # Keep query-local identity from Scope only after a unique match.
            ident=linked['id'] if linked else query['id']+'/API-'+str(i)
            qid=linked.get('qid') if linked else None
            if qid is None:
                from repair_study.relevance import qids
                names=qids(formula);qid=names[0] if names else None
            raw.append({'id':ident,'query_id':query['id'],'qid':qid,'origin':origin,
                'selection_reasons':['legacy_relevance',origin], 'quantifier_smt':formula,
                'metrics':copy.deepcopy(linked['metrics']) if linked else {
                    'observed_instantiation_events':None,'average_cost':None,'multiplicativity':None},
                '_rank':score,'_instances':events})
            audit['unmatched_scope_metrics']+=linked is None
    audit['available_api_groups']=len(raw)
    ordered=sorted(raw,key=lambda q:q['_rank'])  # stable ties, as the old selector
    selected={};generic=defaultdict(int)
    for depth in range(3):
        for group in ordered:
            if len(group['_instances'])<=depth:continue
            ident=group['id'];new=ident not in selected
            if new and len(selected)>=50:
                if depth==0:audit['group_limit_omissions']+=1
                continue
            if new and group['origin'] in ('representation','other_background') and generic[group['origin']]>=2:
                if depth==0:audit['generic_cap_omissions']+=1
                continue
            trial=copy.deepcopy(packet)
            row=next((q for q in trial['quantifiers'] if q['id']==ident),None)
            if row is None:
                row={k:copy.deepcopy(v) for k,v in group.items() if not k.startswith('_')}
                row['instances']=[];trial['quantifiers'].append(row)
            row['instances'].append(copy.deepcopy(group['_instances'][depth]))
            if fits(trial):
                packet=trial
                if new:selected[ident]=True;generic[group['origin']]+=1
            else:audit['group_budget_omissions' if new else 'instance_budget_omissions']+=1
    def references(p):
        ids={q['id'] for q in p['quantifiers']}
        for b in p['problem_behaviours']:
            b['not_exposed_quantifier_ids']=[q for q in b['quantifier_ids'] if q not in ids]
    references(packet)
    while packet['quantifiers'] and not fits(packet):
        packet['quantifiers'].pop();audit['group_budget_omissions']+=1;references(packet)
    if not fits(packet):raise ValueError('Final new metadata does not fit')
    audit['selected_groups']=len(packet['quantifiers'])
    audit['selected_instances']=sum(len(q['instances']) for q in packet['quantifiers'])
    audit['origins']={k:sum(q['origin']==k for q in packet['quantifiers']) for k in (
        'candidate_annotation','candidate_definition','operation_related_library','other_background','representation')}
    return packet,audit
