"""Fit structured internals to context without changing conventional inputs."""
import copy

from feedback_diagnostics.study import count
from scope_ablation.study import count as exact_count


def inventory(packet):
    queries=((packet or {}).get('base') or {}).get('queries',[])
    return {'groups':sum(len(q.get('quantifiers',[])) for q in queries),
        'behaviour_groups':sum(bool(g.get('detected_behaviours')) for q in queries for g in q.get('quantifiers',[])),
        'instances':sum(len(g.get('instances',[])) for q in queries for g in q.get('quantifiers',[])),
        'unobserved_formulas':len(((packet or {}).get('complement') or {}).get('quantifiers_without_observed_events',[])),
        'query_fragments':len(((packet or {}).get('base') or {}).get('query_fragments',[]))}


def reductions(packet):
    queries=(packet.get('base') or {}).get('queries',[])
    complement=packet.get('complement') or {}
    profiles={q['id']:q for q in complement.get('queries',[])}
    # Keep the first instance of every group as long as possible. Remove later
    # samples from the end of the already selected order, across all queries.
    for keep in (2,1):
        for q in reversed(queries):
            for i in range(len(q.get('quantifiers',[]))-1,-1,-1):
                g=q['quantifiers'][i]
                while len(g.get('instances',[]))>keep:
                    g['instances'].pop()
                    for row in profiles.get(q['id'],{}).get('observed_profile_for_base_groups',[]):
                        if row['base_group_index']==i:row['saved_instances_exposed_in_base']=len(g['instances'])
                    yield {'kind':'instance','query':q['id'],'group_index':i}
    unobserved=complement.get('quantifiers_without_observed_events',[])
    for i,g in reversed(list(enumerate(unobserved))):
        for terms in g.get('input_term_examples',[]):
            while terms.get('examples_smt'):
                terms['examples_smt'].pop()
                yield {'kind':'input_term_example','unobserved_index':i}
    while unobserved:
        unobserved.pop();yield {'kind':'unobserved_formula'}
    for q in reversed(queries):
        while q.get('quantifiers'):
            q['quantifiers'].pop();n=len(q['quantifiers'])
            if q['id'] in profiles:
                table=profiles[q['id']].get('observed_profile_for_base_groups')
                if table is not None:table[:]=[r for r in table if r['base_group_index']<n]
            yield {'kind':'quantifier_group','query':q['id']}
    fragments=(packet.get('base') or {}).get('query_fragments',[])
    while fragments:
        fragments.pop();yield {'kind':'query_fragment'}
    for q in reversed(queries):
        for field in ('query_fragment','scope_statistics'):
            if q.get(field) is not None:
                q.pop(field);yield {'kind':field,'query':q['id']}
    if packet.get('complement'):
        packet['complement']=None;yield {'kind':'complement_metadata'}
    if packet.get('base'):
        packet['base']=None;yield {'kind':'base_metadata'}


def fit_packet(packet,build_prompt,tokenizer,config):
    """Return packet, exact prompt and audit. Never truncate code/diagnostics.

    If even the conventional prompt cannot fit, mark this task unserviceable;
    callers record it and continue the other tasks instead of stopping the job.
    """
    result=copy.deepcopy(packet);prompt=build_prompt(result)
    n=count(tokenizer,prompt);limit=config['max_model_len']-config['max_tokens']
    audit={'input_tokens_before':n,'input_token_limit':limit,'output_reserved':config['max_tokens'],
        'before':inventory(result),'cuts':[],'serviceable':True}
    if n>limit:
        for cut in reductions(result or {}):
            audit['cuts'].append(cut);prompt=build_prompt(result);n=count(tokenizer,prompt)
            if n<=limit:break
    if n>limit:
        result=None;prompt=build_prompt(None);n=count(tokenizer,prompt)
        audit['cuts'].append({'kind':'all_internals'})
    n=exact_count(tokenizer,prompt)
    # A cached count may only guide selection. The final serialized prompt is
    # checked with the native tokenizer before it can be sent to the model.
    while n>limit and result:
        result=None;prompt=build_prompt(None);n=exact_count(tokenizer,prompt)
        audit['cuts'].append({'kind':'all_internals_exact_count'})
    audit.update(input_tokens_after=n,after=inventory(result),trimmed=bool(audit['cuts']),serviceable=n<=limit)
    return result,prompt,audit
