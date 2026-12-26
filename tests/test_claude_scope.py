import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from baseline.storage import digest, read_json, write_json, write_text
from claude_scope import __main__ as runner
from claude_scope.evidence import ListBudget, scope_blocks, tokens, base_packet, complement_packet, rank
from scope_study.packets import structure, dump


class Tokenizer:
    def encode(self, text, **kwargs):
        return list(text.encode())

    def apply_chat_template(self, messages, **kwargs):
        return list(dump(messages).encode())


def evidence_fixture():
    common = structure({'internals': {'queries': []}, 'complement': None})
    return {'common': common, 'common_sha256': digest(dump(common).encode()),
            'scope': {'X': [], 'Y': [], 'omissions': {}}, 'scope_collection': [], 'actual_tokens': {}}


class PacketTests(unittest.TestCase):
    def test_original_fallback_quantifiers_keep_source_priority(self):
        self.assertEqual(rank('(forall ((x Int)) (! (p x) :qid user_original__p_1))', {}), (0, 'candidate_annotation'))
        self.assertEqual(rank('(forall ((x Int)) (! (p x) :qid internal_original!p.?_definition))', {}), (1, 'candidate_definition'))

    def test_final_budget_is_exact(self):
        budget = ListBudget(Tokenizer(), 70)
        for i in range(20):
            budget.add({'id': i, 'text': 'hello'})
        rows = budget.finish()
        self.assertLessEqual(tokens(Tokenizer(), rows), 70)
        self.assertGreater(budget.omitted['budget'], 0)

    def test_shared_prompt_bytes_are_identical(self):
        evidence = evidence_fixture()
        evidence['scope']['X'] = [{'profile': 1}]
        args = ('fn main() {}', 'fn main() {}', {'stdout': '', 'stderr': 'failed'}, {'valid': True}, evidence, [])
        c, g = (runner.messages(*args, arm) for arm in runner.ARMS)
        self.assertEqual(c[0], g[0])
        prefix, suffix = g[1]['content'].split('<scope_internals>\n')
        suffix = suffix.split('\n</scope_internals>\n')[1]
        self.assertEqual(c[1]['content'], prefix + suffix)

    def test_fit_never_removes_common_evidence(self):
        with tempfile.TemporaryDirectory() as work:
            evidence = evidence_fixture()
            evidence['scope']['X'] = [{'large': 'x' * 30000}]
            config = runner.configuration()
            fitted = runner.fit_evidence(Path(work), 'fn main() {}', 'fn main() {}',
                {'stdout': '', 'stderr': ''}, {}, evidence, [], Tokenizer(), config)
            self.assertEqual(evidence['common'], fitted['common'])
            self.assertEqual(fitted['scope']['X'], [])
            self.assertEqual(fitted['fit_omissions']['X'], 1)

    def test_connected_graph_and_proof_prerequisites(self):
        formula = '(forall ((x Int)) (! (p x) :qid user_candidate))'
        base = {'queries': [{'namespace': 'base:q1', 'query_sha256': 'query',
            'quantifiers': [{'id': 'Q1', 'formula_sha256': digest(formula.encode())}]}]}
        exports = [{'query': {'namespace': 'scope:q1', 'query_sha256': 'query'}, 'data': {
            'quantifiers': [{'id': 'q0', 'formula': formula}],
            'profiles': [{'quantifier': 'q0', 'total_cost': 2, 'pattern': 'pat0'}],
            'instances': [{'id': 'i0', 'quantifier': 'q0'}], 'behaviours': [],
            'nodes': [{'id': 'n0', 'reference': 'i0'}, {'id': 'n1', 'reference': 't0'}],
            'edges': [{'from': 'n1', 'to': 'n0', 'kind': 'dependency'}],
            'proofs': [{'id': 'p0', 'rule': 'PR_HYPOTHESIS', 'result': '(p x)', 'frame': 'f0', 'prerequisites': []},
                       {'id': 'p1', 'rule': 'PR_MP', 'result': '(q x)', 'frame': 'f0', 'prerequisites': ['p0']},
                       {'id': 'bad', 'rule': 'PR_MP', 'prerequisites': ['missing']}]}}]
        packet = scope_blocks(exports, base, {}, Tokenizer(), runner.configuration())
        self.assertEqual(packet['X'][0]['base_formula_groups'], ['base:q1/Q1'])
        for bundle in packet['X']:
            nodes = {n['id'] for n in bundle['nodes']}
            self.assertTrue(all(e['from'] in nodes and e['to'] in nodes for e in bundle['edges']))
        self.assertFalse(any(b['root'] == 'bad' for b in packet['Y']))
        for bundle in packet['Y']:
            steps = {p['id'] for p in bundle['steps']}
            self.assertTrue(all(set(p['prerequisites']) <= steps for p in bundle['steps']))

    def test_base_and_complement_caps_and_absence_semantics(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            formula = '(forall ((x Int)) (! (p x) :qid user_candidate_observed))'
            unobserved = '(forall ((x Int)) (! (q x) :qid user_candidate_unobserved))'
            query = {'id': 'q1', 'file': 'q1.smt2', 'result': 'unknown'}
            write_text(root / 'solver/q1.smt2', '(check-sat)')
            write_json(root / 'base/q1/process.json', {'returncode': 0, 'timed_out': False})
            write_json(root / 'base/q1/report.json', {'status': 'completed', 'result': 'unknown',
                'callback_errors': 0, 'statistics': {'rlimit-count': 8},
                'instantiations_by_exact_formula': {digest(formula.encode()): 1},
                'instantiations_by_outer_qid': {'user_candidate_observed': 1}})
            write_text(root / 'base/q1/instantiations.jsonl', json.dumps({'quantifier_smt': formula,
                'binding_terms_callback_order': ['0'], 'clause_literals_smt': ['(p 0)']}) + '\n')
            q = {'qid': 'user_candidate_unobserved', 'quantifier_smt': unobserved,
                 'formula_sha256': digest(unobserved.encode())}
            write_json(root / 'base/q1/input-quantifiers.json', {'ast_node_limit_hit': False,
                'quantifiers_not_saved': 0, 'quantifiers_found': 1, 'quantifiers': [q],
                'matching': [{'formula_sha256': q['formula_sha256'], 'terms_by_same_root_symbol': []}]})
            cfg = runner.configuration()
            base, available, _ = base_packet(root, [query], {}, Tokenizer(), cfg)
            comp, _ = complement_packet(root, base, available, {}, Tokenizer(), cfg)
            self.assertEqual(base['queries'][0]['statistics']['rlimit count'], 8)
            self.assertEqual(len(base['queries'][0]['quantifiers']), 1)
            self.assertEqual(comp['quantifiers_without_observed_events'][0]['observation_status'], 'no_event_observed')
            self.assertLessEqual(tokens(Tokenizer(), base), cfg['internals_token_budget'])
            self.assertLessEqual(tokens(Tokenizer(), comp), cfg['complement_token_budget'])


class RunnerTests(unittest.TestCase):
    def test_rejected_proposals_keep_state_evidence_and_actual_error_feedback(self):
        class Inference:
            tokenizer = Tokenizer()
            calls = 0
            def generate_at(self, prompt, cfg, folder):
                self.calls += 1
                return {'text': 'This is invalid Rust.', 'inference_seconds': 1, 'resource_exhausted': False}
        class Verifier:
            def verify(self, path):
                return {'success': False, 'error_type': 'compilation', 'stdout': '', 'stderr': 'actual rejected error'}
        class Guard:
            def validate(self, original, proposed):
                return {'valid': False, 'status': 'unparseable', 'reason': 'actual parse error'}
        with tempfile.TemporaryDirectory() as work:
            root, case = Path(work), {'id': 'case', 'candidate_sha256': 'frozen', 'origin_kind': 'shared_first'}
            folder = root / 'inputs/case'
            write_text(folder / 'original.rs', 'fn main() {}')
            write_text(folder / 'candidate.rs', 'fn main() {}')
            write_json(folder / 'verification.json', {'stdout': '', 'stderr': 'retained failure'})
            write_json(folder / 'integrity.json', {'valid': True})
            write_json(folder / 'exposed-evidence.json', evidence_fixture())
            inference = Inference()
            with patch.object(runner, 'build', side_effect=AssertionError('Must reuse retained evidence')):
                runner.run_arm(root, case, 'C', runner.configuration(), inference, Verifier(), Guard(), 'unused')
            self.assertEqual(inference.calls, 2)
            request = read_json(root / 'C/case/attempt_03/request.json')
            self.assertEqual(request['candidate_sha256'], digest(b'fn main() {}'))
            self.assertIn('actual rejected error', request['messages'][1]['content'])
            self.assertTrue((root / 'C/case/attempt_02/next-evidence/retained-state-reuse.json').exists())

    def test_saved_success_is_reused_without_new_calls(self):
        class Inference:
            tokenizer = Tokenizer()
            calls = 0
            def generate_at(self, prompt, cfg, folder):
                self.calls += 1
                return {'text': 'fn main() { assert(true); }', 'inference_seconds': 1,
                        'resource_exhausted': False, 'output_tokens': 10}
        class Verifier:
            def verify(self, path):
                return {'success': True, 'error_type': None, 'stdout': 'verified', 'stderr': ''}
        class Guard:
            def validate(self, original, proposed):
                return {'valid': True, 'status': 'valid'}
        with tempfile.TemporaryDirectory() as work:
            root, case = Path(work), {'id': 'case', 'candidate_sha256': 'frozen', 'origin_kind': 'shared_first'}
            folder = root / 'inputs/case'
            write_text(folder / 'original.rs', 'fn main() {}')
            write_text(folder / 'candidate.rs', 'fn main() {}')
            write_json(folder / 'verification.json', {'stdout': '', 'stderr': 'failed'})
            write_json(folder / 'integrity.json', {'valid': True})
            write_json(folder / 'exposed-evidence.json', evidence_fixture())
            inference = Inference()
            for _ in range(2):
                runner.run_arm(root, case, 'C', runner.configuration(), inference, Verifier(), Guard(), 'unused')
            self.assertEqual(inference.calls, 1)
            self.assertTrue(read_json(root / 'C/case/task.json')['success'])

    def test_native_selection_is_30_with_eight_fallbacks(self):
        # This fixture reproduces the approved pair counts without native tools.
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            rows, inventory = [], []
            for i in range(150):
                task = 'task' + str(i)
                state = ('success', 'success') if i < 119 else ('failed', 'failed') if i < 142 else ('success', 'failed') if i < 147 else ('failed', 'success') if i < 149 else ('ineligible', 'ineligible')
                rows.append({'id': task, 'source': str(root), 'with_internals': state[0], 'without_internals': state[1]})
                original = 'fn main() {}'
                inventory.append({'id': task, 'sha256': digest(original.encode())})
                if 119 <= i < 149:
                    for kind in ('inputs', 'shared'):
                        folder = root / kind / task
                        if kind == 'shared':
                            folder /= 'attempt_01'
                        write_text(folder / ('original.rs' if kind == 'inputs' else 'candidate.rs'), original)
                        suitable = kind == 'inputs' or i < 141
                        write_json(folder / 'verification.json', {'success': False, 'error_type': 'verification' if suitable else 'syntax'})
                        write_json(folder / 'integrity.json', {'valid': suitable})
                        write_json(folder / 'solver/report.json', {'queries': [{'result': 'unknown'}] if suitable else []})
            write_json(root / 'overview.json', {'complete': True, 'rows': rows})
            with patch.object(runner, 'load_tasks', return_value=inventory):
                selected = runner.selection(root / 'overview.json')
            self.assertEqual(len(selected), 30)
            self.assertEqual(sum(c['origin_kind'] == 'saved_original_fallback' for c in selected), 8)


if __name__ == '__main__':
    unittest.main()
