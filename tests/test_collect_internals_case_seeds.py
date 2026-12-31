import argparse
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from scripts.collect_internals_case_seeds import collect


class Tests(unittest.TestCase):
    def test_fixed_selection_multiple_seeds_and_missing_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);study=root/'study';out=root/'output'
            def save(path,value):
                path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value))
            selection=root/'selection.json';save(selection,{'selected':[{'id':'x','arm':'A3','category':'AX'}]})
            save(study/'inputs/manifest.json',{'ids':['x'],'config':{},'seeds':[1,2],
                                             'arms':['A0','A3','wrong_same_A3','wrong_different_A3']})
            save(study/'inputs/cases/x.json',{'code':'original','paper_label':'AX'})
            for seed in [1,2]:
                folder=study/f'seed-{seed}/A3/x'
                save(folder/'task.json',{'success':True})
                save(folder/'attempt_01/result.json',{'success':True})
                save(folder/'attempt_01/response.json',{'text':str(seed)})
                save(folder/'attempt_01/exposure.json',{'packet':{}})
                save(folder/'attempt_01/solver/report.json',{'omit':True})
            result=collect(argparse.Namespace(studies=[study],output=out,selection=selection,seeds=[1,2]))
            self.assertEqual(len(result['cases']),1)
            self.assertEqual(sum(x['status']=='missing' for x in result['inventory']),6)
            with zipfile.ZipFile(out/'case-studies-all-seeds.zip') as z:
                self.assertEqual(json.loads(z.read('A3/x/seed-2/A3/attempt_01/response.json'))['text'],'2')
                self.assertFalse(any('/solver/' in n for n in z.namelist()))


if __name__=='__main__':unittest.main()
