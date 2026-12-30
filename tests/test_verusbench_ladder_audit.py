import json
from pathlib import Path
import tempfile
import unittest
from scripts.audit_verusbench_ladder import audit


class AuditTests(unittest.TestCase):
    def test_initials_not_tripled_pending_corrupt_and_truncation(self):
        with tempfile.TemporaryDirectory() as tmp:
            study=Path(tmp)/'study';out=Path(tmp)/'audit'
            def save(path,value):
                path=study/path;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(json.dumps(value),encoding='utf-8')
            save('manifest.json',{'seeds':[1],'arms':['A0','A1','A3'],
                 'tasks':[{'id':k,'category':'MBPP'} for k in ['x','y','z']], 'config':{'max_tokens':4096}})
            save('seed-1/shared/x/response.json',{'text':'broken','output_tokens':4096,'finish_reason':'length'})
            save('seed-1/shared/x/result.json',{'status':'initial_rejected'})
            save('seed-1/shared/x/integrity.json',{'status':'unparseable','reason':'Unable to parse candidate'})
            save('seed-1/shared/y/response.json',{'text':'code','output_tokens':100,'truncated':False})
            save('seed-1/shared/y/result.json',{'status':'eligible'})
            save('seed-1/shared/y/integrity.json',{'status':'valid'})
            save('seed-1/shared/y/verification.json',{'success':False,'error_type':'compilation','stderr':'error[E0425]: unknown name'})
            path=study/'seed-1/shared/z/response.json';path.parent.mkdir(parents=True);path.write_text('{bad')
            summary=audit(study,out)[0]
            self.assertEqual(summary['saved_results'],2)
            self.assertEqual(summary['truncated'],1)
            self.assertEqual(summary['at_limit'],1)
            self.assertEqual(summary['verified'],1)
            data=json.loads((out/'audit.json').read_text())
            self.assertEqual(len(data['proposals']),3)
            self.assertTrue(data['warnings'])
            self.assertIn('error[E0425]',(out/'report.md').read_text())
            # Real verifier successes have JSON null, not the string "null".
            save('seed-1/shared/x/verification.json',{'success':True,'error_type':None})
            summary=audit(study,out)[0]
            self.assertEqual(summary['verus_outcomes']['null'],1)
            self.assertEqual(summary['verus_outcomes']['compilation'],1)
            self.assertEqual(summary['verified_success'],1)
            self.assertIn('null',(out/'report.md').read_text())
            with self.assertRaises(ValueError):audit(study,study/'audit')


if __name__=='__main__':unittest.main()
