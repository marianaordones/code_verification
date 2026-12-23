import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

from baseline.storage import digest,write_json,read_json
from feedback_diagnostics.source import Source
from feedback_diagnostics import study
from feedback_diagnostics.selection import build
from scope_ablation.formulas import canonical


class Reader:
    def __init__(self,events):self.events=events
    def exists(self,name):return name=='scope-collection/query-0000/api/instantiations.jsonl'
    def raw(self,name):return ''.join(json.dumps(e)+'\n' for e in self.events).encode()


def sample(i,category='other_background'):
    qid={'candidate_annotation':'user_candidate_','candidate_definition':'internal_candidate_',
         'representation':'box_axiom_','operation_related_library':'seq_index_'}.get(category,'background_')+str(i)
    formula=f'(forall ((x Int)) (! (P{i} x) :pattern ((P{i} x)) :qid {qid}))'
    return {'quantifier_smt':formula,'binding_terms_callback_order':[str(i)],'clause_literals_smt':[f'(P{i} {i})']}


def case():
    return {'system':'EXACT NEW SYSTEM','old_system':'EXACT OLD SYSTEM FOUR total proposals',
        'conventional_template':''.join(f'<{t}>old</{t}>\n' for t in (
            'current_program','current_action','verus_diagnostics','source_failure_context','attempt_history'))
            +'Return only the four-field JSON action. Supply a complete replacement for the current slot/settings.'}


class DiagnosticsTests(unittest.TestCase):
    def test_shared_let_fingerprint_does_not_expand_exponentially(self):
        from feedback_diagnostics.formulas import canonical as compact
        text='a'
        for i in range(50):text=f'(let ((v{i} {text})) (f v{i} v{i}))'
        result=compact(text)
        self.assertEqual(len(result),64)
        self.assertEqual(compact('(let ((x a)) (f x x))'),compact('(f a a)'))
        self.assertEqual(compact('(forall ((x Int)) (! (P x) :pattern ((P x)) :qid a))'),
                         compact('(forall ((y Int)) (! (P y) :pattern ((P y)) :qid b))'))

    def test_runner_nla_success_resume_and_exact_old_system(self):
        from feedback_diagnostics import runner
        class T:
            def apply_chat_template(self,prompt,**kwargs):return list(range(len(json.dumps(prompt))))
        class Engine:
            tokenizer=T();calls=0
            def __init__(self,*args):pass
            def generate(self,prompt,config,seed):
                Engine.calls+=1
                return {'text':json.dumps({'mechanism':'NLA','statements':'','law':None,'nla':True}),
                    'input_tokens':len(json.dumps(prompt)),'output_tokens':20,'inference_seconds':0.01,'truncated':False}
        class Verifier:
            def __init__(self,*args):pass
            def verify(self,*args,**kwargs):return {'success':kwargs['nla'],'error_type':None,'seconds':0.01,'stdout':'','stderr':''}
        with tempfile.TemporaryDirectory() as d:
            output=Path(d);c={**case(),'code':'CODE','task':{},'paper_label':'NLA',
                             'verification':{'stdout':'','stderr':''},'initial_context':{}}
            plan={'ids':['T'],'scope':'test','tools':{},'config':{'seed':10,'verification_timeout':120,'max_model_len':61440,'max_tokens':4096}}
            write_json(output/'inputs/manifest.json',plan);write_json(output/'inputs/cases/T.json',c)
            args=SimpleNamespace(output=output,arm=study.ARMS[0])
            with patch.object(study,'validate',return_value=plan),patch.object(runner.scope,'tools',return_value={}), \
                 patch('solver_needs_study.download.source'),patch('baseline.inference.LocalVLLM',Engine), \
                 patch.object(runner,'StudyVerifier',Verifier),patch.object(runner,'parse_response',side_effect=json.loads), \
                 patch.object(runner,'render',return_value='CODE'),patch.dict('os.environ',{'VERUS_BIN':'v','Z3_BIN':'z'}):
                runner.run(args);runner.run(args)
            self.assertEqual(Engine.calls,1)
            folder=output/study.ARMS[0]/'T/attempt_01'
            self.assertTrue(read_json(folder/'result.json')['success'])
            self.assertFalse(read_json(folder/'result.json')['unchanged'])
            self.assertEqual(read_json(folder/'request.json')['messages'][0]['content'],c['old_system'])

    def test_cached_count_matches_native_qwen_when_available(self):
        try:import tokenizers
        except ImportError:self.skipTest('tokenizers unavailable in this Python; checked in WSL')
        path=study.ROOT/'.cluster/aux-tokenizer/tokenizer.json'
        if not path.exists():self.skipTest('local pinned tokenizer unavailable')
        from feedback_diagnostics.tokenizer import Tokenizer
        import random
        t=Tokenizer(path);rng=random.Random(20261223)
        alphabet='abc xyz0123456789(){}[]:;\\"\n\t e\u0301\u00e9\u2500'
        texts=['a\n\n  b','x \n \n  y','a\r\nb','x\u2028y',
               '<|im_start|>system\nhello<|im_end|>\n<|im_start|>assistant\n']
        texts+=[''.join(rng.choice(alphabet) for _ in range(rng.randrange(1,300))) for _ in range(300)]
        for text in texts:self.assertEqual(t.count_text(text),len(t.encode(text)))

    def test_directory_and_zip_read_same_frozen_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);write_json(root/'cases/a.json',{'code':'hello'})
            raw=(root/'cases/a.json').read_bytes()
            write_json(root/'manifest.json',{'files':{'cases/a.json':digest(raw)}})
            path=root/'source.zip'
            with zipfile.ZipFile(path,'w') as z:
                z.writestr('inputs/manifest.json',(root/'manifest.json').read_bytes());z.writestr('inputs/cases/a.json',raw)
            with Source(root) as a,Source(path) as b:self.assertEqual(a.read('cases/a.json'),b.read('cases/a.json'))

    def test_raw_event_tampering_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'events.jsonl').write_text('changed')
            write_json(root/'manifest.json',{'files':{'events.jsonl':digest(b'original')}})
            with Source(root) as source:
                with self.assertRaises(ValueError):source.raw('events.jsonl')

    def test_B_C_only_change_system(self):
        c=case();packet={'base':{'queries':[{'id':'q'}]},'complement':{'test':True}}
        args=(c,'CODE',{'stdout':'ERROR','stderr':''},{},[],{},packet)
        b=study.messages(*args,study.ARMS[1]);n=study.messages(*args,study.ARMS[2])
        self.assertEqual(b[1],n[1]);self.assertEqual(b[0]['content'],c['old_system'])
        self.assertEqual(n[0]['content'],c['system'])
        self.assertIn('<complementary_internals>',b[1]['content'])
        self.assertEqual(packet,{'base':{'queries':[{'id':'q'}]},'complement':{'test':True}})

    def test_control_uses_old_system_without_internal_blocks(self):
        p=study.messages(case(),'CODE',{'stdout':'','stderr':''},{},[],{},None,study.ARMS[0])
        self.assertIn('FOUR total',p[0]['content']);self.assertNotIn('<solver_internals>',p[1]['content'])

    def test_D_reads_api_pool_keeps_two_generic_per_category(self):
        events=[sample(i) for i in range(8)]+[sample(20+i,'representation') for i in range(8)]
        events+=[sample(50,'candidate_definition'),sample(51,'candidate_annotation')]
        evidence={'scope':'trace','queries':[{'id':'query-0000','query_fragment':None}],
            'problem_behaviours':[],'groups':[]}
        packet,audit=build(Reader(events),'',{'operation_families':[]},evidence,lambda p:True,{})
        counts=audit['origins'];self.assertEqual(counts['representation'],2);self.assertEqual(counts['other_background'],2)
        self.assertEqual(counts['candidate_annotation'],1);self.assertEqual(counts['candidate_definition'],1)
        self.assertEqual(packet['quantifiers'][0]['origin'],'candidate_annotation')
        self.assertNotIn('quantifiers_without_observed_events',packet)
        self.assertTrue(all(q['metrics']['average_cost'] is None for q in packet['quantifiers']))

    def test_D_structural_metric_link_and_max_three_events(self):
        e=sample(0,'candidate_annotation')
        events=[{**e,'binding_terms_callback_order':[str(i)]} for i in range(5)]
        evidence={'scope':'trace','queries':[{'id':'query-0000','query_fragment':None}],
            'problem_behaviours':[],'groups':[{'id':'query-0000/Q','query_id':'query-0000','qid':'user_candidate_0',
                'quantifier_smt':e['quantifier_smt'],'metrics':{'observed_instantiation_events':12,'average_cost':4.0,'multiplicativity':None}}]}
        p,a=build(Reader(events),'',{},evidence,lambda p:True,{})
        self.assertEqual(p['quantifiers'][0]['metrics']['average_cost'],4)
        self.assertEqual(len(p['quantifiers'][0]['instances']),3)

    def test_B_C_refresh_uses_same_restrictive_prompt_and_historical_limits(self):
        c=case();config={'internals_token_budget':24576,'complement_token_budget':16384,'max_model_len':61440,'max_tokens':4096}
        class T:
            def apply_chat_template(self,messages,**kwargs):return list(range(len(json.dumps(messages))))
        def fake(folder,code,v,action,history,tokenizer,cfg,**kw):
            self.assertEqual(cfg['internals_token_budget'],24576)
            self.assertEqual(cfg['complement_token_budget'],16384)
            prompt=kw['message_builder'](code,v,action,{}, {'queries':[]},history,complement={'test':True})
            self.assertEqual(prompt[0]['content'],c['old_system'])
            return {'internals':{'queries':[]},'complement':{'test':True},'availability':'available'}
        with patch('solver_needs_study.feedback.internals',side_effect=fake):
            a=study.refreshed(Path('.'),c,'CODE',{'stdout':'','stderr':''},{},[],{},T(),{'old_config':config},study.ARMS[1])
            b=study.refreshed(Path('.'),c,'CODE',{'stdout':'','stderr':''},{},[],{},T(),{'old_config':config},study.ARMS[2])
        self.assertEqual(a,b)


if __name__=='__main__':unittest.main()
