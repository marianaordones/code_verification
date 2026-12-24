"""Packet-only transformations; preserve old formulas and samples except in the selector arm."""
import copy
import json

from baseline.storage import digest
from feedback_diagnostics.formulas import key
from scope_ablation.selection import order_groups
from repair_study.relevance import rank

ARMS=('new_selector','query_fragment','inline_counts','scope_metrics')


def profiles(packet):
    return {q['id']:q for q in ((packet or {}).get('complement') or {}).get('queries',[])}


def inline(packet):
    result=copy.deepcopy(packet)
    if not result:return result,{'moved':0,'missing':0}
    p=profiles(packet);audit={'moved':0,'missing':0}
    for query in (result.get('base') or {}).get('queries',[]):
        entries=p.get(query['id'],{}).get('observed_profile_for_base_groups',[])
        by_index={e['base_group_index']:e for e in entries}
        for i,q in enumerate(query['quantifiers']):
            e=by_index.get(i);sha=digest(q['quantifier_smt'].encode())
            if e and e['formula_sha256']!=sha:raise ValueError('Profile does not identify this exact quantifier')
            q['formula_sha256']=sha
            q['observed_exact_formula_events']=e['observed_exact_formula_events'] if e else None
            audit['moved' if e else 'missing']+=1
    for query in (result.get('complement') or {}).get('queries',[]):query.pop('observed_profile_for_base_groups',None)
    return result,audit


def add_fragments(packet,assets):
    result=copy.deepcopy(packet);audit={'matched':0,'missing':[]}
    for q in ((result or {}).get('base') or {}).get('queries',[]):
        a=assets.get(q);q['query_fragment']=a['fragment']
        if a['fragment']:audit['matched']+=1
        else:audit['missing'].append({'id':q['id'],'query_sha256':q['query_sha256']})
    return result,audit


def matching_group(formula,groups):
    fingerprint=key(formula)
    matches=[g for g in groups if fingerprint and key(g['quantifier_smt'])==fingerprint]
    return matches[0] if len(matches)==1 else None


def add_scope(packet,assets):
    result=copy.deepcopy(packet);audit={'matched_groups':0,'missing_groups':0,'queries_without_metrics':0}
    for q in ((result or {}).get('base') or {}).get('queries',[]):
        a=assets.get(q);q['scope_statistics']=a['scope_statistics']
        audit['queries_without_metrics']+=a['scope_statistics'] is None
        index={}
        for candidate in a['groups']:
            fingerprint=key(candidate['quantifier_smt'])
            if fingerprint:index.setdefault(fingerprint,[]).append(candidate)
        for group in q['quantifiers']:
            matches=index.get(key(group['quantifier_smt']),[])
            linked=matches[0] if len(matches)==1 else None
            group['scope_metrics']=copy.deepcopy(linked['metrics']) if linked else {
                'observed_instantiation_events':None,'average_cost':None,'multiplicativity':None}
            audit['matched_groups' if linked else 'missing_groups']+=1
    return result,audit


def reselect(packet,assets,context,tokenizer,base_limit=24576):
    result=copy.deepcopy(packet)
    audit={'policy':'new Scope behaviour/relevance/activity order, historical packet layout and base budget',
           'fallback_queries':[],'selected_groups':0,'selected_instances':0,'budget_omissions':0}
    if not (result or {}).get('base'):return result,audit
    old_profiles=profiles(packet);groups=[];observation={}
    for query in result['base']['queries']:
        a=assets.get(query);old=query['quantifiers'];by_key={}
        for g in old:by_key.setdefault(key(g['quantifier_smt']),[]).append(g)
        pool=[copy.deepcopy(g) for g in a['groups'] if g.get('_instances')]
        # A group is (query, exact formula), not an exporter row identifier.
        unique={}
        for g in pool:
            if g['quantifier_smt'] not in unique:unique[g['quantifier_smt']]=g
            else:
                row=unique[g['quantifier_smt']]
                row['_instances'] += [e for e in g['_instances'] if e not in row['_instances']]
        pool=list(unique.values())
        if not pool:
            audit['fallback_queries'].append(query['id'])
            for i,g in enumerate(old):
                score,category=rank(g['quantifier_smt'],context)
                pool.append({'id':query['id']+'/old-'+str(i),'query_id':query['id'],
                    'quantifier_smt':g['quantifier_smt'],'origin':category,'_rank':score,'_behaviours':[],
                    'metrics':{'observed_instantiation_events':None,'average_cost':None,'multiplicativity':None},
                    '_instances':copy.deepcopy(g['instances'])})
        for n,g in enumerate(pool):
            fingerprint=key(g['quantifier_smt']);matches=by_key.get(fingerprint,[])
            g['id']=query['id']+'/selected-'+str(n);g['query_id']=query['id']
            if fingerprint and len(matches)==1:
                g['quantifier_smt']=matches[0]['quantifier_smt']
                saved=copy.deepcopy(matches[0]['instances'])
                g['_instances']=saved+[e for e in g['_instances'] if e not in saved]
            groups.append(g)
            sha=digest(g['quantifier_smt'].encode())
            entries=old_profiles.get(query['id'],{}).get('observed_profile_for_base_groups',[])
            original=next((e for e in entries if e['formula_sha256']==sha),None)
            if original:observation[(query['id'],sha)]=(original['observed_exact_formula_events'],'historical_callback_replay')
            else:
                counts=(a['api_report'] or {}).get('instantiations_by_exact_formula',{})
                observation[(query['id'],sha)]=(counts.get(sha),'saved_reference_callback_replay')
        query['quantifiers']=[]
    selected={}
    ordered=order_groups(groups)
    def fits(base):
        text=json.dumps(base,ensure_ascii=False,indent=2)
        n=tokenizer.count_text(text) if hasattr(tokenizer,'count_text') else len(tokenizer.encode(text,add_special_tokens=False))
        return n<=base_limit
    for depth in range(3):
        for g in ordered:
            if len(g['_instances'])<=depth:continue
            fresh=g['id'] not in selected
            if fresh and len(selected)>=50:continue
            trial=copy.deepcopy(result['base']);q=next(q for q in trial['queries'] if q['id']==g['query_id'])
            row=next((r for r in q['quantifiers'] if r['quantifier_smt']==g['quantifier_smt']),None)
            if row is None:
                row={'selection_category':g['origin'],'quantifier_smt':g['quantifier_smt'],'instances':[]};q['quantifiers'].append(row)
            e={k:g['_instances'][depth][k] for k in ('binding_terms_callback_order','clause_literals_smt')}
            if e not in row['instances']:row['instances'].append(e)
            if fits(trial):result['base']=trial;selected[g['id']]=True
            else:audit['budget_omissions']+=1
    # Keep the old unobserved formulas intact; only reindex the profiles for the new groups.
    if result.get('complement'):
        for q in result['complement'].get('queries',[]):
            base=next((b for b in result['base']['queries'] if b['id']==q['id']),None)
            rows=[]
            for i,g in enumerate(base['quantifiers'] if base else []):
                sha=digest(g['quantifier_smt'].encode());count,source=observation.get((q['id'],sha),(None,'unavailable'))
                rows.append({'base_group_index':i,'formula_sha256':sha,'observed_exact_formula_events':count,
                             'saved_instances_exposed_in_base':len(g['instances']),'observation_scope':source})
            q['observed_profile_for_base_groups']=rows
    audit['selected_groups']=sum(len(q['quantifiers']) for q in result['base']['queries'])
    audit['selected_instances']=sum(len(g['instances']) for q in result['base']['queries'] for g in q['quantifiers'])
    old_keys={(q['id'],g['quantifier_smt']) for q in packet['base']['queries'] for g in q['quantifiers']}
    new_keys={(q['id'],g['quantifier_smt']) for q in result['base']['queries'] for g in q['quantifiers']}
    audit.update(old_groups=len(old_keys),old_groups_retained=len(old_keys & new_keys),new_groups=len(new_keys-old_keys))
    if len(tokenizer.encode(json.dumps(result['base'],ensure_ascii=False,indent=2),add_special_tokens=False))>base_limit:
        raise ValueError('Selected base exceeds its exact token budget')
    return result,audit


def variants(packet,assets,context,tokenizer):
    results={};audits={}
    results[ARMS[0]],audits[ARMS[0]]=reselect(packet,assets,context,tokenizer)
    results[ARMS[1]],audits[ARMS[1]]=add_fragments(packet,assets)
    results[ARMS[2]],audits[ARMS[2]]=inline(packet)
    results[ARMS[3]],audits[ARMS[3]]=add_scope(packet,assets)
    return results,audits
