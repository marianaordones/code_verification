import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts.sft_continuation import adapter_identity


class ContinuationTests(unittest.TestCase):
    def prepare(self, root):
        adapter=root/'old/adapter'
        adapter.mkdir(parents=True)
        (adapter/'adapter_config.json').write_text(json.dumps({'peft_type':'LORA'}))
        (adapter/'adapter_model.safetensors').write_bytes(b'test-weights')
        manifest={'files_sha256':{'train.jsonl':'a','validation.jsonl':'b'}}
        (adapter.parent/'training-provenance.json').write_text(json.dumps({
            'model':'qwen','revision':'pin','dataset_manifest':manifest,'smoke':False,'epochs':1}))
        return adapter,manifest

    def test_identity_and_dataset_match(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work); adapter,manifest=self.prepare(root)
            identity=adapter_identity(adapter,manifest,'qwen','pin',root/'new')
            self.assertEqual(identity['previous_epochs'],1)
            self.assertEqual(len(identity['files_sha256']),3)
            self.assertEqual(adapter_identity(adapter.parent,manifest,'qwen','pin',root/'new'),identity)

    def test_reject_changed_data_wrong_model_and_overwrite(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work); adapter,manifest=self.prepare(root)
            for data,model,output in [({'files_sha256':{}},'qwen',root/'new'),
                                      (manifest,'wrong',root/'new'),(manifest,'qwen',adapter.parent/'child')]:
                with self.assertRaises(ValueError):
                    adapter_identity(adapter,data,model,'pin',output)

    def test_reject_incomplete_adapter(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work); adapter,manifest=self.prepare(root)
            (adapter/'adapter_model.safetensors').unlink()
            with self.assertRaisesRegex(ValueError,'Incomplete'):
                adapter_identity(adapter,manifest,'qwen','pin',root/'new')

    def test_export_allows_only_proven_historical_trainer_change(self):
        from scripts.train_safe_multiedit_continue import validate_export
        from localized_sft.editor import FORMAT
        import hashlib
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            adapter,manifest=self.prepare(root)
            data=root/'data'; data.mkdir()
            (root/'scripts').mkdir()
            (root/'scripts/train_safe_sft.py').write_text('new trainer')
            (root/'editor.py').write_text('stable editor')
            (data/'train.jsonl').write_text('train')
            sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
            manifest={'response_format':FORMAT,'files_sha256':{'train.jsonl':sha(data/'train.jsonl')},
                'implementation':{'scripts/train_safe_sft.py':'historical','editor.py':sha(root/'editor.py')}}
            (data/'manifest.json').write_text(json.dumps(manifest))
            provenance={'model':'Qwen/Qwen2.5-Coder-14B-Instruct',
                'revision':'aedcc2d42b622764e023cf882b6652e646b95671',
                'dataset_manifest':manifest,'epochs':1,'smoke':False,'training_code_sha256':'historical'}
            (adapter.parent/'training-provenance.json').write_text(json.dumps(provenance))
            with patch('scripts.train_safe_multiedit_continue.ROOT',root):
                validate_export(data,adapter,root/'new')
                (root/'editor.py').write_text('changed editor')
                with self.assertRaisesRegex(ValueError,'editor'):
                    validate_export(data,adapter,root/'new')


if __name__=='__main__':unittest.main()
