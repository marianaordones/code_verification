import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from baseline.storage import digest, read_json, write_json, write_text
from shuffled_internals import study
from solver_needs_study.actions import EMPTY, render


def sample_case(key='V-1', family='one'):
    task = {'prefix': 'use vstd::prelude::*;\nverus! { proof fn f() {\n',
            'suffix': '\n} }\n', 'proof_context': True}
    code = render(task, EMPTY)
    user = ''.join('<' + k + '>\n' + v + '\n</' + k + '>\n' for k, v in [
        ('current_program', code), ('current_action', json.dumps(EMPTY)), ('verus_diagnostics', 'failed'),
        ('source_failure_context', '{}'), ('attempt_history', '[]'), ('checked_law_catalogue', 'same catalogue')])
    user += '<solver_internals>RIGHT_TASK_INTERNALS</solver_internals>\n'
    user += '<complementary_internals>RIGHT_TASK_COMPLEMENT</complementary_internals>\n'
    user += 'Return only the four-field JSON action.'
    return {'id': key, 'family': family, 'paper_label': 'Other', 'code': code, 'task': task,
            'verification': {'success': False, 'error_type': 'verification', 'stdout': '', 'stderr': 'failed'},
            'system': 'unchanged source system', 'conventional_template': study.strip_internals(user),
            'initial_context': {}, 'candidate_token_sha256': key, 'original_internal_tokens': 50,
            'recipient_initial_packet_available': True}


class ShuffledTests(unittest.TestCase):
    def test_both_blocks_are_donor_only(self):
        case = sample_case()
        packet = {'base': {'queries': [{'donor_marker': 'WRONG_BASE'}]},
                  'complement': {'donor_marker': 'WRONG_COMPLEMENT'}}
        msg = study.messages(case, packet, case['code'], case['verification'], EMPTY, [], {})
        text = json.dumps(msg)
        self.assertNotIn('RIGHT_TASK', text)
        self.assertIn('WRONG_BASE', text)
        self.assertIn('WRONG_COMPLEMENT', text)
        self.assertIn('proof fn f()', text)

    def test_mapping_excludes_self_and_same_source_family(self):
        class Tokenizer:
            def count(self, *args, **kwargs): return 10
        cases = {key: sample_case(key, family) for key, family in [('A', 'f1'), ('B', 'f1'), ('C', 'f2'), ('D', 'f3')]}
        packets = {key: {'base': {}, 'complement': {}, 'source_tokens': 50} for key in cases}
        first, _ = study.choose_donors(cases, packets, Tokenizer(), {'max_tokens': 4096, 'max_model_len': 61440}, 10)
        second, _ = study.choose_donors(cases, packets, Tokenizer(), {'max_tokens': 4096, 'max_model_len': 61440}, 10)
        self.assertEqual(first, second)
        for key, item in first.items():
            self.assertNotEqual(key, item['donor_id'])
            self.assertNotEqual(cases[key]['family'], cases[item['donor_id']]['family'])

    def test_run_three_budget_resume_and_no_correct_smt_capture(self):
        generated, captures = [], []
        class Model:
            class Tokenizer:
                def apply_chat_template(self, *args, **kw): return [1, 2]
            tokenizer = Tokenizer()
            def __init__(self, config): pass
            def generate(self, messages, config, seed):
                generated.append(seed)
                text = json.dumps(messages)
                assert 'WRONG_BASE' in text and 'WRONG_COMPLEMENT' in text and 'RIGHT_TASK' not in text
                action = 'bad JSON' if seed == 20261019 else json.dumps({**EMPTY, 'statements': 'assert(true);'})
                return {'text': action, 'input_tokens': 2, 'output_tokens': 3, 'inference_seconds': .01, 'truncated': False}
        class Checker:
            def __init__(self, *args): pass
            def verify(self, source, nla=False, capture=True):
                captures.append(capture)
                good = 'assert(true);' in source.read_text()
                return {'success': good, 'error_type': None if good else 'verification', 'stdout': '', 'stderr': '', 'seconds': .01}
        with tempfile.TemporaryDirectory() as tmp:
            inputs, output = Path(tmp) / 'inputs', Path(tmp) / 'output'
            case = sample_case()
            write_json(inputs / 'cases/V-1.json', case)
            write_json(inputs / 'packets/V-2.json', {'base': {'queries': [{'marker': 'WRONG_BASE'}]}, 'complement': {'marker': 'WRONG_COMPLEMENT'}})
            write_text(Path(tmp) / 'verus', 'verus'); write_text(Path(tmp) / 'z3', 'z3')
            plan = {'ids': ['V-1'], 'scope': 'test', 'config': {'seed': 20261018, 'max_tokens': 4096, 'max_model_len': 61440, 'verification_timeout': 120},
                    'mapping': {'V-1': {'donor_id': 'V-2'}}, 'tools': {'verus': {'sha256': digest(b'verus')}, 'z3': {'sha256': digest(b'z3')}}}
            write_json(inputs / 'manifest.json', plan)
            write_text(output / '.run.lock', '')
            with patch.object(study, 'validate', return_value=plan), patch.object(study, 'implementation', return_value={}), \
                 patch.object(study, 'StudyVerifier', Checker), patch.object(study, 'source_context', return_value={}), \
                 patch('baseline.inference.LocalVLLM', Model), patch('solver_needs_study.download.source'), \
                 patch.dict('os.environ', {'VERUS_BIN': str(Path(tmp) / 'verus'), 'Z3_BIN': str(Path(tmp) / 'z3')}):
                study.run(inputs, output)
                study.run(inputs, output)
                def invalid_response(self, prompt, config, seed):
                    generated.append(seed)
                    return {'text': 'invalid JSON', 'input_tokens': 2, 'output_tokens': 3,
                            'inference_seconds': .01, 'truncated': False}
                with patch.object(Model, 'generate', invalid_response):
                    study.run(inputs, Path(tmp) / 'always-failed')
            self.assertEqual(generated, [20261019, 20261020, 20261019, 20261020, 20261021])
            self.assertEqual(captures, [False] * 5)
            result = read_json(output / 'comparison.json')
            self.assertTrue(result['complete'])
            self.assertEqual(result['through_proposal'], {'1': 0, '2': 1, '3': 1})
            failed = read_json(Path(tmp) / 'always-failed' / 'comparison.json')
            self.assertEqual(failed['attempts'], 3)
            self.assertEqual(failed['solved'], 0)
            self.assertFalse(any(p.name == 'solver' for p in output.rglob('*')))


if __name__ == '__main__': unittest.main()
