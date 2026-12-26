import unittest

from scripts import run_sonnet46_final25_120s as batch
from baseline.storage import read_json


class FinalBatchTests(unittest.TestCase):
    def test_exact_100_unique_coverage(self):
        tasks = batch.selected_tasks()
        old = set(read_json(batch.study.SELECTION)['ids']) | set(batch.PREVIOUS25)
        self.assertEqual(len(tasks), 25)
        self.assertFalse(old.intersection(batch.IDS))
        self.assertEqual(len(old | set(batch.IDS)), 100)
        self.assertEqual(sum(t['category'] == 'Diffy' for t in tasks), 5)
        self.assertEqual(sum(t['category'] == 'MBPP' for t in tasks), 18)
        self.assertEqual(sum(t['category'] == 'Misc' for t in tasks), 2)
        self.assertEqual(batch.LIMITS['seconds_per_proposal'], 120)

    def test_syntax_label_adapter_preserves_rejection_and_diagnostic(self):
        class Fake:
            def verify(self, path):
                return {'success': False, 'error_type': 'syntax', 'stderr': 'unknown start of token'}
        result = batch.SyntaxLabelAdapter(Fake()).verify('unused')
        self.assertEqual(result['error_type'], 'compilation')
        self.assertEqual(result['original_error_type'], 'syntax')
        self.assertFalse(result['success'])
        self.assertEqual(result['stderr'], 'unknown start of token')

    def test_verification_failure_not_changed(self):
        class Fake:
            def verify(self, path):
                return {'success': False, 'error_type': 'verification'}
        self.assertEqual(batch.SyntaxLabelAdapter(Fake()).verify('unused'),
                         {'success': False, 'error_type': 'verification'})
