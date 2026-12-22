import copy
import json
import unittest
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

from scope_ablation.formulas import canonical
from scope_ablation.selection import ARMS, fragment, build_packets, order_groups


class ByteTokenizer:
    def encode(self,text,**kwargs): return list(text.encode())
    def decode(self,ids): return bytes(ids).decode(errors='replace')


def group(i,origin='other_background',count=10,behaviours=None):
    return {'id':f'query-0000/Q{i}','query_id':'query-0000','qid':f'q{i}',
        'origin':origin,'selection_reasons':[], 'quantifier_smt':f'(forall ((x Int)) (> x {i}))',
        'metrics':{'observed_instantiation_events':count,'average_cost':float(i+1),'multiplicativity':None},
        '_rank':{'candidate_definition':1,'other_background':3,'representation':4}.get(origin,2),
        '_behaviours':behaviours or [], '_instances':[{'binding_terms_callback_order':[str(n)],
        'clause_literals_smt':[f'(P {n})']} for n in range(5)]}


def evidence(groups):
    return {'scope':'replay','queries':[{'id':'query-0000','query_fragment':None}],
        'problem_behaviours':[], 'groups':groups,'unobserved':[{'quantifier_smt':'(forall ((y Int)) (P y))'}]}


class ScopeAblationTests(unittest.TestCase):
    def test_full_462_selection_preserves_initial_subset(self):
        from scope_ablation import study
        from baseline.storage import read_json
        ids=study.selected_ids()
        self.assertEqual(len(ids),462)
        self.assertEqual(len(set(ids)),462)
        self.assertEqual(ids[:100],read_json(study.ROOT/'configs/solver-needs-tasks100.json')['ids'])
        self.assertEqual(ids[100:],read_json(study.ROOT/'configs/solver-needs-tasks-remaining362.json')['ids'])

    def test_partial_full_report_uses_462_denominator(self):
        from scope_ablation import study
        from baseline.storage import read_json,write_json
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory)
            plan={'ids':study.selected_ids(),'scope':'462 tasks',
                  'config':{'max_model_len':61440,'max_tokens':4096}}
            write_json(output/'inputs/manifest.json',plan)
            key=plan['ids'][0]
            write_json(output/'inputs/cases'/f'{key}.json',{'paper_label':'AX'})
            write_json(output/'no_internals'/key/'task.json',{'id':key,'success':True,
                'attempts':[{'attempt':1,'success':True,'error_type':None}]})
            study.report(SimpleNamespace(output=output,arm=None))
            result=read_json(output/'comparison.json')
            self.assertEqual(result['summaries']['no_internals']['expected'],462)
            self.assertEqual(result['summaries']['no_internals']['completed'],1)
            self.assertEqual(len(result['summaries']['no_internals']['missing']),461)
            self.assertFalse(result['complete'])
            self.assertIn('1/462',(output/'comparison.md').read_text())

    def test_runner_three_proposals_nla_success_and_resume(self):
        from baseline.storage import write_json, read_json
        from scope_ablation import study
        class Tokenizer(ByteTokenizer):
            def apply_chat_template(self,prompt,**kwargs): return list(range(len(json.dumps(prompt))))
        class Engine:
            tokenizer=Tokenizer()
            calls=0
            def __init__(self,*args): pass
            def generate(self,prompt,config,seed):
                Engine.calls+=1
                return {'text':json.dumps({'mechanism':'NLA','statements':'','law':None,'nla':Engine.calls==3}),
                    'input_tokens':len(json.dumps(prompt)), 'output_tokens':20,'inference_seconds':0.01,'truncated':False}
        class Verifier:
            def __init__(self,*args):pass
            def verify(self,*args,**kwargs):
                return {'success':kwargs.get('nla',False),'error_type':None if kwargs.get('nla') else 'verification',
                        'seconds':0.01,'stdout':'','stderr':''}
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory); inputs=output/'inputs'
            case={'system':'same system','code':'CODE','task':{},'paper_label':'NLA',
                'verification':{'stdout':'','stderr':''},'initial_context':{},
                'conventional_template': ''.join(f'<{t}>old</{t}>\n' for t in (
                    'current_program','current_action','verus_diagnostics','source_failure_context','attempt_history'))
                    +'Return only the four-field JSON action.'}
            config={'seed':10,'verification_timeout':120,'max_model_len':61440,'max_tokens':4096,
                    'max_quantifiers':50,'max_instances_each':3,'max_unobserved_quantifiers':20}
            plan={'ids':['T'],'config':config,'tools':{},'scope':'test'}
            write_json(inputs/'manifest.json',plan);write_json(inputs/'cases/T.json',case)
            write_json(inputs/'packets/T.json',dict.fromkeys(ARMS))
            write_json(inputs/'prepared/T.json',{'selection':{}})
            args=SimpleNamespace(output=output,arm='no_internals')
            with patch.object(study,'validate',return_value=plan),patch.object(study,'tools',return_value={}), \
                 patch('solver_needs_study.download.source'),patch('baseline.inference.LocalVLLM',Engine), \
                 patch.object(study,'StudyVerifier',Verifier),patch.object(study,'parse_response',side_effect=json.loads), \
                 patch.object(study,'render',return_value='CODE'),patch.dict('os.environ',{'VERUS_BIN':'v','Z3_BIN':'z'}):
                study.run(args)
                result=read_json(output/'no_internals/T/task.json')
                self.assertTrue(result['success']);self.assertEqual(len(result['attempts']),3)
                self.assertFalse(result['attempts'][2]['unchanged'])
                self.assertEqual(Engine.calls,3)
                study.run(args);self.assertEqual(Engine.calls,3)

    def test_structural_alignment_alpha_let_annotations(self):
        a='(forall ((x Int)) (! (P x) :pattern ((P x)) :qid a))'
        b='(forall ((v Int)) (! (let ((k v)) (P k)) :pattern ((P v)) :qid b))'
        self.assertEqual(canonical(a),canonical(b))
        self.assertNotEqual(canonical(a),canonical('(forall ((x Int)) (! (Q x) :pattern ((P x)) :qid a))'))
        self.assertNotEqual(canonical(a),canonical('(forall ((x Int)) (! (P x) :pattern ((Q x)) :qid a))'))

    def test_no_qid_only_crosswalk(self):
        self.assertNotEqual(canonical('(forall ((x Int)) (! (P x) :qid same))'),
                            canonical('(forall ((x Int)) (! (Q x) :qid same))'))
        self.assertEqual(canonical('(* -1 x)'),canonical('(* (- 1) x)'))
        self.assertNotEqual(canonical('(+ x y)'),canonical('(+ y x)'))

    def test_active_last_assertion_not_popped_goal(self):
        text='(assert (P 1))(push 1)(assert (P 2))(pop 1)(check-sat)'
        self.assertEqual(fragment(text,ByteTokenizer())['smt'],'(assert (P 1))')
        self.assertEqual(fragment('(assert (P 1))(push)(assert (P 2))(pop)(check-sat)',ByteTokenizer())['smt'],'(assert (P 1))')

    def test_fragment_cut_is_explicit_and_fits(self):
        text='(assert (and '+ ' '.join(f'(P {i})' for i in range(200))+'))(check-sat)'
        out=fragment(text,ByteTokenizer(),160)
        self.assertFalse(out['complete']); self.assertIn('omitted',out['smt'])
        self.assertLessEqual(len(ByteTokenizer().encode(out['smt'])),160)

    def test_confirmed_behaviours_before_suspected(self):
        a=group(0,behaviours=[{'key':'a','kind':'matching loop','suspicious':False}])
        b=group(1,behaviours=[{'key':'a','kind':'matching loop','suspicious':False}])
        c=group(2,behaviours=[{'key':'b','kind':'multiplicative','suspicious':True}])
        order=order_groups([c,b,a]); self.assertEqual({q['id'] for q in order[:2]},{a['id'],b['id']})

    def test_four_arms_have_identical_core(self):
        original=evidence([group(i) for i in range(55)])
        before=copy.deepcopy(original)
        packets,audit=build_packets(original,lambda x:True,{'max_quantifiers':50,'max_instances_each':3,'max_unobserved_quantifiers':20})
        self.assertEqual(original,before)
        self.assertEqual(set(packets),set(ARMS)); self.assertIsNone(packets['no_internals'])
        bare=copy.deepcopy(packets['instances'])
        for q in bare['quantifiers']: q.pop('instances')
        self.assertEqual(bare,packets['quantifiers'])
        extra=copy.deepcopy(packets['instances_unobserved']); extra.pop('quantifiers_without_observed_events')
        self.assertEqual(extra,packets['instances'])
        self.assertEqual(len(bare['quantifiers']),50)
        self.assertTrue(all(len(q['instances'])==3 for q in packets['instances']['quantifiers']))
        self.assertFalse(any('patterns_smt' in q or 'exposed_instances' in q for q in bare['quantifiers']))

    def test_budget_cannot_displace_common_core_for_complement(self):
        data=evidence([group(i) for i in range(6)])
        fits=lambda x:len(json.dumps(x))<1800
        packets,audit=build_packets(data,fits,{'max_quantifiers':50,'max_instances_each':3,'max_unobserved_quantifiers':20})
        self.assertTrue(all(fits(p) for p in packets.values() if p is not None))
        a=copy.deepcopy(packets['instances_unobserved']);a.pop('quantifiers_without_observed_events',None)
        self.assertEqual(a,packets['instances'])

    def test_origin_and_search_are_interleaved(self):
        rows=[group(1,'candidate_definition',1),group(2,'candidate_definition',1),
              group(3,'other_background',100),group(4,'other_background',90)]
        order=order_groups(rows)
        self.assertEqual(order[0]['origin'],'candidate_definition')
        self.assertEqual(order[1]['id'],'query-0000/Q3')


if __name__=='__main__': unittest.main()
