import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from baseline.storage import read_json, write_json, write_text
from wrong_internals_remaining import study


class RemainingTests(unittest.TestCase):
    def test_selection_is_exact_disjoint_complement(self):
        first = set(read_json(study.ROOT / 'configs/solver-needs-tasks100.json')['ids'])
        remaining = read_json(study.ROOT / 'configs/solver-needs-tasks-remaining362.json')['ids']
        self.assertEqual(len(set(remaining)), 362)
        self.assertFalse(first.intersection(remaining))

    def test_reporting_uses_remaining_historical_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_json(root / 'comparison.json', {'historical_enriched_first100_solved': 33})
            write_text(root / 'comparison.md', 'Historical correct-internals result: 33/100')
            with patch.object(study.study, 'report'):
                study.report(root, root)
            data = read_json(root / 'comparison.json')
            self.assertNotIn('historical_enriched_first100_solved', data)
            self.assertEqual(data['historical_enriched_remaining362_solved'], 98)
            self.assertIn('98/362', (root / 'comparison.md').read_text())


if __name__ == '__main__': unittest.main()
