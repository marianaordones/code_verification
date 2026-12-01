import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import z3

from auxiliary_sft.examples import formula, make_example
from auxiliary_sft.logic import Unsupported, matching, parse, smt
from auxiliary_sft import build

PARENT = {'id': 'safe-test', 'family_id': 'family-test'}
Q = '(forall ((x Int) (y Int)) (! (=> (P x) (= (f x y) (- x y))) :pattern ((f x y)) :qid test))'


class AuxiliaryTests(unittest.TestCase):
    def test_bad_smt_parse_does_not_poison_later_examples(self):
        with self.assertRaises(z3.Z3Exception):
            z3.parse_smt2_string('(assert (missing_function 1))')
        info = formula(Q, z3)
        row = make_example(info, PARENT, 0, 'instantiate', z3)
        self.assertIn('instance_smt', json.loads(row['messages'][-1]['content']))

    def test_mixed_export_preserves_repairs_and_family_split(self):
        class Tokenizer:
            def count(self, messages, generation=False): return len(messages) * 2 + int(generation)
        with tempfile.TemporaryDirectory() as tmp:
            source, output = Path(tmp) / 'source', Path(tmp) / 'output'
            source.mkdir()
            contracts = ['localized_sft/editor.py', 'localized_sft/prompt.py', 'prompts/safe-multiedit.txt',
                         'prompts/safe-internals.txt', 'repair_study/regions.py', 'repair_study/regions_v2.py',
                         'baseline/integrity.py', 'solver_needs_study/actions.py']
            inputs = {}
            for split, q in [('train', Q), ('validation', Q.replace('(- x y)', '(+ x y)'))]:
                user = '<solver_internals>' + json.dumps({'queries': [{'id': 'q', 'quantifiers': [{'quantifier_smt': q}]}]}) + '</solver_internals>'
                row = {'id': split, 'family_id': split + '-family', 'kind': 'repair_internals',
                       'messages': [{'role': 'system', 'content': 'repair'}, {'role': 'user', 'content': user},
                                    {'role': 'assistant', 'content': '{"edits":[]}'}],
                       'conversion': {'training_tokens': 6, 'prompt_tokens': 5}}
                inputs[split] = row
                (source / f'{split}.jsonl').write_text(json.dumps(row) + '\n', encoding='utf-8')
            manifest = {'response_format': 'safe-multiedit-v1', 'package': '50x3', 'counts': {},
                        'implementation': {name: build.sha(build.ROOT / name) for name in contracts},
                        'files_sha256': {f'{s}.jsonl': build.sha(source / f'{s}.jsonl') for s in inputs}}
            (source / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
            args = SimpleNamespace(source=source, output=output, tokenizer=source / 'manifest.json',
                                   limit=None, seed=42, per_repair=1, per_formula=24, aux_max_tokens=2048)
            with patch('builtins.print'):
                build.build(args, Tokenizer(), z3)
            for split in inputs:
                rows = [json.loads(line) for line in (output / f'{split}.jsonl').read_text().splitlines()]
                self.assertEqual(rows[0], inputs[split])
                self.assertEqual(len(rows), 3)
                self.assertEqual({r['family_id'] for r in rows}, {split + '-family'})

    def test_explicit_substitution_order_is_not_callback_order(self):
        info = formula(Q, z3)
        row = make_example(info, PARENT, 0, 'instantiate', z3)
        source = json.loads(row['messages'][1]['content'])
        target = json.loads(row['messages'][2]['content'])
        self.assertEqual(set(source['substitution']), {'x', 'y'})
        self.assertIn('(- ', target['instance_smt'])
        self.assertFalse(row['provenance']['callback_binding_order_used'])

    def test_matching_direct_equality_and_negative(self):
        info = formula(Q, z3)
        for i in range(3):
            row = make_example(info, PARENT, i, 'match', z3)
            answer = json.loads(row['messages'][-1]['content'])
            self.assertEqual(answer['matching_possible'], i != 2)
            self.assertEqual(set(answer['substitution']), {'x', 'y'} if i != 2 else set())

    def test_congruence_requires_equality_and_consistent_multi_pattern(self):
        pattern = [parse('(f (g x))')]
        terms = [parse('(f a)'), parse('(g b)')]
        self.assertIsNone(matching(pattern, terms, [], {'x'}))
        self.assertEqual(matching(pattern, terms, [('a', parse('(g b)'))], {'x'}), {'x': 'b'})
        self.assertIsNone(matching([parse('(f x)'), parse('(g x)')], [parse('(f a)'), parse('(g b)')], [], {'x'}))
        self.assertIsNotNone(matching([parse('(f x)'), parse('(g x)')], [parse('(f a)'), parse('(g b)')], [('a', 'b')], {'x'}))

    def test_let_scope_and_capture_restriction(self):
        info = formula('(forall ((x Int)) (let ((x (+ x 1))) (> x 0)))', z3)
        self.assertIn('(+ x 1)', info['quantifier'])
        with self.assertRaises(Unsupported):
            formula('(forall ((x Int)) (exists ((y Int)) (= x y)))', z3)

    def test_missing_types_remain_explicitly_abstract(self):
        info = formula('(forall ((x Int)) (P (f x)))', z3)
        self.assertIn('(declare-sort Aux$Type0 0)', info['declarations'])
        self.assertIn('(declare-fun f (Int) Aux$Type0)', info['declarations'])

    def test_search_exhaustion_is_not_a_negative(self):
        with self.assertRaises(Unsupported):
            matching([parse('(f x)')], [parse('(f a)')], [], {'x'}, max_states=0)

    def test_exponential_let_expansion_is_bounded(self):
        body = ['>', 'x', '0']
        for i in range(16):
            name = f'a{i}'
            body = ['let', [[name, body]], ['and', name, name]]
        with self.assertRaisesRegex(Unsupported, 'node limit'):
            formula(smt(['forall', [['x', 'Int']], body]), z3)


if __name__ == '__main__': unittest.main()
