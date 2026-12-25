import copy
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from baseline.storage import digest, read_json, write_json
from packet_components import study
from packet_components.adapt import adapt
from packet_components.transforms import ARMS


class AdaptTests(unittest.TestCase):
    def source(self,root,n=50000):
        source=root/'original';inputs=source/'inputs'
        old={'packet_components/study.py':'old','editor.py':'same'}
        config={'max_model_len':81920,'max_tokens':4096,'rope_scaling':{'factor':3.0}}
        write_json(inputs/'cases/T.json',{'system':'unchanged prompt','code':'unchanged program'})
        write_json(inputs/'packets/T.json',{a:{'base':'unchanged','complement':'unchanged'} for a in ARMS})
        write_json(inputs/'prepared/T.json',{'id':'T','initial_input_tokens':{a:n for a in ARMS}})
        write_json(inputs/'preparation-identity.json',{'config':config,'implementation':old})
        write_json(inputs/'preparation-summary.json',{'arms':{a:{'max_input_tokens':n} for a in ARMS}})
        plan={'ids':['T'],'config':config,'implementation':old,'old_config':{'max_model_len':81920},'initial_history_headroom':4096}
        plan['files']={p.relative_to(inputs).as_posix():digest(p.read_bytes()) for p in inputs.rglob('*') if p.is_file()}
        write_json(inputs/'manifest.json',plan)
        return source

    def args(self,root,source):
        return SimpleNamespace(reuse_inputs=source,output=root/'adapted',context=65536,gpu_memory_utilization=.95)

    def patches(self):
        return patch.object(study,'implementation',return_value={'packet_components/study.py':'new','editor.py':'same','packet_components/adapt.py':'new'})

    def test_reuses_exact_inputs_preserves_rope_and_feedback_budget(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=self.source(root);args=self.args(root,source)
            original=(source/'inputs/manifest.json').read_bytes()
            with self.patches(),patch.object(study.scope,'selected_ids',return_value=['T']):
                adapt(args);adapt(args)
            for name in ('cases/T.json','packets/T.json','prepared/T.json'):
                self.assertEqual((source/'inputs'/name).read_bytes(),(args.output/'inputs'/name).read_bytes())
            new=read_json(args.output/'inputs/manifest.json')
            self.assertEqual(new['config']['max_model_len'],65536)
            self.assertEqual(new['config']['gpu_memory_utilization'],.95)
            self.assertEqual(new['config']['max_tokens'],4096)
            self.assertEqual(new['config']['rope_scaling'],{'factor':3.0})
            self.assertEqual(new['old_config']['max_model_len'],81920)
            self.assertEqual((source/'inputs/manifest.json').read_bytes(),original)

    def test_overflow_is_recorded_for_runtime_trimming(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=self.source(root,60000);args=self.args(root,source)
            with self.patches(),patch.object(study.scope,'selected_ids',return_value=['T']):
                adapt(args)
            new=read_json(args.output/'inputs/manifest.json')
            self.assertTrue(new['memory_adaptation']['prompts_may_be_trimmed'])
            self.assertEqual(len(new['memory_adaptation']['potential_overflow_with_initial_history_headroom']),4)
            self.assertEqual((source/'inputs/packets/T.json').read_bytes(),(args.output/'inputs/packets/T.json').read_bytes())

    def test_unrelated_drift_and_started_runs_are_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=self.source(root);args=self.args(root,source)
            with patch.object(study.scope,'selected_ids',return_value=['T']):
                with patch.object(study,'implementation',return_value={'packet_components/study.py':'new','editor.py':'changed'}):
                    with self.assertRaisesRegex(ValueError,'Unrelated implementation drift'):adapt(args)
                write_json(source/ARMS[0]/'T/attempt_01/request.json',{})
                with self.patches():
                    with self.assertRaisesRegex(ValueError,'already contains model requests'):adapt(args)


if __name__=='__main__':unittest.main()
