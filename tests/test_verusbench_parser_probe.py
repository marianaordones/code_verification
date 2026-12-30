import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts.probe_verusbench_parsing import probe,changed_candidate


class Tests(unittest.TestCase):
    def test_individual_parse_tests_and_diffs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);study=root/'study';out=root/'audit'
            def save(path,value):
                path=study/path;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(json.dumps(value),encoding='utf-8')
            save('manifest.json',{'seeds':[1],'arms':['A0'],'tasks':[{'id':'x'}]})
            original=study/'inputs/x/original.rs';original.parent.mkdir(parents=True);original.write_text('raw original')
            folder=study/'seed-1/shared/x'
            save('seed-1/shared/x/integrity.json',{'status':'unparseable'})
            (folder/'candidate.rs').write_text('raw candidate')
            (folder/'preservation-input.rs').write_text('raw original')
            (folder/'preservation-copy.rs').write_text('bad normalized')
            binary=root/'lynette';binary.write_text('fake')
            def invoke(binary,left,right,timeout):
                self.assertEqual(left,right)
                return {'status':'parse_rejected' if 'bad' in left.read_text() else 'self_accepted'}
            with patch('scripts.probe_verusbench_parsing.invoke',side_effect=invoke):
                probe(argparse.Namespace(study=study,output=out,lynette=binary,max_cases=0,timeout=1))
            audit=json.loads((out/'audit.json').read_text())
            self.assertEqual(audit['results'][0]['classification'],'candidate_normalized_fails')
            self.assertIn('| initial | candidate | 1 |',(out/'report.md').read_text())
            dest=Path(audit['results'][0]['output'])
            self.assertIn('bad normalized',(dest/'candidate_raw--candidate_normalized.diff').read_text())
            self.assertEqual((folder/'preservation-copy.rs').read_text(),'bad normalized')

    def test_reconstructs_rejected_edits_from_current_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            study=Path(tmp);folder=study/'seed-1/A0/x/proposal_03';folder.mkdir(parents=True)
            shared=study/'seed-1/shared/x';shared.mkdir(parents=True);(shared/'candidate.rs').write_text('initial')
            prev=folder.parent/'proposal_02';prev.mkdir()
            (prev/'result.json').write_text('{"accepted":true}')
            (prev/'candidate.rs').write_text('accepted current')
            (folder/'response.json').write_text('{"text":"saved edits"}')
            (folder/'request.json').write_text(json.dumps({'messages':[{'content':'<editable_sites>[]</editable_sites>'}]}))
            with patch('localized_sft.editor.apply',return_value='reconstructed') as apply:
                code,method=changed_candidate(study,folder,'x','repair',[])
                apply.assert_called_once_with('accepted current','saved edits',[])
            self.assertEqual(code,'reconstructed')


if __name__=='__main__':unittest.main()
