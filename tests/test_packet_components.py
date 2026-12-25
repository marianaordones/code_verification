import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from baseline.storage import digest, read_json, write_json
from packet_components import study, transforms as t
from packet_components.assets import Assets


class Tokenizer:
    def encode(self,text,**kwargs):return list(text)
    def decode(self,ids):return ''.join(ids)
    def apply_chat_template(self,prompt,**kwargs):return list(json.dumps(prompt))


def formula(i):return f'(forall ((x Int)) (! (P{i} x) :pattern ((P{i} x)) :qid user_candidate_{i}))'
def event(i):return {'binding_terms_callback_order':[str(i)],'clause_literals_smt':[f'(P{i} {i})']}
def packet():
    f=formula(0)
    return {'base':{'queries':[{'id':'query-0000','query_sha256':'hash','statistics':{'time':1},
        'quantifiers':[{'quantifier_smt':f,'selection_category':'candidate_annotation','instances':[event(0)]}]}]},
        'complement':{'queries':[{'id':'query-0000','observed_profile_for_base_groups':[
            {'base_group_index':0,'formula_sha256':digest(f.encode()),'observed_exact_formula_events':17,'saved_instances_exposed_in_base':1}]}],
            'quantifiers_without_observed_events':[{'quantifier_smt':formula(99)}]}}


class FakeAssets:
    def __init__(self,groups=None):self.groups=groups or []
    def get(self,q):return {'fragment':{'smt':'(assert (not p))','complete':True},
        'scope_statistics':{'proof_steps':42},'groups':self.groups,'api_report':{}}


def group(i,behaviour=False):
    return {'id':f'q/{i}','query_id':'q','origin':'candidate_annotation','_rank':0,
        'quantifier_smt':formula(i),'_instances':[event(i*10+n) for n in range(5)],
        'metrics':{'observed_instantiation_events':i+1,'average_cost':1,'multiplicativity':1},
        '_behaviours':[{'key':'loop','kind':'matching_loop','suspicious':False}] if behaviour else []}


class ComponentTests(unittest.TestCase):
    @unittest.skipUnless(os.name=='posix','Bash submission is tested in WSL')
    def test_submission_requests_four_selected_gpus_and_dependencies(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'scripts').mkdir();(root/'bin').mkdir()
            original=study.ROOT/'scripts/submit_packet_components.sh'
            shutil.copyfile(original,root/'scripts/submit_packet_components.sh')
            write_json(root/'reference/inputs/manifest.json',{})
            write_json(root/'data/solver-needs-feedback-controls462/manifest.json',{})
            fake=root/'bin/sbatch'
            fake.write_text('#!'+sys.executable+'\nimport os,sys,json\nwith open(os.environ["SUBMIT_CAPTURE"],"a") as f: f.write(json.dumps(sys.argv[1:])+"\\n")\nprint("12345")\n')
            fake.chmod(0o755);capture=root/'calls.jsonl'
            env={**os.environ,'PATH':str(fake.parent)+os.pathsep+os.environ['PATH'],'SUBMIT_CAPTURE':str(capture)}
            subprocess.run(['bash',str(root/'scripts/submit_packet_components.sh'),'--gpu','L40S','--qos','high','--reference','reference'],
                env=env,check=True,capture_output=True,text=True)
            calls=[json.loads(line) for line in capture.read_text().splitlines()]
            self.assertEqual(len(calls),6)
            self.assertNotIn('--gres=gpu:L40S:1',calls[0])
            for call in calls[1:5]:
                self.assertIn('--gres=gpu:L40S:1',call)
                self.assertIn('--qos=high',call)
                self.assertIn('--dependency=afterok:12345',call)
            self.assertIn('--dependency=afterany:12345:12345:12345:12345',calls[5])
            capture.unlink();write_json(root/'previous/inputs/manifest.json',{})
            subprocess.run(['bash',str(root/'scripts/submit_packet_components.sh'),'--gpu','L40S','--qos','high',
                '--reuse-inputs','previous','--output','adapted','--context','65536','--gpu-memory-utilization','0.95'],
                env=env,check=True,capture_output=True,text=True)
            calls=[json.loads(line) for line in capture.read_text().splitlines()]
            self.assertEqual(len(calls),6)
            self.assertIn('scripts/slurm/packet_components_adapt.slurm',calls[0])
            self.assertIn('--reuse-inputs',calls[0]);self.assertIn('65536',calls[0])
            for call in calls[1:5]:self.assertIn('--gres=gpu:L40S:1',call)

    def test_inline_preserves_samples_and_unobserved(self):
        old=packet();out,audit=t.inline(old)
        q=out['base']['queries'][0]['quantifiers'][0]
        self.assertEqual(q['instances'],old['base']['queries'][0]['quantifiers'][0]['instances'])
        self.assertEqual(q['observed_exact_formula_events'],17)
        self.assertNotIn('observed_profile_for_base_groups',out['complement']['queries'][0])
        self.assertEqual(out['complement']['quantifiers_without_observed_events'],old['complement']['quantifiers_without_observed_events'])
        self.assertIn('observed_profile_for_base_groups',old['complement']['queries'][0])
        self.assertEqual(audit['moved'],1)

    def test_profile_mismatch_is_rejected(self):
        p=packet();p['complement']['queries'][0]['observed_profile_for_base_groups'][0]['formula_sha256']='wrong'
        with self.assertRaises(ValueError):t.inline(p)

    def test_scope_and_fragment_are_additive(self):
        old=packet()
        for function in (t.add_scope,t.add_fragments):
            out,_=function(old,FakeAssets([group(0)]))
            self.assertEqual(out['complement'],old['complement'])
            self.assertEqual(out['base']['queries'][0]['quantifiers'][0]['instances'],old['base']['queries'][0]['quantifiers'][0]['instances'])
        out,a=t.add_scope(old,FakeAssets([group(0),group(0)]))
        self.assertIsNone(out['base']['queries'][0]['quantifiers'][0]['scope_metrics']['average_cost'])
        self.assertEqual(a['missing_groups'],1)

    def test_query_hash_not_identifier_controls_alignment(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'solver').mkdir()
            raw=b'(assert (not p))\n(check-sat)'
            (root/'solver/query-0042.smt2').write_bytes(raw)
            write_json(root/'solver/report.json',{'queries':[{'file':'query-0042.smt2'}]})
            assets=Assets(study.Folder(root),'T','',Tokenizer())
            found=assets.get({'id':'query-0000','query_sha256':digest(raw)})
            self.assertEqual(found['reference_query_id'],'query-0042')
            self.assertEqual(found['fragment']['smt'],'(assert (not p))')
            self.assertIsNone(assets.get({'id':'query-0042','query_sha256':'bad'})['fragment'])

    def test_runtime_evidence_cache_is_used(self):
        with tempfile.TemporaryDirectory() as d:
            write_json(Path(d)/'diagnostic-scope-evidence.json',{'queries':[],'groups':[{'id':'g'}]})
            self.assertEqual(Assets(study.Folder(Path(d)),'T','',Tokenizer()).evidence['groups'][0]['id'],'g')

    def test_selector_caps_and_preserves_unobserved(self):
        old=packet();out,a=t.reselect(old,FakeAssets([group(i,i==59) for i in range(60)]),{},Tokenizer(),1000000)
        selected=out['base']['queries'][0]['quantifiers']
        self.assertEqual(len(selected),50)
        self.assertEqual(selected[0]['quantifier_smt'],formula(59))
        self.assertTrue(all(len(q['instances'])==3 for q in selected))
        self.assertEqual(out['complement']['quantifiers_without_observed_events'],old['complement']['quantifiers_without_observed_events'])
        self.assertEqual(len(out['complement']['queries'][0]['observed_profile_for_base_groups']),50)

    def test_selector_reuses_old_samples_first(self):
        out,_=t.reselect(packet(),FakeAssets([group(0)]),{},Tokenizer(),100000)
        self.assertEqual(out['base']['queries'][0]['quantifiers'][0]['instances'][0],event(0))

    def test_prompt_and_context_rule_are_identical_for_all_arms(self):
        from tests.test_feedback_diagnostics import case
        c=case();p=packet()
        prompts=[study.messages(c,'code',{'stdout':'','stderr':''},{},[],{},p,a) for a in t.ARMS]
        self.assertTrue(all(p==prompts[0] for p in prompts))
        with self.assertRaisesRegex(ValueError,'No core content was removed'):
            study.ensure_fits(Tokenizer(),prompts[0],{'max_model_len':10,'max_tokens':4096},'T')

    def test_runner_nla_action_and_resume(self):
        from packet_components import runner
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
            def verify(self,*args,**kwargs):return {'success':kwargs['nla'],'error_type':None,'seconds':.01,'stdout':'','stderr':''}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c={**case(),'code':'CODE','task':{},'paper_label':'NLA','verification':{'stdout':'','stderr':''},'initial_context':{}}
            plan={'ids':['T'],'scope':'test','tools':{},'config':{'seed':10,'verification_timeout':120,'max_model_len':81920,'max_tokens':4096}}
            write_json(root/'inputs/manifest.json',plan);write_json(root/'inputs/cases/T.json',c)
            write_json(root/'inputs/packets/T.json',{a:packet() for a in t.ARMS})
            write_json(root/'inputs/prepared/T.json',{'selection':{a:{} for a in t.ARMS}})
            args=SimpleNamespace(output=root,arm=t.ARMS[0])
            with patch.object(study,'validate',return_value=plan),patch.object(runner.scope,'tools',return_value={}), \
                patch('solver_needs_study.download.source'),patch('baseline.inference.LocalVLLM',Engine), \
                patch.object(runner,'StudyVerifier',Verifier),patch.object(runner,'parse_response',side_effect=json.loads), \
                patch.object(runner,'render',return_value='CODE'),patch.dict('os.environ',{'VERUS_BIN':'v','Z3_BIN':'z'}):
                runner.run(args);runner.run(args)
            self.assertEqual(Engine.calls,1)
            self.assertTrue(read_json(root/t.ARMS[0]/'T/attempt_01/result.json')['success'])


if __name__=='__main__':unittest.main()
