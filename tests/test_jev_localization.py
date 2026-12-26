import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import jev_localization.__main__ as app
import io
import urllib.error
from jev_localization.__main__ import normalize, sanitize, request


class LocalizationTests(unittest.TestCase):
    def test_long_context_header_and_error_detail(self):
        def reject(req, timeout):
            self.assertEqual(req.get_header('Typesafe-danger-zone-long-context'), 'true')
            raise urllib.error.HTTPError(req.full_url, 400, 'Bad Request', {},
                io.BytesIO(b'{"error":"request too long; secret-test-key"}'))
        with patch.dict(app.os.environ, {'TYPESAFE_API_KEY': 'secret-test-key'}):
            with patch.object(app.urllib.request, 'urlopen', reject):
                with self.assertRaisesRegex(RuntimeError, 'HTTP 400.*request too long') as raised:
                    app.call({'state': 'test'})
        self.assertNotIn('secret-test-key', str(raised.exception))

    def test_paired_transport_and_resume(self):
        with TemporaryDirectory() as folder:
            data, output = Path(folder) / 'data', Path(folder) / 'output'
            payload = {'state': {'program': '1: fn main() {}', 'diagnostics': []},
                       'positions': {'L1': 'Before 1', 'L2': 'EOF'}, 'internals': {'base': {'queries': []}}}
            app.write(data / 'inputs/T.json', payload)
            app.write(data / 'manifest.json', {'records': [{'id': 'T', 'sha256': app.sha(payload)}]})
            calls = []
            def fake(body):
                calls.append(body)
                return {'model': 'test-1', 'answers': {'location': {'probabilities': {'L1': .9, 'L2': .1}}}}
            with patch.object(app, 'call', fake):
                app.run(data, output, 'test-1', 1, True)
                app.run(data, output, 'test-1', 1, True)
            self.assertEqual(len(calls), 2)
            states = [b['state'] for b in calls]
            self.assertEqual(sum('solver_internals' in s for s in states), 1)
            self.assertEqual(states[0]['program'], states[1]['program'])
            self.assertEqual(states[0]['diagnostics'], states[1]['diagnostics'])

    def test_uniform_comment_and_blank_removal(self):
        a = 'proof fn f() {\n  // note\n\n  assert(true); /* x /* nested */ y */\n}\n'
        b = 'proof fn f() {\nassert(true);\n}\n'
        self.assertEqual(normalize(a), normalize(b))

    def test_strings_are_preserved(self):
        self.assertIn('"http://x  y"', normalize('let x = "http://x  y"; // comment\n'))
        self.assertIn('r#"/* literal */"#', normalize('let x = r#"/* literal */"#;'))

    def test_reference_metadata_is_not_in_request(self):
        packet = sanitize({'file': '/mnt/private.rs', 'query_sha256': 'abc',
                           'quantifier_smt': '(forall ((x Int)) (! (> x 0) :qid |source.rs:40|))'})
        self.assertNotIn('file', packet)
        self.assertNotIn('query_sha256', packet)
        self.assertNotIn('source.rs', packet['quantifier_smt'])
        body = request({'program': '1: fn main() {}'}, {'L1': 'Before line 1'}, 'test')
        self.assertEqual(set(body), {'model', 'state', 'questions'})


if __name__ == '__main__': unittest.main()
