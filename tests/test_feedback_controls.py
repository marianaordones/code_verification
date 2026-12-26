from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from baseline.storage import digest, read_json, write_json, write_text
from feedback_controls import study
from tests.test_shuffled_internals import sample_case


class FeedbackControlTests(unittest.TestCase):
    def test_all_arms_have_identical_instructions_outside_feedback(self):
        import re
        case = sample_case()
        arguments = (case, case['code'], case['verification'], study.EMPTY, [], {})
        packet = {'base': {'queries': [{'id': 'q', 'quantifiers': []}]},
                  'complement': {'terms': ['a']}}
        plain = study.messages(*arguments)
        prompts = [study.messages(*arguments, packet=packet),
                   study.messages(*arguments, prose='A quiet afternoon in the village.')]
        for prompt in prompts:
            self.assertEqual(prompt[0], plain[0])
            user = prompt[1]['content']
            for tag in ('solver_internals', 'complementary_internals', 'additional_context'):
                user = re.sub(r'<' + tag + r'>.*?</' + tag + r'>\n', '', user, flags=re.S)
            self.assertEqual(user, plain[1]['content'])

    def test_literary_body_excludes_header_and_footer(self):
        text = 'license\nIt is a truth universally acknowledged, a story.\n*** END OF THE PROJECT GUTENBERG EBOOK X\nlicense'
        self.assertEqual(study.literary_body(text), 'It is a truth universally acknowledged, a story.')
        with self.assertRaises(ValueError): study.literary_body('unexpected book')

    def test_prose_and_solver_blocks_are_separate(self):
        case = sample_case()
        prompt = study.messages(case, case['code'], case['verification'], study.EMPTY, [], {}, prose='A quiet walk through a village.')
        self.assertIn('<additional_context>', prompt[1]['content'])
        self.assertNotIn('<solver_internals>', prompt[1]['content'])
        self.assertNotIn('RIGHT_TASK', str(prompt))
        self.assertEqual(prompt[0]['content'], case['system'])
        with self.assertRaises(ValueError):
            study.messages(case, case['code'], case['verification'], study.EMPTY, [], {}, packet={}, prose='text')

    def test_complete_wrong_packet_preserves_historical_prompt(self):
        case = sample_case()
        packet = {'base': {'queries': [{'id': 'q'}]}, 'complement': {'terms': ['x']}}
        expected = study.old.messages(case, packet, case['code'], case['verification'], study.EMPTY, [], {})
        actual = study.messages(case, case['code'], case['verification'], study.EMPTY, [], {}, packet=packet)
        self.assertEqual(actual, expected)

    def test_matching_counts_complete_prompt_and_handles_unavailable(self):
        class Tokenizer:
            def count(self, turns, generation=False): return sum(len(t['content']) for t in turns)
        class Encoding:
            offsets = [(i, i + 1) for i in range(30000)]
        case = sample_case()
        case['initial_context'] = {}
        packet = {'base': {'queries': [{'id': 'example', 'statistics': {'conflicts': 20}}]}, 'complement': {'terms': ['x']}}
        text, measured = study.match_prose(case, packet, 'a' * 30000, Encoding(), Tokenizer(), 42)
        self.assertTrue(text)
        self.assertLessEqual(abs(measured['difference_tokens']), 8)
        self.assertEqual(study.match_prose(case, packet, 'a' * 30000, Encoding(), Tokenizer(), 42), (text, measured))
        empty, measured = study.match_prose(case, None, '', None, Tokenizer(), 42)
        self.assertEqual(empty, '')
        self.assertEqual(measured['additional_tokens'], 0)

    def test_three_arms_resume_seed_and_capture_policy(self):
        captures, generated, refreshed = [], [], []
        packet = {'base': {'queries': [{'marker': 'INITIAL_OWN'}]}, 'complement': {'marker': 'OWN_EXTRA'}}
        donor = {'base': {'queries': [{'marker': 'DONOR'}]}, 'complement': {'marker': 'DONOR_EXTRA'}}
        class Model:
            class Tokenizer:
                def apply_chat_template(self, *args, **kwargs): return [1, 2]
            tokenizer = Tokenizer()
            def __init__(self, config): pass
            def generate(self, prompt, config, seed):
                generated.append((prompt, seed))
                text = 'not JSON' if seed == 20261206 else '{"mechanism":"INST-forall","statements":"assert(true);","law":null,"nla":false}'
                return {'text': text, 'input_tokens': 2, 'output_tokens': 5, 'inference_seconds': 0.1, 'truncated': False}
        class Checker:
            def __init__(self, *args): pass
            def verify(self, path, nla=False, capture=True):
                captures.append(capture)
                success = 'assert(true);' in path.read_text()
                return {'success': success, 'error_type': None if success else 'verification', 'stdout': '', 'stderr': '', 'seconds': 0.1}
        def refresh(*args):
            refreshed.append(True)
            return {'base': {'queries': [{'marker': 'REFRESHED_OWN'}]}, 'complement': None}, {}
        with tempfile.TemporaryDirectory() as tmp:
            inputs, output = Path(tmp) / 'inputs', Path(tmp) / 'output'
            case = sample_case()
            case['initial_context'] = {}
            case['recipient_initial_packet_available'] = True
            write_json(inputs / 'cases/V-1.json', case)
            write_json(inputs / 'packets/V-1.json', packet)
            write_json(inputs / 'packets/V-2.json', donor)
            write_text(inputs / 'prose/V-1.txt', 'An afternoon in a quiet village.')
            for name in ('verus', 'z3'): write_text(Path(tmp) / name, name)
            plan = {'ids': ['V-1'], 'config': {'seed': 20261205, 'max_tokens': 4096, 'max_model_len': 61440, 'verification_timeout': 120},
                    'tools': {n: {'sha256': digest(n.encode())} for n in ('verus', 'z3')},
                    'mapping': {'V-1': {'donor_id': 'V-2'}}, 'generation_seed': 20261205,
                    'correct_initial_available': 1, 'scope': 'test', 'policies': {}}
            write_json(inputs / 'manifest.json', plan)
            with patch.object(study, 'validate', return_value=plan), patch.object(study, 'implementation', return_value={}), \
                 patch.object(study, 'StudyVerifier', Checker), patch.object(study, 'refresh', side_effect=refresh), \
                 patch.object(study, 'source_context', return_value={}), patch('baseline.inference.LocalVLLM', Model), \
                 patch('solver_needs_study.download.source'), \
                 patch.dict('os.environ', {n.upper() + '_BIN': str(Path(tmp) / n) for n in ('verus', 'z3')}):
                for arm in study.ARMS:
                    study.run(inputs, output, arm)
                    study.run(inputs, output, arm)
            self.assertEqual([s for _, s in generated], [20261206, 20261207] * 3)
            self.assertEqual(captures, [True, True, False, False, False, False])
            self.assertEqual(len(refreshed), 1)
            self.assertIn('INITIAL_OWN', str(generated[0][0]))
            self.assertIn('REFRESHED_OWN', str(generated[1][0]))
            self.assertIn('DONOR', str(generated[2][0]))
            self.assertNotIn('OWN', str(generated[2][0]))
            self.assertIn('quiet village', str(generated[4][0]))
            self.assertNotIn('solver_internals>', str(generated[4][0]))
            study.report(inputs, output)
            data = read_json(output / 'comparison.json')
            for arm in study.ARMS:
                self.assertEqual(data['summaries'][arm]['through_proposal'], {'1': 0, '2': 1, '3': 1})


if __name__ == '__main__': unittest.main()
