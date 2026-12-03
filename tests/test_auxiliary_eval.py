import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

from auxiliary_eval import study


class AuxiliaryEvalTests(TestCase):
    def test_edits_only_preserves_settings_and_explicit_nla_is_available(self):
        settings = {'nla': True, 'law': None}
        with patch.object(study, 'ORIGINAL_APPLY', side_effect=lambda c, t, *args: json.loads(t)):
            value = study.apply_action('code', '{"edits":[]}', [], settings, {})
            self.assertEqual(value, {'edits': [], **settings})
            value = study.apply_action('code', '{"edits":[],"nla":false,"law":null}', [], settings, {})
            self.assertFalse(value['nla'])

    def test_prompt_keeps_trained_schema_and_explains_optional_settings(self):
        fake = [{'role': 'system', 'content': study.actions.GUIDE}]
        with patch.object(study, 'ORIGINAL_MESSAGES', return_value=fake):
            text = study.extended_messages()[0]['content']
        self.assertIn('edits-only', text)
        self.assertIn('smt.arith.nl=true', text)
        self.assertIn('preserve current_settings', text)

    def test_contract_accepts_posix_or_windows_paths_and_lf(self):
        from baseline.storage import digest
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'test').mkdir()
            (root / 'test/a.py').write_bytes(b'a\r\n')
            training = {'source_contract_implementation': {'test\\a.py': digest(b'a\n')}}
            with patch.object(study, 'ROOT', root):
                study.check_training_contract(training)
                (root / 'test/a.py').write_bytes(b'changed\n')
                with self.assertRaises(ValueError): study.check_training_contract(training)

    def test_run_selects_extended_loop_and_restores_bindings(self):
        before = study.extended.validate
        observed = []
        with patch.object(study, 'validate', return_value={'benchmark': 'solver-needs'}), \
             patch.object(study.extended, 'run', side_effect=lambda r: observed.append(study.extended.apply_action)):
            study.run(Path('example'))
        self.assertEqual(observed, [study.apply_action])
        self.assertIs(study.extended.validate, before)
