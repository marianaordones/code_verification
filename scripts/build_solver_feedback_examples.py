"""Write illustrative packets for a proposed five-arm study; never run a solver or LLM."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from feedback_controls.study import packet_block
from feedback_diagnostics.source import Source

ARMS=('no_internals','base_inline','enhanced','enhanced_without_unobserved','enhanced_with_query_fragment')


def sha(text):return hashlib.sha256(text.encode('utf-8')).hexdigest()


def packets():
    step='(forall ((x Int)) (! (=> (P x) (Q (f x))) :pattern ((P x)) :qid user_candidate_step))'
    representation='(forall ((x Int)) (! (= (unbox (box x)) x) :pattern ((box x)) :qid prelude_unbox_box_int))'
    definition='(forall ((x Int)) (! (= (f x) (+ x 1)) :pattern ((f x)) :qid internal_candidate_f_definition))'
    unobserved='(forall ((x Int)) (! (=> (R x) (P x)) :pattern ((R x)) :qid user_candidate_backlink))'
    fragment='(assert (not (Q (f 3))))'
    query='\n'.join(['(set-logic ALL)','(declare-sort Poly 0)',
        '(declare-fun P (Int) Bool)','(declare-fun Q (Int) Bool)','(declare-fun R (Int) Bool)',
        '(declare-fun f (Int) Int)','(declare-fun box (Int) Poly)','(declare-fun unbox (Poly) Int)',
        *['(assert '+f+')' for f in (step,representation,definition,unobserved)],
        '(assert (P 0))','(assert (or (R 0) (P 0)))',fragment,'(check-sat)',''])
    def group(formula,category,count,kind):
        instances=[]
        for x in range(3):
            literals={'step':[f'(not (P {x}))',f'(Q (f {x}))'],
                'representation':[f'(= (unbox (box {x})) {x})'],
                'definition':[f'(= (f {x}) (+ {x} 1))']}[kind]
            instances.append({'binding_terms_callback_order':[str(x)],'clause_literals_smt':['(not '+formula+')',*literals]})
        return {'selection_category':category,'quantifier_smt':formula,'instances':instances,
                'formula_sha256':sha(formula),'observed_exact_formula_events':count}
    base={'scope':'diagnostic_replays_not_original_search','query_to_source_alignment':'not established',
        'captured_failing_queries':1,'query_limit':3,'queries':[{'id':'query-0003','query_sha256':sha(query),
            'original_result':'sat','replay_result':'sat','reason_unknown':None,'diagnostic_timeout_ms':5000,
            'statistics':{'quant instantiations':116,'conflicts':12,'decisions':18,'propagations':210,
                'arith conflicts':3,'rlimit count':90000,'time':0.12},
            'observed_instances':116,'saved_instances':9,'callback_errors':0,
            'quantifiers':[group(step,'candidate_annotation',6,'step'),group(representation,'representation',40,'representation')]}]}
    missing={'formula_sha256':sha(unobserved),'qid':'user_candidate_backlink','quantifier_smt':unobserved,
        'formula_omitted':False,'kind':'forall','bound_variables':[{'name':'x','sort':'Int'}],
        'pattern_root_symbols':['R'],'weight':1,'query_id':'query-0003','selection_category':'candidate_annotation',
        'observed_exact_formula_events':0,'observed_unique_qid_events':0,'observation_status':'no_event_observed',
        'input_term_examples':[{'symbol':'R','ground_terms_in_input_count':1,'examples_smt':['(R 0)']}]}
    complement={'scope':'diagnostic replay; loaded input AST, not original Verus search',
        'absence_meaning':'no callback instantiation observed; elimination/activation unknown',
        'queries':[{'id':'query-0003','input_quantifiers_found':4,'inventory_incomplete':False,
            'no_events_observed_with_unique_qid':1,'callback_errors':0}],
        'quantifiers_without_observed_events':[missing]}
    inline={'base':base,'complement':complement}
    enhanced=copy.deepcopy(inline)
    row=enhanced['base']['queries'][0]
    row['quantifiers']=[group(step,'candidate_annotation',6,'step'),group(definition,'candidate_definition',70,'definition')]
    row['quantifiers'][0]['scope_metrics']={'observed_instantiation_events':9,'average_cost':2.1,'multiplicativity':1.0}
    row['quantifiers'][1]['scope_metrics']={'observed_instantiation_events':75,'average_cost':8.4,'multiplicativity':6.0}
    row['scope_statistics']={'axiom_events':0,'cdcl_tree_nodes':12,'ematching_quantifier_events':122,
        'given_equalities':20,'given_equalities_nontrivial':5,'ground_terms_enodes':180,'instantiations':132,
        'mbqi_events':0,'nontrivial_non_quantifier_proof_steps':50,'proof_steps':240,'quantifiers':4,
        'theory_solving_events':10,'transitive_equalities':4,'transitive_equalities_with_errors':0}
    no_unobserved=copy.deepcopy(enhanced)
    no_unobserved['complement']['quantifiers_without_observed_events']=[]
    with_fragment=copy.deepcopy(enhanced)
    with_fragment['base']['queries'][0]['query_fragment']={
        'selection':'last_active_assertion_before_check_sat','complete':True,'smt':fragment}
    return dict(zip(ARMS,(None,inline,enhanced,no_unobserved,with_fragment))),query


def validate(examples,query):
    from scope_ablation.formulas import parse
    assert examples['no_internals'] is None
    core=copy.deepcopy(examples['enhanced'])
    no_unobserved=copy.deepcopy(examples['enhanced_without_unobserved'])
    no_unobserved['complement']['quantifiers_without_observed_events']=core['complement']['quantifiers_without_observed_events']
    assert no_unobserved==core
    with_fragment=copy.deepcopy(examples['enhanced_with_query_fragment'])
    with_fragment['base']['queries'][0].pop('query_fragment')
    assert with_fragment==core
    for packet in examples.values():
        if packet is None:continue
        for row in packet['base']['queries']:
            assert row['query_sha256']==sha(query)
            for group in row['quantifiers']:
                assert group['formula_sha256']==sha(group['quantifier_smt'])
                parse(group['quantifier_smt'])
                assert len(group['instances'])==3
                assert 'patterns_smt' not in group and 'exposed_instances' not in group
                for inst in group['instances']:
                    for literal in inst['clause_literals_smt']:parse(literal)
        assert 'observed_profile_for_base_groups' not in packet['complement']['queries'][0]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference',type=Path,required=True,help='Previous Scope input directory or ZIP, for the exact shared prompt')
    parser.add_argument('--output',type=Path,default=ROOT/'examples/solver-needs-feedback-v1')
    args=parser.parse_args();examples,query=packets();validate(examples,query)
    args.output.mkdir(parents=True,exist_ok=True)
    for index,arm in enumerate(ARMS):
        stem=f'{index:02d}_{arm}'
        (args.output/(stem+'.json')).write_text(json.dumps(examples[arm],ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        (args.output/(stem+'.llm.txt')).write_text(packet_block(examples[arm]),encoding='utf-8')
    with Source(args.reference) as source:
        case=source.read('cases/V-135.json')
        system=case['system'].replace('FOUR total proposals','THREE total proposals')+'\n\n'+(ROOT/'packet_components/prompt.txt').read_text(encoding='utf-8')
        prompt_source_sha=sha(source.raw('cases/V-135.json').decode('utf-8'))
    (args.output/'shared-system.txt').write_text(system,encoding='utf-8')
    (args.output/'illustrative-query.smt2').write_text(query,encoding='utf-8')
    manifest={'status':'illustrative schema examples only; not an implemented or executed five-arm study',
        'synthetic_values':True,'illustrative_groups_per_query':2,'illustrative_instances_per_group':3,
        'no_llm_arm_labels_or_paper_labels':True,'arms':list(ARMS),'shared_system_sha256':sha(system),
        'shared_system_source_case_sha256':prompt_source_sha,'illustrative_query_sha256':sha(query),
        'proposed_evaluation':{'tasks':462,'seeds':[20261018,20261019],'proposals_per_task_per_arm':3,
            'model':'Qwen/Qwen2.5-Coder-14B-Instruct','context':65536,'output_reservation':4096,
            'response_fields':['mechanism','statements','law','nla'],'max_queries':3,'max_quantifier_groups_total':50,
            'max_instances_each':3,'max_unobserved_formulas':20,'base_content_tokens':24576,'complement_content_tokens':16384,
            'query_fragment_tokens_per_query':4096,'overflow':'structured internals trimming; never truncate conventional prompt'},
        'counterfactual_rules':{'enhanced_without_unobserved':'identical enhanced packet except the unobserved-formula list is empty; no token-space refilling',
            'enhanced_with_query_fragment':'identical enhanced packet plus query_fragment; no extra quantifier reselection',
            'no_internals':'no solver_internals or complementary_internals block; identical conventional prompt'},
        'files':{p.name:sha(p.read_text(encoding='utf-8')) for p in args.output.iterdir() if p.is_file() and p.suffix in ('.json','.txt','.smt2') and p.name!='protocol.json'}}
    (args.output/'protocol.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Wrote five illustrative packets, serialized LLM blocks, shared prompt and protocol. No solver or LLM calls.')


if __name__=='__main__':main()
