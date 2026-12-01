import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from baseline.storage import read_json, write_json, write_text
from localized_sft.editor import EditError, regions
from nla_multiedit import actions, evaluate

CODE = 'use vstd::prelude::*;\nverus! { fn f(n: int) { proof { assert(n == n); } } }\n'
CATALOGUE = {'test-law': 'pub broadcast proof fn ax() ensures true {}'}


class NlaTests(unittest.TestCase):
    def test_prepare_filters_nla_and_preserves_original_seed_indices(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, output = Path(tmp) / 'source', Path(tmp) / 'output'
            tasks = [{'id': 'excluded', 'category': 'AX', 'status': 'eligible'}]
            for i in range(107):
                key = f'case-{i}'
                tasks.append({'id': key, 'category': 'NLA', 'status': 'eligible'})
                folder = source / 'inputs' / key
                write_text(folder / 'candidate.rs', CODE)
                write_text(folder / 'original.rs', CODE)
                write_json(folder / 'verification.json', {'success': False, 'stdout': '', 'stderr': 'failed'})
            write_json(source / 'manifest.json', {'benchmark': 'solver-needs', 'response_format': evaluate.FORMAT,
                'adapter_identity': {'id': 'adapter'}, 'tools': {}, 'tasks': tasks})
            args = SimpleNamespace(source=source, output=output, adapter=Path(tmp) / 'adapter')
            with patch.object(evaluate, 'adapter_identity', return_value={'id': 'adapter'}), \
                 patch.object(evaluate, 'tool_hashes', return_value={}), \
                 patch.object(evaluate, 'upstream', return_value=(None, SimpleNamespace(LAWS=CATALOGUE))), \
                 patch('builtins.print'):
                evaluate.prepare(args)
            plan = read_json(output / 'manifest.json')
            self.assertEqual(len(plan['tasks']), 107)
            self.assertEqual(plan['tasks'][0]['seed_index'], 1)
            self.assertEqual(plan['tasks'][-1]['seed_index'], 107)
            self.assertFalse((output / 'inputs' / 'excluded').exists())

    def test_setting_only_action_and_strict_validation(self):
        changed, settings = actions.apply_action(CODE, '{"edits":[],"nla":true,"law":null}', regions(CODE), actions.EMPTY, CATALOGUE)
        self.assertEqual(changed, CODE)
        self.assertTrue(settings['nla'])
        for text in ['{"edits":[],"nla":false,"law":null}',
                     '{"edits":[],"nla":"true","law":null}',
                     '{"edits":[],"nla":true,"law":"unknown"}',
                     '{"edits":[],"nla":false,"nla":true,"law":null}']:
            with self.assertRaises(EditError):
                actions.apply_action(CODE, text, regions(CODE), actions.EMPTY, CATALOGUE)

    def test_setting_cannot_bypass_invalid_edit(self):
        action = {'edits': [{'site_id': 'missing', 'replacement': 'proof {}'}], 'nla': True, 'law': None}
        with self.assertRaises(EditError):
            actions.apply_action(CODE, json.dumps(action), regions(CODE), actions.EMPTY, CATALOGUE)

    def test_catalogue_injection_and_prompt(self):
        code = actions.render_law('// verus! { not code\n' + CODE, 'test-law', CATALOGUE)
        self.assertEqual(code.count('broadcast use __solver_needs_law::ax;'), 1)
        self.assertIn(CATALOGUE['test-law'], code)
        prompt = actions.messages(CODE, 'failed', settings=actions.EMPTY, catalogue=CATALOGUE)
        self.assertIn('smt.arith.nl=true', prompt[0]['content'])
        self.assertNotIn('Return exactly one JSON object {"edits"', prompt[0]['content'])
        self.assertIn('LAW test-law', prompt[1]['content'])

    def test_run_uses_saved_seed_checked_catalogue_and_nla_and_resumes(self):
        calls, gates, seeds = [], [], []
        class Engine:
            class Tokenizer:
                def apply_chat_template(self, *a, **kw): return [1, 2]
            tokenizer = Tokenizer()
            def __init__(self, *args): pass
            def generate(self, request, seed):
                seeds.append(seed)
                return {'text': '{"edits":[],"nla":true,"law":"test-law"}', 'input_tokens': 2, 'output_tokens': 3, 'truncated': False}
        class Checker:
            def verify(self, path, nla=False):
                calls.append((path.read_text(), nla))
                return {'success': True, 'error_type': None, 'stdout': '', 'stderr': ''}
        def gate(original, changed, *args):
            gates.append(changed)
            return {'status': 'valid'}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            initial = root / 'inputs' / 'example'
            write_text(initial / 'candidate.rs', CODE)
            write_text(initial / 'original.rs', CODE)
            write_json(initial / 'verification.json', {'success': False, 'stdout': '', 'stderr': 'failed'})
            write_json(root / 'catalogue.json', CATALOGUE)
            plan = {'adapter': 'fake', 'benchmark': 'solver-needs', 'scope': 'test', 'tasks': [
                {'id': 'example', 'category': 'NLA', 'status': 'eligible', 'seed_index': 20}]}
            write_json(root / 'manifest.json', plan)
            with patch.object(evaluate, 'validate', return_value=plan), patch.object(evaluate, 'Engine', Engine), \
                 patch.object(evaluate, 'verifier', return_value=Checker()), patch.object(evaluate, 'preservation', side_effect=gate), \
                 patch.object(evaluate, 'collect_events'), patch.object(evaluate, 'internals', return_value={'internals': None}), \
                 patch.dict('os.environ', {'LYNETTE_BIN': 'fake'}):
                evaluate.run(root)
                evaluate.run(root)
            self.assertEqual(seeds, [20261218, 20261218])
            self.assertEqual(gates, [CODE, CODE])
            self.assertTrue(all(nla and '__solver_needs_law' in code for code, nla in calls))
            report = read_json(root / 'comparison.json')
            for summary in report['summaries'].values():
                self.assertEqual(summary['solved'], 1)
                self.assertEqual(summary['nla_successes'], 1)


if __name__ == '__main__':
    unittest.main()
