import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch
from baseline.storage import write_json,digest,read_json
from scripts import run_feedback_schedule as schedule


class ScheduleTests(TestCase):
    def test_copy_preserves_packets_and_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'old';out=Path(tmp)/'new'
            write_json(src/'inputs/cases/x.json',{'system':'same','code':'same'})
            write_json(src/'inputs/full/x.json',{'base':'saved'})
            files={p.relative_to(src/'inputs').as_posix():digest(p.read_bytes()) for p in (src/'inputs').rglob('*.json')}
            write_json(src/'inputs/manifest.json',{'files':files,'seeds':[1],'config':{},'ids':['x']})
            def validate(inputs):
                p=read_json(inputs/'manifest.json')
                for n,h in p['files'].items():self.assertEqual(digest((inputs/n).read_bytes()),h)
                return p
            with patch.object(schedule.study,'validate',side_effect=validate):
                schedule.prepare(src,out);schedule.prepare(src,out)
            self.assertEqual(read_json(out/'inputs/manifest.json')['seeds'],schedule.SEEDS)
            for n in files:self.assertEqual((src/'inputs'/n).read_bytes(),(out/'inputs'/n).read_bytes())

    def test_stage_dispatch(self):
        # Execute runner hook without inference or Linux locking dependencies.
        import sys
        fake_lock=SimpleNamespace(LOCK_EX=1,LOCK_NB=2,flock=lambda *a:None)
        with tempfile.TemporaryDirectory() as tmp:
            args=SimpleNamespace(output=Path(tmp),seed=schedule.SEEDS[0],arm=schedule.ARM)
            def runner(a):
                schedule.study.initial_packet('inputs','x',a.arm)
                schedule.study.refreshed(*range(9),a.arm)
            with patch.dict(sys.modules,fcntl=fake_lock),patch.object(schedule,'validate'),patch.object(schedule.study,'initial_packet') as first,patch.object(schedule.study,'refreshed') as later,patch('feedback_ladder.runner.run',side_effect=runner):
                schedule.execute(args)
                first.assert_called_once_with('inputs','x','A1')
                later.assert_called_once_with(*range(9),'A3')


if __name__=='__main__':main()
