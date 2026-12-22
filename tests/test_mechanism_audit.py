import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location('mechanisms',Path(__file__).parents[1]/'scripts/audit_mechanism_predictions.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


class MechanismTests(unittest.TestCase):
    def test_raw_label_even_when_repair_invalid(self):
        self.assertEqual(m.prediction('{"mechanism":"AX","law":"nonexistent"}')[0],'AX')
        self.assertIsNone(m.prediction('not JSON')[0])
        self.assertEqual(m.prediction('```json\n{"mechanism":"NLA"}\n```')[0],'NLA')
        self.assertIsNone(m.prediction('{"mechanism":"unknown"}')[0])

    def test_missing_not_silently_removed_from_expected(self):
        rows=[{'id':'V-1','proposal':1,'truth':'AX','prediction':'AX','agrees':True,'evidence':'raw','success':False,'donor_category':'NLA'},
              {'id':'V-2','proposal':1,'truth':'NLA','prediction':None,'agrees':False,'evidence':'unreadable_response','success':False,'donor_category':'AX'}]
        s=m.summarize(rows,462)['1']
        self.assertEqual(s['correct'],1)
        self.assertEqual(s['agreement_among_valid'],1)
        self.assertEqual(s['agreement_among_recorded'],.5)
        self.assertEqual(s['missing_first_proposals'],460)
        self.assertEqual(s['confusion']['NLA']['invalid_or_unavailable'],1)


if __name__=='__main__':unittest.main()
