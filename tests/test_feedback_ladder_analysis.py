import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from baseline.storage import digest, read_json, write_json
from scripts.analyze_feedback_ladder import add_records, analyze, load_study, mechanism, pair, exact_mcnemar, aggregate_rates
from scripts.extend_feedback_ladder import extend


class AnalysisTests(unittest.TestCase):
    def test_sequential_arm_is_included(self):
        s={'completed':462,'expected':462,'errors':{'syntax':1,'null':1},'edit_errors':{}}
        a=aggregate_rates({('1','A1_then_A3'):s})
        self.assertEqual(a['A1_then_A3']['verifier_outcomes']['syntax']['mean'],.5)

    def test_equal_seed_weights_and_pending_exclusion(self):
        def run(errors):
            return {'completed':462,'expected':462,'errors':errors,'edit_errors':{'no_effect':1}}
        data={('1','A0'):run({'syntax':1,'verification':1}),
              ('2','A0'):run({'syntax':1,'verification':9}),
              ('3','A0'):{**run({'syntax':20}),'completed':20}}
        a=aggregate_rates(data)['A0']
        self.assertAlmostEqual(a['verifier_outcomes']['syntax']['mean'],.3)
        self.assertAlmostEqual(a['verifier_outcomes']['syntax']['pooled'],2/12)
        self.assertEqual(a['seeds'],['1','2'])
        self.assertEqual(a['verifier_outcomes']['syntax']['count_mean'],1)
        self.assertEqual(a['verifier_outcomes']['syntax']['numerator_total'],2)
        self.assertIsNone(a['mechanism']['1']['agreement']['mean'])

    def test_controls_and_prose_summary_use_raw_labels_and_complete_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            write_json(root/'inputs/manifest.json',{'ids':['x','y'],'config':{},'seeds':[1,2],
                                                    'arms':['wrong_same_A1','prose_A3']})
            for key,label in [('x','AX'),('y','NLA')]:
                write_json(root/'inputs/cases'/f'{key}.json',{'paper_label':label})
            for seed in [1,2]:
                for arm in ['wrong_same_A1','prose_A3']:
                    for key in ['x','y']:
                        if seed==2 and arm=='prose_A3' and key=='y': continue
                        folder=root/f'seed-{seed}'/arm/key
                        valid=key=='x'
                        write_json(folder/'attempt_01/response.json',{'text':'{"mechanism":"AX"}' if valid else 'not JSON'})
                        result={'attempt':1,'success':False,'error_type':'syntax' if valid else 'verification',
                                'edit_error':None if valid else 'JSON invalid'}
                        write_json(folder/'task.json',{'success':False,'attempts':[result]})
            records,rows,_=load_study(root,[])
            rates=aggregate_rates(records)
            self.assertEqual(rates['prose_A3']['seeds'],['1'])
            self.assertEqual(rates['wrong_same_A1']['mechanism']['1']['agreement']['mean'],.5)
            self.assertEqual(rates['prose_A3']['mechanism']['1']['valid_label_fraction']['mean'],.5)
            analyze(records,rows,[],root/'audit')
            summary=(root/'audit/outcomes-summary.md').read_text(encoding='utf-8')
            self.assertIn('prose_A3',summary)
            self.assertIn('| 2 | prose_A3 | 1/2 | no |',summary)
            self.assertIn('1.0 (50.0%)',summary)
            self.assertIn('JSON invalid',summary)
            self.assertTrue((root/'audit/outcomes-mean.csv').exists())

    def test_paired_counts_exclude_pending(self):
        a={'_completed_ids':['a','b'],'solved_ids':['a'],'expected':3,'completed':2}
        b={'_completed_ids':['b','c'],'solved_ids':['b','c'],'expected':3,'completed':2}
        p=pair(a,b)
        self.assertEqual(p['jointly_completed'],1)
        self.assertEqual(p['only_right'],['b'])
        self.assertEqual(p['only_left'],[])

    def test_unknown_completion_is_unavailable(self):
        self.assertFalse(pair({'_ids':None,'completed':2,'expected':3},{'_ids':None,'completed':2,'expected':3})['available'])

    def test_label_conditional_denominators_and_class_skew(self):
        rows=[{'proposal':1,'model_called':True,'truth':'NLA','prediction':'NLA','prediction_status':'valid_label','proposed_nla':True,'success':False},
              {'proposal':1,'model_called':True,'truth':'AX','prediction':None,'prediction_status':'response_missing','proposed_nla':None,'success':False},
              {'proposal':2,'model_called':True,'truth':'AX','prediction':'NLA','prediction_status':'valid_label','proposed_nla':True,'success':False}]
        m=mechanism(rows,3)
        self.assertEqual(m['1']['agreement_among_recorded'],.5)
        self.assertEqual(m['1']['agreement_among_valid'],1)
        self.assertEqual(m['1']['missing_first_model_calls'],1)
        self.assertEqual(m['2']['recorded_model_calls'],1)
        self.assertIsNone(m['2']['correct_over_expected_first_only'])
        self.assertEqual(exact_mcnemar(0,5),.0625)

    def test_rejected_response_does_not_inherit_action_mechanism(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            write_json(root/'inputs/manifest.json',{'ids':['x'],'config':{},'seeds':[10],'arms':['A0']})
            write_json(root/'inputs/cases/x.json',{'paper_label':'AX'})
            folder=root/'seed-10/A0/x/attempt_01'
            write_json(folder/'response.json',{'text':'{"mechanism":"NLA","nla":true}'})
            write_json(folder/'action.json',{'mechanism':'AX','nla':False})
            result={'attempt':1,'success':False,'edit_error':'Missing field','error_type':'verification','nla_enabled':False}
            write_json(root/'seed-10/A0/x/task.json',{'success':False,'attempts':[result]})
            records,rows,_=load_study(root,[])
            self.assertEqual(rows[0]['prediction'],'NLA')
            self.assertTrue(rows[0]['proposed_nla'])
            self.assertFalse(rows[0]['accepted_nla_setting'])
            self.assertEqual(records['10','A0']['mechanisms']['1']['correct'],0)
            # Missing raw response must remain unavailable despite action.json.
            (folder/'response.json').unlink()
            _,rows,_=load_study(root,[])
            self.assertIsNone(rows[0]['prediction'])
            analyze(records,rows,[],root/'audit')
            self.assertEqual(read_json(root/'audit/analysis.json')['mechanisms']['10:A0']['1']['correct'],0)
            self.assertTrue((root/'audit/attempts.csv').exists())

    def test_duplicate_conflict(self):
        s={'expected':1,'completed':1,'solved':1,'through_proposal':{'1':1},'by_category':{'AX':1},'solved_ids':['x']}
        dest={}; add_records(dest,{('1','A0'):s})
        with self.assertRaises(ValueError): add_records(dest,{('1','A0'):{**s,'solved':0}})


class SeedExtensionTests(unittest.TestCase):
    def test_frozen_content_and_source_remain_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'source';target=Path(tmp)/'new'
            files={'cases/x.json':{'code':'fn x() {}','system':'same prompt'},'full/x.json':{'packet':'same'},
                   'preparation-identity.json':{'seeds':[1,2]},'preparation-summary.json':{'seeds':[1,2]}}
            for name,value in files.items():write_json(source/'inputs'/name,value)
            plan={'ids':['x'],'seeds':[1,2],'files':{n:digest((source/'inputs'/n).read_bytes()) for n in files},'config':{}}
            write_json(source/'inputs/manifest.json',plan)
            original=(source/'inputs/manifest.json').read_bytes()
            def check(inputs):
                p=read_json(inputs/'manifest.json')
                for name,sha in p['files'].items():self.assertEqual(digest((inputs/name).read_bytes()),sha)
                return p
            with patch('scripts.extend_feedback_ladder.validate',side_effect=check):
                extend(source,target,[3]);extend(source,target,[3])
                self.assertEqual((source/'inputs/manifest.json').read_bytes(),original)
                for name in ('cases/x.json','full/x.json'):
                    self.assertEqual((source/'inputs'/name).read_bytes(),(target/'inputs'/name).read_bytes())
                self.assertEqual(read_json(target/'inputs/manifest.json')['seeds'],[3])
                with self.assertRaises(ValueError):extend(source,Path(tmp)/'bad',[2])
                with self.assertRaises(ValueError):extend(source,source/'nested',[3])
                with self.assertRaises(ValueError):extend(source,target,[4])

    @unittest.skipUnless(os.name=='posix','Shell launcher is checked in WSL')
    def test_launcher_new_seed_keeps_run_arguments_and_dependencies(self):
        repo=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'scripts').mkdir();(root/'bin').mkdir()
            shutil.copyfile(repo/'scripts/submit_feedback_ladder_seed.sh',root/'scripts/submit_feedback_ladder_seed.sh')
            write_json(root/'source/inputs/manifest.json',{})
            fake=root/'bin/sbatch';capture=root/'calls.jsonl'
            fake.write_text('#!'+sys.executable+'\nimport os,sys,json\nwith open(os.environ["CAPTURE"],"a") as f: f.write(json.dumps(sys.argv[1:])+"\\n")\nprint("12345")\n')
            fake.chmod(0o755)
            env={**os.environ,'PATH':str(fake.parent)+os.pathsep+os.environ['PATH'],'CAPTURE':str(capture)}
            subprocess.run(['bash',str(root/'scripts/submit_feedback_ladder_seed.sh'),'--source','source','--seed','77','--gpu','A100','--qos','low'],env=env,check=True,capture_output=True)
            calls=[json.loads(line) for line in capture.read_text().splitlines()]
            self.assertEqual(len(calls),8)
            self.assertIn('scripts/slurm/feedback_ladder_extend.slurm',calls[0])
            for call in calls[1:7]:
                self.assertIn('--gres=gpu:A100:1',call)
                self.assertIn('--qos=low',call)
                self.assertIn('--dependency=afterok:12345',call)
                self.assertIn('77',call)
            self.assertTrue(any(a.startswith('--dependency=afterany:') for a in calls[-1]))


if __name__=='__main__':unittest.main()
