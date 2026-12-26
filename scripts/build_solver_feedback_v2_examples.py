"""Generate review examples for the compact three-arm feedback format, no inference."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from feedback_controls.study import packet_block

SCOPE_STATISTICS=('axiom_events','cdcl_tree_nodes','ematching_quantifier_events','given_equalities',
    'given_equalities_nontrivial','ground_terms_enodes','instantiations','mbqi_events',
    'nontrivial_non_quantifier_proof_steps','proof_steps','quantifiers','theory_solving_events',
    'transitive_equalities','transitive_equalities_with_errors')
API_STATISTICS=('conflicts','decisions','propagations','arith conflicts','rlimit count','time')


def compact(packet):
    result=copy.deepcopy(packet)
    for field in ('scope','query_to_source_alignment'):result['base'].pop(field,None)
    for query in result['base']['queries']:
        trace=query.pop('scope_statistics',{})
        # The API quant-instantiation count and callback/storage totals are not
        # displayed alongside trace counts. They remain collection audit data.
        old=query.get('statistics',{})
        statistics={name:old.get(name) for name in API_STATISTICS}
        statistics.update({name:trace.get(name) for name in SCOPE_STATISTICS})
        query['statistics']=statistics
        for field in ('observed_instances','saved_instances'):query.pop(field,None)
        for group in query['quantifiers']:
            group.pop('observed_exact_formula_events',None)
            group['quantifier_metrics']=group.pop('scope_metrics')
            # These illustrative formulas have single-term patterns. Our
            # exporter does not obtain an informative input denominator there.
            group['quantifier_metrics']['multiplicativity']=None
    complement=result.get('complement')
    if complement:
        for field in ('scope','absence_meaning'):complement.pop(field,None)
        for row in complement.get('queries',[]):row.pop('observed_profile_for_base_groups',None)
        for group in complement.get('quantifiers_without_observed_events',[]):
            group.pop('observed_exact_formula_events',None)
            group.pop('observed_unique_qid_events',None)
    return result


def validate(packet):
    for query in packet['base']['queries']:
        assert set(query['statistics'])==set(API_STATISTICS+SCOPE_STATISTICS)
        assert 'scope_statistics' not in query and 'quant instantiations' not in query['statistics']
        assert 'observed_instances' not in query and 'saved_instances' not in query
        for group in query['quantifiers']:
            assert 'observed_exact_formula_events' not in group and 'scope_metrics' not in group
            assert set(group['quantifier_metrics'])=={'observed_instantiation_events','average_cost','multiplicativity'}
    text=json.dumps(packet)
    for field in ('scope','query_to_source_alignment','absence_meaning','observed_exact_formula_events','observed_unique_qid_events'):
        assert '"'+field+'"' not in text


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',type=Path,default=ROOT/'examples/solver-needs-feedback-v1')
    p.add_argument('--output',type=Path,default=ROOT/'examples/solver-needs-feedback-v2')
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    old=json.loads((args.source/'02_enhanced.json').read_text(encoding='utf-8'))
    enhanced=compact(old);validate(enhanced)
    without=copy.deepcopy(enhanced);without['complement']=None
    assert without['base']==enhanced['base']
    packets={'no_internals':None,'enhanced':enhanced,'enhanced_without_complement':without}
    for name,packet in packets.items():
        (args.output/(name+'.json')).write_text(json.dumps(packet,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        (args.output/(name+'.llm.txt')).write_text(packet_block(packet),encoding='utf-8')
    previous=(args.source/'shared-system.txt').read_text(encoding='utf-8')
    marker='All solver-feedback fields described below are OPTIONAL.'
    if previous.count(marker)!=1:raise ValueError('Unexpected original prompt boundary')
    prefix=previous.split(marker)[0]
    instructions=(args.output/'feedback-instructions.txt').read_text(encoding='utf-8')
    system=prefix+instructions
    (args.output/'shared-system.txt').write_text(system,encoding='utf-8')
    receipt={'status':'synthetic examples and proposed prompt; no solver/LLM execution or evaluation runner',
        'version':'solver-needs-feedback-v2','arms':list(packets),'context':65536,'output_reservation':4096,
        'proposals':3,'common_prompt_for_all_arms':True,'query_fragment':False,
        'response_policy_prefix_unchanged':system.startswith(prefix),
        'response_policy_prefix_sha256':hashlib.sha256(prefix.encode()).hexdigest(),
        'system_sha256':hashlib.sha256(system.encode()).hexdigest(),
        'statistics_sources':{**{name:'API callback replay' for name in API_STATISTICS},
                             **{name:'SMT Scope trace replay' for name in SCOPE_STATISTICS}},
        'removed_feedback_fields':['base.scope','base.query_to_source_alignment','complement.scope','complement.absence_meaning',
            'observed_exact_formula_events','observed_unique_qid_events','observed_instances','saved_instances','statistics.quant instantiations'],
        'important_distinction':'instantiations is a broad trace total, not an exact replacement for the API quant instantiations counter',
        'without_complement_policy':'base byte-equivalent as a JSON value; complement null; no replacement feedback or token-space refilling'}
    (args.output/'protocol.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Wrote compact enhanced examples and one common prompt. Acceptance/action prefix preserved; optional feedback instructions replaced.')


if __name__=='__main__':main()
