import unittest
from scripts.run_ladder_controls import choose,select,dot_match

class ControlsTests(unittest.TestCase):
    def test_donor_constraints_and_reproducibility(self):
        cases={str(i):{'family':str(i),'code':f'fn f{i}() {{}}','paper_label':'AX' if i<3 else 'NLA'} for i in range(6)}
        for same in (True,False):
            maps=choose(cases,cases,same,42)
            self.assertEqual(maps,choose(cases,cases,same,42))
            for k,v in maps.items():
                self.assertNotEqual(k,v)
                self.assertEqual(cases[k]['paper_label']==cases[v]['paper_label'],same)
        seq=[{'proposal':1},{'proposal':3}]
        self.assertEqual(select(seq,2)['proposal'],1)
        self.assertEqual(select(seq,3)['proposal'],3)
        self.assertIsNone(select([],2))

    def test_dots_token_match_not_character_match(self):
        from unittest.mock import patch
        def build(p):return p
        def count(t,p):return 10+(len(p['_dots'])//4 if p else 0)
        with patch('scripts.run_ladder_controls.count',side_effect=count):
            p,_=dot_match(build,35,None,40)
            self.assertEqual(count(None,p),35)
            self.assertEqual(set(p['_dots']),{'.'})
if __name__=='__main__':unittest.main()
