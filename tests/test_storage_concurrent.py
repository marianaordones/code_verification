from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from baseline.storage import write_json


class Tests(unittest.TestCase):
    def test_two_writers_both_finish_before_rename(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'comparison.json';barrier=threading.Barrier(2)
            with patch('baseline.storage.os.fsync',side_effect=lambda fd:barrier.wait(timeout=10)):
                with ThreadPoolExecutor(max_workers=2) as pool:
                    jobs=[pool.submit(write_json,path,{'seed':n,'text':'value '*1000}) for n in (1,2)]
                    for job in jobs:job.result()
            self.assertIn(json.loads(path.read_text())['seed'],(1,2))
            self.assertEqual(list(Path(tmp).glob('*.tmp')),[])

    def test_serialization_failure_preserves_previous_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'record.json';write_json(path,{'saved':True})
            with self.assertRaises(ValueError):write_json(path,{'invalid':float('nan')})
            self.assertEqual(json.loads(path.read_text()),{'saved':True})
            self.assertEqual(list(Path(tmp).glob('*.tmp')),[])


if __name__=='__main__':unittest.main()
