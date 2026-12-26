import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from baseline.storage import read_json, write_json
from scripts import run_sonnet46_remaining50_120s as batch


class ComplementTests(unittest.TestCase):
    def test_exact_150_coverage_without_overlap(self):
        old = set(read_json(batch.study.SELECTION)['ids']) | set(batch.PREVIOUS25) | set(batch.FINAL25)
        tasks = batch.selected_tasks()
        self.assertEqual(len(tasks), 50)
        self.assertEqual(len(old), 100)
        self.assertFalse(old.intersection(batch.IDS))
        self.assertEqual(len(old | set(batch.IDS)), 150)
        self.assertEqual(batch.LIMITS['seconds_per_proposal'], 120)
        self.assertEqual(batch.LIMITS['output_tokens_per_request'], 8192)

    def test_original_assume_is_not_silently_removed(self):
        from baseline.integrity import lexical_check
        task = next(t for t in batch.selected_tasks() if t['id'] == 'misc_havoc_inline_post')
        original = Path(task['file']).read_text(encoding='utf-8')
        valid, reason = lexical_check(original, original)
        self.assertFalse(valid)
        self.assertTrue(reason.startswith('Forbidden trusted/bypass construct:'))

    def test_ineligible_is_not_model_failure_or_pending(self):
        with tempfile.TemporaryDirectory() as work, patch.object(batch, 'IDS', ['excluded', 'normal']):
            root = Path(work)
            write_json(root / 'inputs/excluded/ready.json',
                       {'eligible': False, 'exclusion_reason': 'Forbidden trusted/bypass construct: assume'})
            write_json(root / 'inputs/normal/ready.json', {'eligible': True})
            write_json(root / 'shared/normal/task.json', {'success': True, 'initially_verified': False})
            with contextlib.redirect_stdout(io.StringIO()):
                batch.summary(root)
            report = read_json(root / 'pilot-summary.json')
            self.assertTrue(report['complete'])
            self.assertEqual(report['ineligible'], 1)
            self.assertEqual(report['eligible'], 1)
            self.assertEqual(report['repair_candidates_so_far'], 0)
            self.assertEqual(report['totals']['with_internals']['solved_including_shared'], 1)
