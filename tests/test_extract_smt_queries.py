import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('extract_smt_queries', Path(__file__).resolve().parents[1] / 'scripts/extract_smt_queries.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ExtractTests(unittest.TestCase):
    def test_incremental_scopes_and_quoted_content(self):
        text = '; comment\n(declare-const |a(;)| Int)\n(push 1)\n(assert (= |a(;)| 1))\n(check-sat)\n(pop 1)\n(check-sat)\n'
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            rows = module.extract(text, 'test', out)
            catalogue = json.loads((out / 'commands.json').read_text())
            rebuilt = '\n'.join(catalogue[key]['smt'] for key in rows[1]['context_command_refs'])
            self.assertIn('(pop 1)', rebuilt)
            self.assertEqual(rows[0]['result'], None)
            self.assertEqual(list(module.commands((out / 'query-0001.smt2').read_text())), list(module.commands(rebuilt + '\n(check-sat)')))

    def test_report_alignment(self):
        with tempfile.TemporaryDirectory() as temp:
            report = {'queries': [{'file': 'query-0007.smt2', 'result': 'unknown'}]}
            rows = module.extract('(assert true)\n(check-sat)', 'test', Path(temp), report, 'query-0007.smt2')
            self.assertEqual(rows[0]['result'], 'unknown')
            rows = module.extract('(check-sat)\n(check-sat)', 'test', Path(temp), report, 'query-0007.smt2')
            self.assertTrue(all(row['result'] is None for row in rows))


if __name__ == '__main__':
    unittest.main()
