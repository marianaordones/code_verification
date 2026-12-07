import importlib.util
from pathlib import Path
import tempfile
import unittest
import json

spec = importlib.util.spec_from_file_location('reclassify', Path(__file__).parents[1] / 'scripts/reclassify_saved_outcomes.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ReclassificationTests(unittest.TestCase):
    def test_shared_generation_offset_does_not_duplicate_repairs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'manifest.json').write_text(json.dumps({'benchmark': 'verusbench'}))
            folder = root / 'without_internals/example'
            (folder / 'repair_01').mkdir(parents=True)
            value = {'repair': 1, 'overall_proposal': 2, 'success': True}
            (folder / 'task.json').write_text(json.dumps({'attempts': [value]}))
            (folder / 'repair_01/result.json').write_text(json.dumps({'success': True}))
            rows, _ = module.study(root, 'example', [], 3)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['proposal'], 2)

    def test_rejection_overrides_stale_verification(self):
        self.assertEqual(module.classify({'error_type': 'verification', 'edit_error': 'Unknown law ID', 'unchanged': True})[0], 'response_or_edit_rejected')
        self.assertEqual(module.classify({'error_type': 'compilation', 'edit_error': 'No effective proof/solver-setting change'})[0], 'no_effect')
        self.assertEqual(module.classify({'error': 'integrity_unparseable', 'unchanged': True})[0], 'response_or_edit_rejected')

    def test_settings_only_success_is_not_discarded(self):
        self.assertEqual(module.classify({'success': True, 'accepted': True, 'unchanged': True})[0], 'success')
        self.assertEqual(module.classify({'error_type': 'context_budget', 'unchanged': True})[0], 'infrastructure_or_context')
        self.assertEqual(module.classify({})[0], 'indeterminate')

    def test_saved_task_and_individual_result_not_double_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'manifest.json').write_text(json.dumps({'benchmark': 'solver-needs', 'tasks': [{'id': 'V-1', 'category': 'NLA', 'status': 'eligible'}]}))
            folder = root / 'with_internals/V-1'
            (folder / 'proposal_01').mkdir(parents=True)
            value = {'proposal': 1, 'accepted': False, 'category': 'json_error', 'error': 'bad json'}
            (folder / 'task.json').write_text(json.dumps({'attempts': [value]}))
            (folder / 'proposal_01/result.json').write_text(json.dumps(value))
            (folder / 'proposal_02').mkdir()
            (folder / 'proposal_02/result.json').write_text(json.dumps({'success': True}))
            rows, coverage = module.study(root, 'example', [], 3)
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]['category'], 'response_or_edit_rejected')
            self.assertEqual(rows[1]['category'], 'success')
            self.assertEqual(coverage['with_internals']['expected'], 1)


if __name__ == '__main__':
    unittest.main()
