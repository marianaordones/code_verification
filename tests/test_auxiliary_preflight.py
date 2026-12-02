import json
from pathlib import Path
import tempfile
import unittest

from auxiliary_sft.preflight import lf_sha, relative_file, sha, validate


class PreflightTests(unittest.TestCase):
    def fixture(self, temp):
        root, data = Path(temp) / 'repo', Path(temp) / 'data'
        (root / 'auxiliary_sft').mkdir(parents=True)
        data.mkdir()
        code = root / 'auxiliary_sft/build.py'
        code.write_bytes(b'print("ok")\r\n')
        for split in ('train', 'validation'):
            rows = []
            for kind in ('repair', 'instantiate', 'match'):
                target = {'edits': [{'site_id': 'R1', 'replacement': 'assert(true);'}]} if kind == 'repair' else \
                    {'instance_smt': '(P a)'} if kind == 'instantiate' else {'matching_possible': True, 'substitution': {'x': 'a'}}
                rows.append({'id': split + kind, 'family_id': split, 'kind': kind if kind == 'repair' else 'aux_' + kind,
                    'messages': [{'role': 'system', 'content': 'task'}, {'role': 'user', 'content': 'input'},
                                 {'role': 'assistant', 'content': json.dumps(target)}],
                    'conversion': {'training_tokens': 12, 'prompt_tokens': 10},
                    'token_counts': {'full': 12, 'prompt': 10}, 'provenance': {'formula_sha256': split}})
            (data / f'{split}.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows), encoding='utf-8')
        manifest = {'dataset_type': 'safe-multiedit-plus-smt-aux-v1', 'response_format': 'safe-multiedit-v1',
                    'generation': {'limit_per_split': None},
                    'implementation': {'auxiliary_sft\\build.py': sha(code)},
                    'implementation_lf_sha256': {'auxiliary_sft/build.py': lf_sha(code)},
                    'files_sha256': {f'{s}.jsonl': sha(data / f'{s}.jsonl') for s in ('train', 'validation')},
                    'counts': {s: {'repair': 1, 'instantiate': 1, 'match': 1} for s in ('train', 'validation')}}
        (data / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
        return root, data, manifest

    def test_windows_manifest_paths_are_portable(self):
        with tempfile.TemporaryDirectory() as temp:
            root, data, _ = self.fixture(temp)
            self.assertEqual(relative_file(root, 'auxiliary_sft\\build.py'), root / 'auxiliary_sft/build.py')
            report = validate(data, root)
            self.assertTrue(report['implementation_hashes_valid'])
            self.assertEqual(report['counts']['train']['repair'], 1)

    def test_only_code_line_endings_may_differ(self):
        with tempfile.TemporaryDirectory() as temp:
            root, data, _ = self.fixture(temp)
            code = root / 'auxiliary_sft/build.py'
            code.write_bytes(b'print("ok")\n')
            report = validate(data, root)
            self.assertEqual(report['code_files_equivalent_after_crlf_normalization'], ['auxiliary_sft/build.py'])
            code.write_bytes(b'print("changed")\n')
            with self.assertRaisesRegex(ValueError, 'Implementation SHA256 mismatch'):
                validate(data, root)

    def test_data_hash_mismatch_is_not_relaxed(self):
        with tempfile.TemporaryDirectory() as temp:
            root, data, _ = self.fixture(temp)
            with (data / 'train.jsonl').open('a') as stream: stream.write('\n')
            with self.assertRaisesRegex(ValueError, 'Data SHA256 mismatch'):
                validate(data, root)

    def test_missing_files_are_reported_together(self):
        with tempfile.TemporaryDirectory() as temp:
            root, data, _ = self.fixture(temp)
            (root / 'auxiliary_sft/build.py').unlink()
            (data / 'train.jsonl').unlink()
            with self.assertRaises(ValueError) as result: validate(data, root)
            self.assertIn('Missing data file', str(result.exception))
            self.assertIn('Missing implementation file', str(result.exception))

    def test_traversal_absolute_and_drive_paths_rejected(self):
        for name in ('../outside', '/etc/passwd', 'C:\\outside', 'safe/../../outside'):
            with self.assertRaises(ValueError): relative_file(Path.cwd(), name)

    def test_family_leakage_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root, data, m = self.fixture(temp)
            path = data / 'validation.jsonl'
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            for r in rows: r['family_id'] = 'train'
            path.write_text(''.join(json.dumps(r) + '\n' for r in rows))
            m['files_sha256']['validation.jsonl'] = sha(path)
            (data / 'manifest.json').write_text(json.dumps(m))
            with self.assertRaisesRegex(ValueError, 'Family leakage'): validate(data, root)


if __name__ == '__main__': unittest.main()
