import copy
import json
from pathlib import Path
import unittest

from internals_ablation.__main__ import remove_related,messages,replace_block,CASES,ARMS


class AblationTests(unittest.TestCase):
    def test_removes_groups_and_repairs_profile_indices(self):
        base={'queries':[{'id':'q','quantifiers':[{'quantifier_smt':'candidate!f.?'},{'quantifier_smt':'other'}]}]}
        extra={'queries':[{'id':'q','observed_profile_for_base_groups':[{'base_group_index':0},{'base_group_index':1}]}],
            'quantifiers_without_observed_events':[{'quantifier_smt':'candidate!f.?'},{'quantifier_smt':'unrelated'}],
            'selection':{'selected':2}}
        original=copy.deepcopy((base,extra))
        b,c,r=remove_related(base,extra,'VB-63')
        self.assertEqual((base,extra),original)
        self.assertEqual(len(b['queries'][0]['quantifiers']),1)
        self.assertEqual(c['queries'][0]['observed_profile_for_base_groups'],[{'base_group_index':0}])
        self.assertEqual(r['complement_formulas_removed'],1)
        self.assertNotIn('selection',c)

    def test_no_data_keeps_system_and_source_identical(self):
        original=[{'role':'system','content':'same guide'},{'role':'user','content':
            'source\n<solver_internals>\n{"queries":[]}\n</solver_internals>\n'
            '<complementary_internals>\n{}\n</complementary_internals>\nreturn json'}]
        full=messages(original,{'queries':[]},{})
        none=messages(original,None,None)
        self.assertEqual(full[0],none[0])
        stripped=replace_block(replace_block(full[1]['content'],'solver_internals',None),'complementary_internals',None)
        self.assertEqual(stripped,none[1]['content'])
        self.assertIn('source',none[1]['content'])
        self.assertEqual(original[0]['content'],'same guide')

    def test_literal_backslashes_survive_replacement(self):
        value={'formula':r'\1 \g<1> x'}
        text=replace_block('<solver_internals>{}</solver_internals>','solver_internals',value)
        inner=text.split('>\n',1)[1].rsplit('\n</',1)[0]
        self.assertEqual(json.loads(inner),value)

    def test_prepared_inputs_have_no_target_symbols_in_retained_packets(self):
        root=Path(__file__).resolve().parents[1]/'data/solver-needs-ablation5'
        if not root.exists():self.skipTest('prepared data not copied')
        for task in CASES:
            data=json.loads((root/'inputs'/task/'case.json').read_text(encoding='utf-8'))
            self.assertEqual(set(data['messages']),set(ARMS))
            self.assertEqual(len({data['messages'][a][0]['content'] for a in ARMS}),1)
            user=data['messages']['remove_related'][1]['content']
            for tag in ('solver_internals','complementary_internals'):
                import re
                match=re.search('<'+tag+r'>\s*(.*?)\s*</'+tag+'>',user,re.S)
                if match:
                    from internals_ablation.__main__ import related
                    self.assertFalse(related(json.loads(match.group(1)),task))


if __name__=='__main__':unittest.main()
