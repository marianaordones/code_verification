import argparse
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from scripts.export_feedback_review import export


class Tests(unittest.TestCase):
    def test_whitelist_partial_and_exact_response_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);study=root/'results/verusbench-feedback-ladder150-v2'
            def save(name,value):
                p=study/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value))
            save('manifest.json',{'tasks':[]})
            save('seed-1/shared/x/request.json',{'messages':[]})
            save('seed-1/shared/x/response.json',{'text':'exact\nanswer','token_ids':[1,2],
                                                'rendered_prompt':'duplicate','output_tokens':2})
            save('seed-1/A3/x/proposal_02/result.json',{'success':False})
            save('seed-1/shared/x/solver/report.json',{'exclude':True})
            save('inputs/full/x.json',{'exclude':True})
            out=root/'analysis/export'
            result=export(argparse.Namespace(repo=root,output=out,studies=[study.name],part_mb=1))
            with zipfile.ZipFile(out/'feedback-review-part01.zip') as z:
                names=z.namelist();self.assertFalse(any('/solver/' in n or '/full/' in n for n in names))
                response=json.loads(z.read('results/'+study.name+'/seed-1/shared/x/response.json'))
                self.assertEqual(response['text'],'exact\nanswer')
                self.assertNotIn('token_ids',response);self.assertNotIn('rendered_prompt',response)
                self.assertTrue(any(n.endswith('proposal_02/result.json') for n in names))
            self.assertEqual(result['omitted_duplicate_fields']['token_ids'],1)


if __name__=='__main__':unittest.main()
