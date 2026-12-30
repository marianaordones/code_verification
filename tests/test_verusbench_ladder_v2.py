import unittest
from pathlib import Path
from scripts.run_verusbench_ladder_v2 import initial_messages,repair_system,messages,ARMS,SEEDS
from baseline.prompts import build_messages,ROOT
from localized_sft.prompt import messages as old_messages
from feedback_ladder.packets import derive


class Tests(unittest.TestCase):
    def test_exact_historical_generation_prompt(self):
        code='use vstd::prelude::*; fn main() {}'
        self.assertEqual(initial_messages(code),build_messages(code,version='v4'))
        self.assertIn('A while invariant goes AFTER',initial_messages(code)[0]['content'])

    def test_multiedit_contract_and_new_optional_guide(self):
        instruction=(ROOT/'prompts/safe-multiedit.txt').read_text(encoding='utf-8')
        self.assertTrue(repair_system().startswith(instruction+'\n\n'))
        old=(ROOT/'feedback_ladder/prompts/system.txt').read_text(encoding='utf-8')
        guide=old[old.index('All solver-feedback fields described below are OPTIONAL.'):]
        guide=guide.replace('the required four-field JSON repair action','the required JSON object containing the edits list')
        self.assertEqual(repair_system(),instruction+'\n\n'+guide)
        args=('fn main() {}',{'stderr':'error'},[], 'previous rejection',None)
        new=messages(*args)
        old=old_messages(args[0],'\nerror',rejection=args[3],offered=[])
        self.assertEqual(new[1],old[1])
        self.assertNotIn('four-field',repair_system())

    def test_three_arms_share_system(self):
        full={'base':{'queries':[{'id':'q','quantifiers':[{'instances':[1]}]}]},'complement':None}
        prompts=[messages('code',{},[],None,derive(full,a)) for a in ARMS]
        self.assertEqual(len({p[0]['content'] for p in prompts}),1)
        self.assertNotIn('<solver_internals>',prompts[0][1]['content'])
        self.assertNotIn('"instances"',prompts[1][1]['content'])
        self.assertIn('"instances"',prompts[2][1]['content'])
        self.assertEqual(SEEDS,(20261018,20261228,20270115))


if __name__=='__main__':unittest.main()
