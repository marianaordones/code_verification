import unittest
from scripts.run_verusbench_ladder import messages,repair_system,ARMS,SEEDS
from feedback_ladder.packets import derive

class Tests(unittest.TestCase):
    def test_same_prompt_and_nested_packets(self):
        full={'base':{'queries':[{'id':'q','statistics':{'conflicts':2},'quantifiers':[{'instances':[{'x':1}]}]}]},'complement':{}}
        prompts=[messages('fn x() {}',{'stderr':'failure'},[],None,derive(full,a)) for a in ARMS]
        self.assertEqual(len({p[0]['content'] for p in prompts}),1)
        self.assertNotIn('<solver_internals>',prompts[0][1]['content'])
        self.assertNotIn('"instances"',prompts[1][1]['content'])
        self.assertIn('"instances"',prompts[2][1]['content'])
        self.assertIn('"edits"',repair_system())
        self.assertNotIn('Required keys:',repair_system())
        self.assertNotIn('four-field',repair_system())
        self.assertEqual(SEEDS,(20261018,20261228,20270115))

if __name__=='__main__':unittest.main()
