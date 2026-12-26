import unittest

from scripts.recover_sonnet46_syntax import classify


class SyntaxRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.integrity = {'status': 'checker_error', 'returncode': 101, 'timed_out': False,
                          'stderr': 'panicked: Result::unwrap() LexError', 'valid': False}
        self.verification = {'success': False, 'returncode': 1, 'timed_out': False,
                             'error_type': 'syntax', 'stderr': 'error: unknown start of token'}

    def test_syntax_is_invalid_not_infrastructure(self):
        fixed = classify(self.integrity, self.verification)
        self.assertEqual(fixed['status'], 'unparseable')
        self.assertFalse(fixed['valid'])
        self.assertEqual(self.integrity['status'], 'checker_error')

    def test_success_not_reclassified(self):
        with self.assertRaises(ValueError):
            classify(self.integrity, {**self.verification, 'success': True})

    def test_timeout_not_reclassified(self):
        with self.assertRaises(ValueError):
            classify(self.integrity, {**self.verification, 'timed_out': True})

    def test_unknown_checker_panic_not_reclassified(self):
        with self.assertRaises(ValueError):
            classify({**self.integrity, 'stderr': 'unrelated panic'}, self.verification)
