import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('category_wrong', Path(__file__).parents[1] / 'scripts/category_wrong_controls.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class CategoryWrongTests(unittest.TestCase):
    def test_category_constraints_and_reproducibility(self):
        cases = {str(i): {'family': str(i), 'candidate_token_sha256': str(i),
                         'paper_label': 'AX' if i < 3 else 'NLA'} for i in range(6)}
        for same in (True, False):
            result = module.mapping(cases, list(cases), same, 42)
            self.assertEqual(result, module.mapping(cases, list(reversed(cases)), same, 42))
            for key, row in result.items():
                self.assertNotEqual(key, row['donor_id'])
                self.assertEqual(cases[key]['paper_label'] == cases[row['donor_id']]['paper_label'], same)

    def test_no_valid_donor_is_explicit(self):
        cases = {'a': {'family': 'same', 'candidate_token_sha256': 'a', 'paper_label': 'AX'},
                 'b': {'family': 'same', 'candidate_token_sha256': 'b', 'paper_label': 'AX'}}
        with self.assertRaises(ValueError): module.mapping(cases, list(cases), True, 42)


if __name__ == '__main__': unittest.main()
