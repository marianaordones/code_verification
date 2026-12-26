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

from baseline.storage import digest,read_json,write_json
from feedback_ladder import packets,study
from tests.test_packet_components import Tokenizer,group


class Reader:
    def __init__(self,values):self.values=values
    def exists(self,path):return path in self.values
    def read(self,path):return copy.deepcopy(self.values[path])
    def raw(self,path):
        value=self.values[path]
        return value if isinstance(value,bytes) else json.dumps(value).encode()


def fixture():
    raw=b'(assert true)\n(check-sat)';sha=digest(raw)
    groups=[group(0),group(1)]
    groups[0]['_behaviours']=[{'kind':'matching loop','suspicious':False,'key':'b1'},
                              {'kind':'multiplicative','suspicious':True,'key':'b2'}]
    for g in groups:g['query_id']='query-0003'
    value={'query_sha256':sha,'groups':groups,'fragment':{'smt':'(assert true)','complete':True,'selection':'last_active_assertion_before_check_sat'},
        'scope_statistics':{'instantiations':42,'quantifiers':3},
        'api_report':{'status':'completed','result':'unknown','reason_unknown':'incomplete','statistics':{
            'quant instantiations':999,'conflicts':4,'arith-conflicts':2,'time':.1},'callback_errors':0,
            'instantiations_by_exact_formula':{},'instantiations_by_outer_qid':{}}}
    class Assets:
        evidence={'unobserved':[{'query_id':'query-0003','formula_sha256':'f','quantifier_smt':'(forall ((x Int)) (P x))',
            'observation_status':'no_event_observed','observed_exact_formula_events':0,'observed_unique_qid_events':0}]}
        def get(self,q):return copy.deepcopy(value)
    reader=Reader({'solver/report.json':{'queries':[{'id':'query-0003','file':'query-0003.smt2','result':'unknown'}]},
        'solver/query-0003.smt2':raw,'scope-collection/query-0003/api/input-quantifiers.json':{
            'quantifiers_found':1,'ast_node_limit_hit':False,'quantifiers_not_saved':0,'quantifiers':[{'qid':'foo','formula_sha256':'f'}]}})
    config={'max_queries':3,'base_token_budget':100000,'complement_token_budget':100000,
        'max_unobserved_quantifiers':20,'behaviour_policy':'annotate'}
    return reader,Assets(),config,value


class LadderTests(unittest.TestCase):
    def full(self):
        r,a,c,_=fixture();return packets.build(r,'',{},a,Tokenizer(),c)[0]

    def test_one_counter_and_nonempty_behaviours_without_filtering(self):
        p=self.full();q=p['base']['queries'][0]
        self.assertEqual(len(q['quantifiers']),2)
        flagged=next(g for g in q['quantifiers'] if g['quantifier_smt']==group(0)['quantifier_smt'])
        self.assertEqual(flagged['detected_behaviours'],['matching_loop','possible_multiplicative'])
        unflagged=next(g for g in q['quantifiers'] if g is not flagged)
        self.assertNotIn('detected_behaviours',unflagged)
        self.assertNotIn('observed_exact_formula_events',flagged)
        self.assertEqual(q['statistics']['instantiations'],42)
        self.assertNotIn('quant instantiations',q['statistics'])
        self.assertEqual(q['statistics']['arith conflicts'],2)

    def test_nested_arms_have_same_groups_and_samples_without_refilling(self):
        p=self.full();original=copy.deepcopy(p)
        arms={a:packets.derive(p,a) for a in packets.ARMS}
        self.assertIsNone(arms['A0'])
        self.assertNotIn('quantifiers',arms['A1']['base']['queries'][0])
        self.assertNotIn('instances',arms['A2']['base']['queries'][0]['quantifiers'][0])
        self.assertIsNone(arms['A3']['complement'])
        self.assertEqual(arms['A3']['base'],arms['A4']['base'])
        five=copy.deepcopy(arms['A5']);five['base'].pop('query_fragments')
        self.assertEqual(five,arms['A4']);self.assertEqual(p,original)
        for a in ('A2','A3','A4','A5'):
            self.assertEqual([g['formula_sha256'] for g in arms[a]['base']['queries'][0]['quantifiers']],
                             [g['formula_sha256'] for g in arms['A5']['base']['queries'][0]['quantifiers']])

    def test_alert_formula_without_callback_samples_is_kept(self):
        r,a,c,value=fixture();value['groups'][0]['_instances']=[]
        p,audit=packets.build(r,'',{},a,Tokenizer(),c)
        q=next(g for g in p['base']['queries'][0]['quantifiers'] if g.get('detected_behaviours'))
        self.assertEqual(q['instances'],[])
        self.assertIsNotNone(q['quantifier_metrics']['observed_instantiation_events'])
        self.assertEqual(audit['selection']['selected_groups_without_samples'],1)

    def test_confirmed_label_supersedes_weaker_duplicate(self):
        g={'_behaviours':[{'kind':'matching loop','suspicious':True},{'kind':'matching loop','suspicious':False}]}
        self.assertEqual(packets.behaviours(g),['matching_loop'])

    def test_fragment_is_first_serialized_field_and_absent_elsewhere(self):
        from feedback_controls.study import packet_block
        full=self.full();text=packet_block(packets.derive(full,'A5'))
        self.assertLess(text.index('query_fragments'),text.index('statistics'))
        for arm in packets.ARMS[:-1]:self.assertNotIn('query_fragments',packet_block(packets.derive(full,arm)))

    def test_missing_trace_metrics_remain_null_not_api_counts(self):
        r,a,c,value=fixture();value['scope_statistics']=None
        for g in value['groups']:g['metrics']={'observed_instantiation_events':None,'average_cost':None,'multiplicativity':None}
        p,_=packets.build(r,'',{},a,Tokenizer(),c)
        self.assertIsNone(p['base']['queries'][0]['statistics']['instantiations'])
        self.assertIsNone(p['base']['queries'][0]['quantifiers'][0]['quantifier_metrics']['observed_instantiation_events'])

    def test_discordant_api_is_not_exposed(self):
        r,a,c,value=fixture();value['api_report']['result']='sat'
        p,audit=packets.build(r,'',{},a,Tokenizer(),c)
        self.assertIsNone(p);self.assertEqual(audit['availability'],'no_concordant_callback_queries')

    def test_api_only_samples_are_kept_with_null_trace_metrics(self):
        r,a,c,value=fixture();sample=value['groups'][0]
        r.values['scope-collection/query-0003/api/instantiations.jsonl']=(json.dumps({
            'quantifier_smt':sample['quantifier_smt'],**sample['_instances'][0]})+'\n').encode()
        value['groups']=[];value['scope_statistics']=None
        p,_=packets.build(r,'',{},a,Tokenizer(),c)
        g=p['base']['queries'][0]['quantifiers'][0]
        self.assertEqual(len(g['instances']),1)
        self.assertIsNone(g['quantifier_metrics']['observed_instantiation_events'])
        self.assertNotIn('detected_behaviours',g)

    def test_failed_callback_process_is_not_exposed(self):
        r,a,c,value=fixture()
        r.values['scope-collection/query-0003/api/process.json']={'returncode':1,'timed_out':False}
        p,_=packets.build(r,'',{},a,Tokenizer(),c)
        self.assertIsNone(p)

    def test_a0_refresh_never_calls_collector(self):
        with patch('feedback_diagnostics.collect.collect',side_effect=AssertionError('must not collect')):
            p,_=study.refreshed(None,None,None,None,None,None,None,None,None,'A0')
        self.assertIsNone(p)

    def test_prepare_freezes_one_superset_for_all_seeds_and_arms(self):
        class OfflineTokenizer(Tokenizer):
            def __init__(self,*args):pass
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);reference=root/'reference';output=root/'output';tokenizer=root/'tokenizer.json'
            tokenizer.write_text('{}')
            case={'code':'CODE','task':{},'paper_label':'NLA','initial_context':{},'verification':{'stdout':'','stderr':''},
                'conventional_template':''.join(f'<{k}>old</{k}>\n' for k in ('current_program','current_action','verus_diagnostics','source_failure_context','attempt_history'))+'Return only the four-field JSON action.'}
            write_json(reference/'cases/T.json',case)
            write_json(reference/'manifest.json',{'ids':['T'],'config':{'model':'Qwen/Qwen2.5-Coder-14B-Instruct'},'tools':{},'files':{}})
            args=SimpleNamespace(output=output,reference=reference,tokenizer=tokenizer,workers=1,seeds=[11,22],gpu_memory_utilization=.95)
            with patch.object(study.scope,'selected_ids',return_value=['T']),patch.object(study,'Tokenizer',OfflineTokenizer), \
                 patch.object(study,'implementation',return_value={'test':'frozen'}),patch.object(study,'build',return_value=(self.full(),{})):
                study.prepare(args);study.prepare(args);plan=study.validate(output/'inputs')
            self.assertEqual(plan['seeds'],[11,22]);self.assertEqual(plan['config']['max_model_len'],65536)
            self.assertEqual(plan['config']['max_tokens'],4096)
            self.assertEqual(len(list((output/'inputs/full').glob('*.json'))),1)
            self.assertEqual(set(read_json(output/'inputs/prepared/T.json')['initial_input_tokens']),set(packets.ARMS))

    def test_runner_seed_policy_nla_and_resume(self):
        from feedback_ladder import runner
        from tests.test_feedback_diagnostics import case
        class Engine:
            tokenizer=Tokenizer();calls=[]
            def __init__(self,*args):pass
            def generate(self,prompt,config,seed):
                Engine.calls.append(seed)
                return {'text':json.dumps({'mechanism':'NLA','statements':'','law':None,'nla':True}),
                    'input_tokens':len(json.dumps(prompt)),'output_tokens':20,'inference_seconds':.01,'truncated':False}
        class Verifier:
            def __init__(self,*args):pass
            def verify(self,*args,**kw):return {'success':kw['nla'],'error_type':None,'seconds':.01,'stdout':'','stderr':''}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c={**case(),'code':'CODE','task':{},'paper_label':'NLA','verification':{'stdout':'','stderr':''},'initial_context':{}}
            plan={'ids':['T'],'seeds':[11,22],'scope':'test','tools':{},'config':{'seed':99,'verification_timeout':120,'max_model_len':65536,'max_tokens':4096}}
            write_json(root/'inputs/manifest.json',plan);write_json(root/'inputs/cases/T.json',c)
            write_json(root/'inputs/full/T.json',self.full());write_json(root/'inputs/prepared/T.json',{'collection':{}})
            args=SimpleNamespace(output=root,arm='A3',seed=11)
            with patch.object(study,'validate',return_value=plan),patch.object(runner.scope,'tools',return_value={}), \
                patch('solver_needs_study.download.source'),patch('baseline.inference.LocalVLLM',Engine), \
                patch.object(runner,'StudyVerifier',Verifier),patch.object(runner,'parse_response',side_effect=json.loads), \
                patch.object(runner,'render',return_value='CODE'),patch.dict('os.environ',{'VERUS_BIN':'v','Z3_BIN':'z'}):
                runner.run(args);runner.run(args)
            self.assertEqual(Engine.calls,[12])
            self.assertTrue(read_json(root/'seed-11/A3/T/task.json')['success'])
            self.assertEqual(read_json(root/'seed-11/A3/T/attempt_01/request.json')['messages'][0]['content'],c['system'])

    @unittest.skipUnless(os.name=='posix','Slurm launcher is checked in WSL')
    def test_launcher_12_gpu_jobs_share_one_prepare(self):
        import shutil
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'scripts').mkdir();(root/'bin').mkdir()
            shutil.copyfile(study.ROOT/'scripts/submit_feedback_ladder.sh',root/'scripts/submit_feedback_ladder.sh')
            write_json(root/'reference/inputs/manifest.json',{})
            fake=root/'bin/sbatch';capture=root/'calls.jsonl'
            fake.write_text('#!'+sys.executable+'\nimport os,sys,json\nwith open(os.environ["CAPTURE"],"a") as f: f.write(json.dumps(sys.argv[1:])+"\\n")\nprint("12345")\n')
            fake.chmod(0o755)
            env={**os.environ,'PATH':str(fake.parent)+os.pathsep+os.environ['PATH'],'CAPTURE':str(capture)}
            subprocess.run(['bash',str(root/'scripts/submit_feedback_ladder.sh'),'--reference','reference','--qos','high'],env=env,check=True,capture_output=True)
            calls=[json.loads(line) for line in capture.read_text().splitlines()]
            self.assertEqual(len(calls),14)
            self.assertNotIn('--gres=gpu:L40S:1',calls[0])
            self.assertIn('scripts/slurm/feedback_ladder_prepare.slurm',calls[0])
            for call in calls[1:13]:
                self.assertIn('--gres=gpu:L40S:1',call);self.assertIn('--dependency=afterok:12345',call)
            self.assertTrue(any(a.startswith('--dependency=afterany:') for a in calls[-1]))


if __name__=='__main__':unittest.main()
