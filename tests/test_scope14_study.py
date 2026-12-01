import contextlib
import copy
import io
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from baseline.storage import digest,read_json,write_json,write_text
from baseline.prompts import ROOT
from scope_study.packets import structure,restore
from scope14_study.__main__ import fit,prepare,validate
from scope14_study.selection import blocks,bounded


class Tokenizer:
    def encode(self,text,**kwargs):
        result=list(text.encode())
        return result[:kwargs['max_length']] if kwargs.get('truncation') else result
    def apply_chat_template(self,msg,**kwargs):return list(str(msg).encode())


def evidence():
    return {'base':structure({'internals':None,'complement':None}), 'context':{},
        'extras':{'X':[{'text':'x'*300}], 'Y':[{'text':'y'*300}], 'availability':{}},
        'base_content_sha256':'same'}


class Scope14Tests(unittest.TestCase):
    def test_fit_preserves_base_and_records_drops(self):
        item=evidence();original=copy.deepcopy(item)
        config={'max_model_len':500,'max_tokens':50,'x_budget':100,'y_budget':100}
        with patch('scope14_study.__main__.prompt',side_effect=lambda *args:[str(args[4])]):
            result,audit=fit(item,'code',{}, {},[],Tokenizer(),config)
        self.assertEqual(item,original)
        self.assertEqual(restore(result['base']),restore(original['base']))
        self.assertEqual(result['extras']['X'],[])
        self.assertEqual(result['extras']['Y'],[])
        self.assertEqual(audit['X_removed'],1)
        self.assertGreaterEqual(audit['headroom_after_output_reserve'],0)

    def test_no_silent_base_truncation(self):
        config={'max_model_len':1,'max_tokens':1,'x_budget':100,'y_budget':100}
        with patch('scope14_study.__main__.prompt',return_value=['too long']):
            with self.assertRaisesRegex(ValueError,'C alone'):
                fit(evidence(),'code',{}, {},[],Tokenizer(),config)

    def test_large_candidate_skipped_without_tokenizing_it(self):
        class Guard(Tokenizer):
            def encode(self,text,**kwargs):
                self_test.assertLess(len(text),262144)
                return super().encode(text,**kwargs)
        self_test=self
        result,audit=bounded([{'x':'a'*300000},{'x':'ok'}],100,Guard())
        self.assertEqual(result,[{'x':'ok'}]);self.assertEqual(audit['oversized_records'],1)

    def test_indexed_graph_matches_small_historical_selection(self):
        from scope_study.packets import blocks as old
        data={'quantifiers':[{'id':'q','formula':'user_candidate'}],
            'profiles':[{'quantifier':'q','total_cost':2}], 'instances':[{'id':'i','quantifier':'q'}],
            'behaviours':[],'nodes':[{'id':'n0','reference':'i'},{'id':'n1','reference':'term'}],
            'edges':[{'from':'n1','to':'n0','kind':'term'}],
            'proofs':[{'id':'p','rule':'PR_ASSERTED','prerequisites':[],'result':'true'}]}
        exports=[{'query':'query1','data':data}];config={'x_budget':4000,'y_budget':4000}
        expected=old(exports,Tokenizer(),config);actual=blocks(exports,Tokenizer(),config)
        self.assertEqual(actual['X'],expected['X']);self.assertEqual(actual['Y'],expected['Y'])

    def test_migration_uses_saved_inputs_and_does_not_call_collector(self):
        ids=read_json(ROOT/'configs/solver-needs-tasks100.json')['ids']
        with tempfile.TemporaryDirectory() as work:
            parent=Path(work);source=parent/'source';out=parent/'new';files={}
            for task in ids:
                folder=source/'inputs'/task
                write_json(folder/'task.json',{'prefix':'','suffix':'','proof_context':True})
                write_text(folder/'candidate.rs','fn main() {}')
                write_json(folder/'verification.json',{'success':False,'stdout':'','stderr':''})
                write_json(folder/'scope-feedback.json',evidence())
                for name in ('task.json','candidate.rs','verification.json','scope-feedback.json'):
                    files[f'inputs/{task}/{name}']=digest((folder/name).read_bytes())
            write_json(source/'manifest.json',{'cases':[{'id':i,'paper_label':'Other'} for i in ids],
                'config':{'max_model_len':65536,'max_tokens':4096,'x_budget':8192,'y_budget':4096},
                'files':files,'tools':{},'scope_commit':'pinned','implementation':{'old':'different'}})
            with patch('scope14_study.__main__.prompt',return_value=['small prompt']), \
                 patch('scope14_study.collect.collect',side_effect=AssertionError('must not collect')), \
                 contextlib.redirect_stdout(io.StringIO()):
                prepare(source,out,Tokenizer())
            manifest=validate(out)
            self.assertEqual(len(manifest['cases']),100)
            self.assertEqual(manifest['arms'],['G'])
            self.assertEqual(manifest['config']['max_num_seqs'],1)
            self.assertEqual(manifest['config']['tensor_parallel_size'],1)
            self.assertFalse((out/'inputs'/ids[0]/'scope').exists())
            self.assertEqual(len(list(out.glob('inputs/*/scope-feedback.json'))),100)

    def test_run_writes_one_G_arm_and_resume_skips_generation(self):
        from scope14_study.__main__ import run
        generated=[]
        class Model:
            tokenizer=Tokenizer()
            def __init__(self,config):pass
            def generate(self,msg,config,seed):
                generated.append(seed)
                return {'text':'{}','input_tokens':1,'output_tokens':1,'inference_seconds':0,'truncated':False}
        class Verifier:
            def __init__(self,*args):pass
            def verify(self,*args,**kwargs):
                return {'success':True,'error_type':None,'seconds':0,'stdout':'','stderr':''}
        with tempfile.TemporaryDirectory() as work:
            root=Path(work);folder=root/'inputs/one'
            config={'seed':1,'max_model_len':10000,'max_tokens':100,'verification_timeout':1}
            manifest={'config':config,'cases':[{'id':'one'}],'scope':'test','coverage':{}}
            write_json(root/'manifest.json',manifest)
            write_json(folder/'task.json',{})
            write_text(folder/'candidate.rs','fn main() {}')
            write_json(folder/'verification.json',{'success':False})
            write_json(folder/'scope-feedback.json',evidence())
            with patch('scope14_study.__main__.validate',return_value=manifest), \
                 patch('baseline.inference.LocalVLLM',Model), \
                 patch('scope14_study.__main__.StudyVerifier',Verifier), \
                 patch('scope14_study.__main__.prompt',return_value=['prompt']), \
                 patch('solver_needs_study.download.source'), \
                 patch('scope14_study.__main__.parse_response',return_value={'nla':False}), \
                 patch('scope14_study.__main__.render',return_value='fn main() {proof{assert(true);}}'), \
                 patch.dict('os.environ',{'VERUS_BIN':'fake','Z3_BIN':'fake'}), \
                 contextlib.redirect_stdout(io.StringIO()):
                run(root);run(root)
            self.assertEqual(len(generated),1)
            self.assertTrue((root/'G/one/task.json').exists())
            self.assertFalse((root/'C').exists())
            self.assertEqual(read_json(root/'comparison.json')['completed'],1)

    def test_rejected_identical_edits_do_not_rerun_solver_or_collector(self):
        from scope14_study.__main__ import run
        class Model:
            tokenizer=Tokenizer()
            def __init__(self,config):pass
            def generate(self,*args):
                return {'text':'bad json','input_tokens':1,'output_tokens':1,'inference_seconds':0,'truncated':False}
        with tempfile.TemporaryDirectory() as work:
            root=Path(work);folder=root/'inputs/one'
            config={'seed':1,'max_model_len':10000,'max_tokens':100,'verification_timeout':1,'x_budget':8192,'y_budget':4096}
            manifest={'config':config,'cases':[{'id':'one'}],'scope':'test','coverage':{}}
            write_json(root/'manifest.json',manifest);write_json(folder/'task.json',{})
            write_text(folder/'candidate.rs','fn main() {}')
            write_json(folder/'verification.json',{'success':False,'error_type':'verification','seconds':1})
            write_json(folder/'scope-feedback.json',evidence())
            with patch('scope14_study.__main__.validate',return_value=manifest), \
                 patch('baseline.inference.LocalVLLM',Model), \
                 patch('scope14_study.__main__.StudyVerifier') as check, \
                 patch('scope14_study.__main__.next_feedback',side_effect=AssertionError('must reuse')), \
                 patch('scope14_study.__main__.prompt',return_value=['prompt']), \
                 patch('solver_needs_study.download.source'), \
                 patch('scope14_study.__main__.parse_response',side_effect=ValueError('bad JSON')), \
                 patch.dict('os.environ',{'VERUS_BIN':'fake','Z3_BIN':'fake'}), \
                 contextlib.redirect_stdout(io.StringIO()):
                run(root)
                check.return_value.verify.assert_not_called()
            self.assertEqual(read_json(root/'comparison.json')['attempts'],3)
            self.assertTrue(read_json(root/'G/one/attempt_01/scope-fit.json')['reused_same_candidate_events'])


if __name__=='__main__':unittest.main()
