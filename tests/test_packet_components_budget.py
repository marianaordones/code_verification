import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from baseline.storage import read_json,write_json
from packet_components.budget import fit_packet
from tests.test_packet_components import Tokenizer,packet


class BudgetTests(unittest.TestCase):
    def test_no_overflow_keeps_exact_packet(self):
        p=packet();build=lambda x:[{'role':'user','content':'PROGRAM DIAGNOSTICS '+json.dumps(x)}]
        out,prompt,audit=fit_packet(p,build,Tokenizer(),{'max_model_len':20000,'max_tokens':4096})
        self.assertEqual(out,p);self.assertFalse(audit['trimmed']);self.assertTrue(audit['serviceable'])

    def test_structured_trim_preserves_code_and_profile_consistency(self):
        p=packet();q=p['base']['queries'][0]['quantifiers'][0]
        q['instances']*=3
        p['complement']['queries'][0]['observed_profile_for_base_groups'][0]['saved_instances_exposed_in_base']=3
        original=copy.deepcopy(p)
        build=lambda x:[{'role':'user','content':'IMMUTABLE PROGRAM AND VERUS DIAGNOSTICS\n'+json.dumps(x)}]
        raw=len(Tokenizer().apply_chat_template(build(p)))
        config={'max_model_len':raw+4096-20,'max_tokens':4096}
        out,prompt,audit=fit_packet(p,build,Tokenizer(),config)
        self.assertEqual(p,original);self.assertTrue(audit['trimmed']);self.assertTrue(audit['serviceable'])
        self.assertLessEqual(audit['input_tokens_after']+4096,config['max_model_len'])
        self.assertTrue(prompt[0]['content'].startswith('IMMUTABLE PROGRAM AND VERUS DIAGNOSTICS\n'))
        self.assertEqual(out['base']['queries'][0]['quantifiers'][0]['quantifier_smt'],q['quantifier_smt'])
        count=len(out['base']['queries'][0]['quantifiers'][0]['instances'])
        self.assertEqual(out['complement']['queries'][0]['observed_profile_for_base_groups'][0]['saved_instances_exposed_in_base'],count)

    def test_conventional_overflow_is_reported_without_truncating_program(self):
        build=lambda x:[{'role':'user','content':'PROGRAM'*1000+json.dumps(x)}]
        out,prompt,audit=fit_packet(packet(),build,Tokenizer(),{'max_model_len':5000,'max_tokens':4096})
        self.assertFalse(audit['serviceable']);self.assertIsNone(out)
        self.assertIn('PROGRAM'*1000,prompt[0]['content'])

    def test_unserviceable_task_does_not_stop_next_task(self):
        from packet_components import study,runner
        from tests.test_feedback_diagnostics import case
        class Engine:
            tokenizer=Tokenizer();calls=0
            def __init__(self,*args):pass
            def generate(self,prompt,config,seed):
                Engine.calls+=1
                return {'text':json.dumps({'mechanism':'NLA','statements':'','law':None,'nla':True}),
                    'input_tokens':len(json.dumps(prompt)),'output_tokens':20,'inference_seconds':.01,'truncated':False}
        class Verifier:
            def __init__(self,*args):pass
            def verify(self,*args,**kw):return {'success':kw['nla'],'error_type':None,'seconds':.01,'stdout':'','stderr':''}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);arm='inline_counts'
            plan={'ids':['BIG','SMALL'],'scope':'test','tools':{},'config':{'seed':10,'verification_timeout':120,'max_model_len':6000,'max_tokens':4096}}
            write_json(root/'inputs/manifest.json',plan)
            for key,code in [('BIG','CODE'*1000),('SMALL','CODE')]:
                c={**case(),'code':code,'task':{},'paper_label':'NLA','verification':{'stdout':'','stderr':''},'initial_context':{}}
                write_json(root/f'inputs/cases/{key}.json',c)
                write_json(root/f'inputs/packets/{key}.json',{arm:packet()})
                write_json(root/f'inputs/prepared/{key}.json',{'selection':{arm:{}}})
            args=SimpleNamespace(output=root,arm=arm)
            with patch.object(study,'validate',return_value=plan),patch.object(runner.scope,'tools',return_value={}), \
                patch('solver_needs_study.download.source'),patch('baseline.inference.LocalVLLM',Engine), \
                patch.object(runner,'StudyVerifier',Verifier),patch.object(runner,'parse_response',side_effect=json.loads), \
                patch.object(runner,'render',return_value='CODE'),patch.dict('os.environ',{'VERUS_BIN':'v','Z3_BIN':'z'}):
                runner.run(args)
            self.assertEqual(Engine.calls,1)
            self.assertFalse(read_json(root/arm/'BIG/task.json')['success'])
            self.assertTrue(read_json(root/arm/'SMALL/task.json')['success'])
            summary=read_json(root/arm/'comparison.json')['summaries'][arm]
            self.assertEqual(summary['context_unserviceable_tasks'],1)


if __name__=='__main__':unittest.main()
