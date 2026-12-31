import argparse
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from scripts.select_internals_cases import classify,run,ARMS,SEEDS


class Tests(unittest.TestCase):
    def test_missing_controls_are_not_failures(self):
        self.assertEqual(classify({'completed':3,'solved':3},{'completed':3,'solved':0},
                                 {'completed':2,'solved':0},{'completed':3,'solved':0}),
                         'strict_3of3:wrong_pending')

    def test_selection_and_small_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);study=root/'study';output=root/'output'
            def save(path,value):
                path=study/path;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(json.dumps(value),encoding='utf-8')
            save('inputs/manifest.json',{'ids':['x','y'],'config':{},'seeds':SEEDS,'arms':ARMS})
            for key in ('x','y'):
                save(f'inputs/cases/{key}.json',{'code':key,'paper_label':'AX'})
                for seed in SEEDS:
                    for arm in ARMS:
                        success=arm in ('A1','A3')
                        if key=='y' and arm=='A0':success=True
                        save(f'seed-{seed}/{arm}/{key}/task.json',{'success':success,
                             'attempts':[{'attempt':1,'success':success,'nla_enabled':False}]})
                        save(f'seed-{seed}/{arm}/{key}/attempt_01/exposure.json',{'packet':{'base':{}}})
            run(argparse.Namespace(studies=[study],output=output,top=6))
            d=json.loads((output/'selection.json').read_text())
            self.assertEqual([(r['arm'],r['id']) for r in d['selected']],[('A1','x'),('A3','x')])
            self.assertTrue(all(r['tier']=='strict_3of3:both_wrong_fail' for r in d['selected']))
            with zipfile.ZipFile(output/'case-studies.zip') as z:
                self.assertTrue(any(n.endswith('exposure.json') for n in z.namelist()))
                self.assertFalse(any('/solver/' in n for n in z.namelist()))


if __name__=='__main__':unittest.main()
