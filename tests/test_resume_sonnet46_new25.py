from pathlib import Path
import json
import tempfile
import unittest

from baseline.storage import read_json, write_json
from scripts.resume_sonnet46_new25 import archive, validate_quota_failure


class QuotaTests(unittest.TestCase):
    def fixture(self, root, tokens=0, error='usage_limit_reached'):
        folder = Path(root) / 'shared/case/attempt_01'
        write_json(folder / 'request.json', {'messages': ['unchanged']})
        write_json(folder / 'claude-call.json', {'state': 'completed', 'returncode': 1})
        write_json(folder / 'claude-stdout.jsonl', {'type': 'result', 'is_error': True,
            'api_error_status': 429, 'api_error': error, 'modelUsage': {},
            'usage': {'input_tokens': 0, 'output_tokens': tokens,
                      'cache_creation_input_tokens': 0, 'cache_read_input_tokens': 0}})
        # A stream requires one JSON object per line.
        p = folder / 'claude-stdout.jsonl'
        p.write_text(json.dumps(read_json(p)) + '\n')
        return folder

    def test_archive_preserves_request_and_raw_response(self):
        with tempfile.TemporaryDirectory() as root:
            folder = self.fixture(root)
            before = (folder / 'request.json').read_bytes()
            raw = (folder / 'claude-stdout.jsonl').read_bytes()
            target = archive(root, folder)
            self.assertEqual((folder / 'request.json').read_bytes(), before)
            self.assertEqual((target / 'claude-stdout.jsonl').read_bytes(), raw)
            self.assertFalse((folder / 'claude-call.json').exists())

    def test_nonzero_usage_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                validate_quota_failure(self.fixture(root, tokens=100))

    def test_other_errors_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaises(ValueError):
                validate_quota_failure(self.fixture(root, error='overloaded'))

    def test_saved_response_blocks_release(self):
        with tempfile.TemporaryDirectory() as root:
            folder = self.fixture(root)
            write_json(folder / 'response.json', {'text': 'proof'})
            with self.assertRaises(ValueError):
                validate_quota_failure(folder)
