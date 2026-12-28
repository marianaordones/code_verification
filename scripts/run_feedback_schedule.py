"""A1 on proposal 1, refreshed A3 on proposals 2/3; unchanged ladder runner."""
import argparse
import copy
from pathlib import Path
import shutil
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from baseline.storage import digest, read_json, write_json
from feedback_ladder import study

ARM = 'A1_then_A3'
SEEDS = [20261018, 20261228, 20270115]


def identity():
    return digest(Path(__file__).read_bytes().replace(b'\r\n', b'\n'))


def prepare(source, output):
    source, output = source.resolve(), output.resolve()
    if source == output or source.is_relative_to(output) or output.is_relative_to(source):
        raise ValueError('Source and output must be separate non-nested directories')
    src = source/'inputs'; plan = study.validate(src)
    origin = {'source':str(source), 'manifest_sha256':digest((src/'manifest.json').read_bytes()),
              'schedule_code_sha256':identity()}
    marker=output/'schedule-preparation.json'
    if marker.exists():
        if read_json(marker)!=origin: raise ValueError('Preparation identity changed')
    elif output.exists() and any(output.iterdir()): raise ValueError('Use a new output directory')
    write_json(marker,origin)
    dst=output/'inputs'
    if (dst/'manifest.json').exists():
        validate(dst); return
    for name in plan['files']:
        path=dst/name;path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src/name,path)
    for name in ('preparation-identity.json','preparation-summary.json'):
        if (dst/name).exists():
            value=read_json(dst/name);value['seeds']=SEEDS;write_json(dst/name,value)
    updated=copy.deepcopy(plan)
    updated.update(seeds=SEEDS,arms=[ARM],schedule=['A1','A3','A3'],schedule_origin=origin,
        scope='462 frozen Solver Needs failures; A1 on proposal 1, refreshed A3 on proposals 2/3; three seeds; unchanged prompt, slot/catalogue/NLA actions and acceptance.')
    updated['files']={name:digest((dst/name).read_bytes()) for name in plan['files']}
    study.validate(src)
    write_json(dst/'manifest.json',updated)
    validate(dst)
    print('Prepared A1 -> A3 -> A3 for all three seeds; initial packets copied, no replay.',flush=True)


def validate(inputs):
    plan=study.validate(inputs)
    if plan.get('schedule')!=['A1','A3','A3'] or plan['schedule_origin']['schedule_code_sha256']!=identity():
        raise ValueError('Schedule implementation changed')
    return plan


def execute(args):
    validate(args.output/'inputs')
    initial,refresh=study.initial_packet,study.refreshed
    def first(inputs,key,arm):
        return initial(inputs,key,'A1')
    def later(folder,case,code,verification,action,history,context,tokenizer,plan,arm):
        return refresh(folder,case,code,verification,action,history,context,tokenizer,plan,'A3')
    import fcntl
    from feedback_ladder.runner import run
    root=args.output/f'seed-{args.seed}'/ARM;root.mkdir(parents=True,exist_ok=True)
    with (root/'.run.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with patch.object(study,'initial_packet',first),patch.object(study,'refreshed',later):
            run(args)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['prepare','run','report'])
    p.add_argument('--source',type=Path,default=Path('results/solver-needs-feedback-ladder462'))
    p.add_argument('--output',type=Path,default=Path('results/solver-needs-feedback-schedule462'))
    p.add_argument('--seed',type=int,choices=SEEDS)
    a=p.parse_args();a.output=a.output.resolve();a.arm=ARM
    if a.command=='prepare':prepare(a.source,a.output)
    elif a.command=='run':
        if a.seed is None:p.error('run requires --seed')
        execute(a)
    else:
        # Reporting reads saved records even when inference implementation has changed.
        a.arm=None
        with patch.object(study,'ARMS',(ARM,)): study.report(a)


if __name__=='__main__':main()
