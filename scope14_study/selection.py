"""Indexed graph traversal and streaming, bounded candidate tokenization."""
from collections import defaultdict
import json
from scope_study.packets import dump


def bounded(rows, budget, tokenizer):
    selected = []
    audit = {'seen':0,'oversized_records':0,'over_budget':0}
    for row in rows:
        audit['seen'] += 1
        text = dump(row)
        # This explicit serialization cap prevents million-token intermediate
        # proof bundles. Initial saved packets are NOT subject to this new cap.
        if len(text.encode('utf-8')) > 262144:
            audit['oversized_records'] += 1
            continue
        ids = tokenizer.encode(text,add_special_tokens=False,truncation=True,max_length=budget+1)
        if len(ids)>budget:
            audit['over_budget'] += 1
            continue
        # Avoid repeatedly tokenizing selected+an-obviously-oversized record.
        # Individual costs are a scheduling hint only; final counts are exact.
        trial = selected+[row]
        if len(tokenizer.encode(dump(trial),add_special_tokens=False))<=budget:
            selected=trial
        else:
            audit['over_budget'] += 1
    return selected,audit


def x_rows(exports):
    for evidence in exports:
        data=evidence['data']; query=evidence['query']
        quants={q['id']:q for q in data['quantifiers']}
        profiles=sorted(data['profiles'],key=lambda p:(
            'user_candidate' not in str(quants.get(p['quantifier'],{})),-p['total_cost'],p['quantifier']))
        nodes={n['id']:n for n in data['nodes']}
        references=defaultdict(list); adjacency=defaultdict(list); instances=defaultdict(list)
        for n in data['nodes']:references[n['reference']].append(n['id'])
        for i,e in enumerate(data['edges']):
            adjacency[e['from']].append(i); adjacency[e['to']].append(i)
        for inst in data['instances']:
            if len(instances[inst['quantifier']])<3:instances[inst['quantifier']].append(inst)
        for profile in profiles:
            qid=profile['quantifier']; inst=instances[qid]
            known={n for i in inst for n in references[i['id']]}
            chosen=[]; chosen_indices=set()
            for _ in range(2):
                indices=sorted({i for node in known for i in adjacency[node]})
                for index in indices:
                    if index not in chosen_indices and len(chosen)<24:
                        edge=data['edges'][index]
                        chosen.append(edge);chosen_indices.add(index)
                        known.update((edge['from'],edge['to']))
            yield {'query':query,'quantifier':quants.get(qid),'profile':profile,
                'behaviours':[b for b in data['behaviours'] if qid in b['quantifiers']],
                'instances':inst,'nodes':[nodes[n] for n in sorted(known)],'edges':chosen,
                'graph_scope':'two-hop bounded neighbourhood; other dependencies omitted',
                'native_reference_scope':'native match/instance IDs outside retained nodes may remain unresolved'}


def y_rows(exports):
    for evidence in exports:
        proofs={p['id']:p for p in evidence['data']['proofs']}
        roots=sorted(enumerate(evidence['data']['proofs']),key=lambda row:(
            row[1]['rule'] in ('PR_ASSERTED','PR_HYPOTHESIS','PR_REFL'),-row[0]))
        for _,step in roots:
            todo=[step['id']]; closure={}; incomplete=False
            while todo:
                key=todo.pop()
                if key in closure:continue
                if key not in proofs or len(closure)>=128:
                    incomplete=True;break
                closure[key]=proofs[key];todo.extend(proofs[key]['prerequisites'])
            if not incomplete:
                yield {'query':evidence['query'],'root':step['id'],'steps':list(closure.values()),
                    'scope':'partial replay derivation; keep hypotheses and frames; not an unconditional lemma'}


def blocks(exports,tokenizer,config):
    x,xa=bounded(x_rows(exports),config['x_budget'],tokenizer)
    y,ya=bounded(y_rows(exports),config['y_budget'],tokenizer)
    return {'X':x,'Y':y,'availability':{'X_available_bundles':xa['seen'],'Y_available_bundles':ya['seen'],
        'queries':[e['query'] for e in exports],
        'selection_audit':{'X':xa,'Y':ya,'max_serialized_candidate_bytes':262144}}}
