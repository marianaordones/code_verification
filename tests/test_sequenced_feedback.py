import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('sequenced', Path(__file__).parents[1] / 'scripts/sequenced_feedback_study.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SequencedTests(unittest.TestCase):
    def test_latest_prior_fallback_never_reads_future(self):
        sequence = [{'proposal': 1, 'packet': {'marker': 'initial'}},
                    {'proposal': 3, 'packet': {'marker': 'third'}}]
        packet, audit = module.choose(sequence, 2)
        self.assertEqual(packet['marker'], 'initial')
        self.assertTrue(audit['fallback'])
        self.assertEqual(audit['source_proposal'], 1)
        self.assertFalse(module.choose(sequence, 3)[1]['fallback'])
        self.assertIsNone(module.choose([sequence[1]], 2)[0])

    def test_three_arms_actual_seeds_packets_and_resume(self):
        from tests.test_shuffled_internals import sample_case
        from baseline.storage import write_json, write_text, read_json, digest
        case = sample_case(); case['initial_context'] = {}
        case['paper_label'] = 'AX'
        own = {'base': {'queries': [{'marker': 'OWN'}]}}
        first = {'base': {'queries': [{'marker': 'DONOR1'}]}}
        third = {'base': {'queries': [{'marker': 'DONOR3'}]}}
        generated, capture = [], []
        class Engine:
            class Tokenizer:
                def apply_chat_template(self, *a, **kw): return [1]
            tokenizer = Tokenizer()
            def __init__(self, config): pass
            def generate(self, prompt, config, seed):
                generated.append((str(prompt), seed))
                return {'text': 'not JSON', 'input_tokens': 1, 'output_tokens': 1,
                        'inference_seconds': .01, 'truncated': False}
        class Checker:
            def __init__(self, *a): pass
            def verify(self, path, nla=False, capture=True):
                captures.append(capture)
                return {'success': False, 'error_type': 'verification', 'stdout': '', 'stderr': '', 'seconds': .01}
        captures = []
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); inputs, output = root / 'inputs', root / 'output'
            for name in ('verus', 'z3'): write_text(root / name, name)
            write_json(inputs / 'cases/V-1.json', case)
            write_json(inputs / 'packets/V-1.json', own)
            write_json(inputs / 'sequences/V-2.json', [{'proposal': 1, 'packet': first}, {'proposal': 3, 'packet': third}])
            write_json(inputs / 'manifest.json', {})
            plan = {'ids': ['V-1'], 'config': {'seed': 100, 'verification_timeout': 120, 'max_tokens': 4096, 'max_model_len': 61440},
                    'tools': {n: {'sha256': digest(n.encode())} for n in ('verus', 'z3')},
                    'mapping': {a: {'V-1': {'donor_id': 'V-2'}} for a in ('wrong_same', 'wrong_different')}}
            with patch.object(module, 'validate', return_value=plan), patch.object(module, 'implementation', return_value={}), \
                 patch.object(module, 'report'), patch.object(module, 'StudyVerifier', Checker), \
                 patch.object(module.base, 'refresh', return_value=(own, {})), patch.object(module, 'source_context', return_value={}), \
                 patch('baseline.inference.LocalVLLM', Engine), patch('solver_needs_study.download.source'), \
                 patch.dict('os.environ', {'VERUS_BIN': str(root/'verus'), 'Z3_BIN': str(root/'z3')}):
                for arm in module.ARMS:
                    module.run(inputs, output, arm)
                    module.run(inputs, output, arm)
            self.assertEqual([s for _, s in generated], [101, 102, 103] * 3)
            self.assertEqual(captures, [True]*3 + [False]*6)
            for start in (3, 6):
                self.assertIn('DONOR1', generated[start][0])
                self.assertIn('DONOR1', generated[start+1][0])
                self.assertIn('DONOR3', generated[start+2][0])
            second = read_json(output / 'wrong_same/V-1/attempt_02/exposure.json')
            self.assertTrue(second['fallback'])
            self.assertEqual(second['source_proposal'], 1)


if __name__ == '__main__': unittest.main()
