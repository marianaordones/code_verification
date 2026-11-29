import json
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from scope_study.packets import structure, restore, blocks, payload, dump, bounded
from scope_study.__main__ import report


class Tokenizer:
    def encode(self, text, **kwargs):
        return list(text.encode())

    def apply_chat_template(self, messages, **kwargs):
        return list(dump(messages).encode())


def fixture():
    return {'query': {'query': 'q1', 'query_sha256': 'hash'}, 'data': {
        'quantifiers': [{'id': 'q0', 'formula': '(forall ((x Int)) (! (p x) :qid user_candidate))'}],
        'profiles': [{'quantifier': 'q0', 'total_cost': 2}], 'behaviours': [],
        'instances': [{'id': 'i0', 'quantifier': 'q0', 'bindings': ['x']}],
        'nodes': [{'id': 'n0', 'reference': 'i0'}, {'id': 'n1', 'reference': 'e0'}],
        'edges': [{'from': 'n1', 'to': 'n0', 'kind': 'term'}],
        'proofs': [{'id': 'p0', 'rule': 'PR_HYPOTHESIS', 'prerequisites': [], 'result': '(p x)'},
                   {'id': 'p1', 'rule': 'PR_MP', 'prerequisites': ['p0'], 'result': '(q x)'}]}}


class ScopeTests(unittest.TestCase):
    def test_lossless_base_and_reference_reuse(self):
        value = {'formula': 'a', 'again': ['a', None, 1, False, {'$ref': 'original'}]}
        structured = structure(value)
        self.assertEqual(restore(structured), value)
        self.assertEqual(structured['base']['formula'], structured['base']['again'][0])

    def test_fixed_blocks_in_all_arms(self):
        extras = blocks([fixture()], Tokenizer(), {'x_budget': 8192, 'y_budget': 4096})
        base = structure({'internals': 'same'})
        c, cx, cy, g = [payload(base, extras, a) for a in ('C','CX','CY','G')]
        self.assertEqual(c['C'], g['C'])
        self.assertEqual(cx['X'], g['X'])
        self.assertEqual(cy['Y'], g['Y'])
        self.assertNotIn('X', c)
        self.assertNotIn('Y', cx)

    def test_dependency_endpoints_and_proof_closure(self):
        output = blocks([fixture()], Tokenizer(), {'x_budget': 8192, 'y_budget': 4096})
        for bundle in output['X']:
            ids = {n['id'] for n in bundle['nodes']}
            self.assertTrue(all(e['from'] in ids and e['to'] in ids for e in bundle['edges']))
        for bundle in output['Y']:
            ids = {p['id'] for p in bundle['steps']}
            self.assertTrue(all(set(p['prerequisites']) <= ids for p in bundle['steps']))

    def test_missing_prerequisite_is_not_exposed(self):
        evidence = fixture()
        evidence['data']['proofs'][1]['prerequisites'] = ['missing']
        out = blocks([evidence], Tokenizer(), {'x_budget': 8192, 'y_budget': 4096})
        self.assertFalse(any(b['root'] == 'p1' for b in out['Y']))

    def test_budget_and_no_invented_evidence(self):
        out = blocks([fixture()], Tokenizer(), {'x_budget': 5, 'y_budget': 5})
        self.assertEqual(out['X'], [])
        self.assertEqual(out['Y'], [])
        self.assertEqual(blocks([], Tokenizer(), {'x_budget': 5, 'y_budget': 5})['X'], [])

    def test_report_accepts_partial_study(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root/'manifest.json').write_text(json.dumps({'cases': [{'id':'V-1'}]}))
            report(root)
            result = json.loads((root/'comparison.json').read_text())
            self.assertEqual(result['summaries']['C']['completed'], 0)

    def test_runner_resumes_saved_successes_without_new_generation(self):
        from scope_study.__main__ import run
        from baseline.storage import write_json, write_text
        generated = []
        class FakeInference:
            tokenizer = Tokenizer()
            def __init__(self, config):
                pass
            def generate(self, msg, config, seed):
                generated.append(seed)
                return {'text': '{}', 'input_tokens': 1, 'output_tokens': 1,
                        'truncated': False, 'inference_seconds': 0}
        class Verifier:
            def verify(self, *args, **kwargs):
                return {'success': True, 'error_type': None, 'stdout': '', 'stderr': ''}
        config = {'max_attempts': 3, 'max_tokens': 4096, 'max_model_len': 1000000, 'seed': 1}
        evidence = {'context': {}, 'base': structure({}), 'base_content_sha256': 'same',
                    'extras': {'X': [], 'Y': [], 'availability': {}}}
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            manifest = {'config': config, 'cases': [{'id': 'V-1'}]}
            write_json(root/'manifest.json', manifest)
            frozen = root/'inputs/V-1'
            write_json(frozen/'task.json', {})
            write_text(frozen/'candidate.rs', 'fn a() {}')
            write_json(frozen/'verification.json', {'success': False, 'error_type':'verification', 'stdout':'', 'stderr':''})
            write_json(frozen/'scope-feedback.json', evidence)
            with patch('scope_study.__main__.validate', return_value=manifest), \
                 patch('scope_study.__main__.Inference', FakeInference), \
                 patch('scope_study.__main__.verifier', return_value=Verifier()), \
                 patch('scope_study.__main__.prompt', return_value=[{'role':'user','content':'repair'}]), \
                 patch('scope_study.__main__.parse_response', return_value={'nla':False}), \
                 patch('scope_study.__main__.render', return_value='fn a() {proof {assert(true);}}'):
                run(root)
                run(root)
            self.assertEqual(len(generated), 4)
            self.assertEqual(json.loads((root/'comparison.json').read_text())['summaries']['G']['solved_by_attempt']['1'], 1)


if __name__ == '__main__':
    unittest.main()
