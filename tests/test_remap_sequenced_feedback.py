import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).parents[1] / 'scripts'))
from remap_sequenced_feedback import remap


class RemapTests(unittest.TestCase):
    def test_all_donors_change_and_category_is_preserved(self):
        cases = {str(i): {'family': str(i), 'candidate_token_sha256': str(i),
                         'paper_label': 'AX' if i < 4 else 'NLA'} for i in range(8)}
        for same in (True, False):
            old = {k: {'donor_id': str((int(k)+1)%4 + (0 if int(k)<4 else 4)) if same
                       else str((int(k)+4)%8)} for k in cases}
            new = remap(cases, list(cases), old, same, 123)
            self.assertEqual(new, remap(cases, list(reversed(cases)), old, same, 123))
            for k, value in new.items():
                d = value['donor_id']
                self.assertNotEqual(d, k)
                self.assertNotEqual(d, old[k]['donor_id'])
                self.assertEqual(cases[k]['paper_label']==cases[d]['paper_label'], same)

    def test_excludes_two_previous_mappings(self):
        cases = {str(i): {'family': str(i), 'candidate_token_sha256': str(i),
                         'paper_label': 'AX' if i < 5 else 'NLA'} for i in range(10)}
        for same in (True, False):
            old = {k: {'donor_id': str((int(k)+1)%5 + (0 if int(k)<5 else 5)) if same else str((int(k)+5)%10)} for k in cases}
            second = remap(cases, list(cases), old, same, 12)
            third = remap(cases, list(cases), old, same, 13, [second])
            for key, row in third.items():
                self.assertNotIn(row['donor_id'], (key, old[key]['donor_id'], second[key]['donor_id']))
                self.assertEqual(cases[key]['paper_label'] == cases[row['donor_id']]['paper_label'], same)


if __name__ == '__main__': unittest.main()
