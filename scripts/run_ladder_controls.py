"""Frozen donor trajectories and token-matched dots, using the ladder evaluator."""
import argparse
import copy
import random
from pathlib import Path
import shutil
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from baseline.storage import read_json,write_json,digest
from baseline.integrity import tokens
from feedback_ladder import study,runner
from feedback_ladder.budget import fit_packet
from feedback_controls.study import messages as legacy_messages
from scope_ablation.study import count

SEEDS=[20261018,20261228,20270115]
ARMS=('dots_A3','wrong_same_A1','wrong_same_A3','wrong_different_A1','wrong_different_A3')

def signature():return digest(Path(__file__).read_bytes().replace(b'\r\n',b'\n'))

def choose(cases,eligible,same,seed):
    rng=random.Random(seed);result={}
    hashes={k:digest('\n'.join(tokens(c['code'])).encode()) for k,c in cases.items()}
    for key in sorted(cases):
        c=cases[key]
        choices=[k for k in sorted(eligible) if k!=key and cases[k]['family']!=c['family']
                 and hashes[k]!=hashes[key]
                 and (cases[k]['paper_label']==c['paper_label'])==same]
        if not choices:raise ValueError('No other-program donor: '+key)
        result[key]=rng.choice(choices)
    return result

def prepare(args):
    roots=[args.source.resolve(),args.third_source.resolve()];out=args.output.resolve()
    if any(out==p or out.is_relative_to(p) or p.is_relative_to(out) for p in roots):raise ValueError('Use separate output')
    plans=[study.validate(p/'inputs') for p in roots]
    first=plans[0]
    for plan in plans[1:]:
        if any(plan[k]!=first[k] for k in ('ids','config','tools','implementation')):raise ValueError('Source protocols differ')
        for name,h in first['files'].items():
            if name.startswith(('cases/','full/')) and plan['files'].get(name)!=h:raise ValueError('Source cases/packets differ')
    origin={'sources':[str(p) for p in roots],'source_manifests':[digest((p/'inputs/manifest.json').read_bytes()) for p in roots],'control_code':signature()}
    marker=out/'preparation.json'
    if marker.exists():
        if read_json(marker)!=origin:raise ValueError('Preparation changed')
    elif out.exists() and any(out.iterdir()):raise ValueError('Use empty output')
    write_json(marker,origin)
    if (out/'inputs/manifest.json').exists():validate(out/'inputs');return
    dst=out/'inputs'
    for name in first['files']:
        p=dst/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(roots[0]/'inputs'/name,p)
    cases={k:read_json(dst/'cases'/f'{k}.json') for k in first['ids']}
    for c in cases.values():
        if not c.get('family'):raise ValueError('Missing source-program family')
    mappings={};availability={}
    for seed in SEEDS:
        matches=[p for p,plan in zip(roots,plans) if seed in plan['seeds']]
        if len(matches)!=1:raise ValueError('Ambiguous/missing source seed')
        root=matches[0];eligible=[]
        for key in first['ids']:
            sequences={}
            for package in ('A1','A3'):
                folder=root/f'seed-{seed}'/package/key
                if not (folder/'task.json').exists():raise ValueError('Incomplete donor run: '+str(folder))
                seq=[]
                for n in (1,2,3):
                    f=folder/f'attempt_{n:02d}/exposure.json'
                    if not f.exists():continue
                    packet=read_json(f)['packet']
                    if packet and (packet.get('base') or {}).get('queries'):
                        seq.append({'proposal':n,'packet':packet,'source':str(f),'sha256':digest(f.read_bytes())})
                sequences[package]=seq
            write_json(dst/'sequences'/str(seed)/f'{key}.json',sequences)
            if all(seq and seq[0]['proposal']==1 for seq in sequences.values()):eligible.append(key)
        mappings[str(seed)]={kind:choose(cases,eligible,kind=='same',seed) for kind in ('same','different')}
        availability[str(seed)]={'eligible_donors':len(eligible)}
    plan=copy.deepcopy(first)
    plan.update(seeds=SEEDS,arms=list(ARMS),control_origin=origin,donor_maps=mappings,availability=availability,
        scope='462 frozen failures; same prompt/actions; wrong donor trajectories A1/A3, latest-prior packet repeated; dots matched to own historical A3 full prompt length; three seeds.')
    plan['files']={p.relative_to(dst).as_posix():digest(p.read_bytes()) for p in dst.rglob('*') if p.is_file() and p.name!='manifest.json'}
    write_json(dst/'manifest.json',plan);validate(dst)
    print('Prepared 15 runs; no inference/replay. Donor maps frozen.',flush=True)

def validate(inputs):
    p=study.validate(inputs)
    if p['control_origin']['control_code']!=signature():raise ValueError('Control code changed')
    return p

def select(seq,n):
    available=[x for x in seq if x['proposal']<=n]
    return available[-1] if available else None

def dot_match(build,target,tokenizer,limit):
    # Dots tokenize in runs; count the COMPLETE prompt, never equate characters/tokens.
    lo,hi=0,max(64,(target-count(tokenizer,build(None)))*64)
    def trial(n):
        p={'_dots':'.'*n};return p,build(p)
    while count(tokenizer,trial(hi)[1])<target and hi<8000000:hi*=2
    best=None
    while lo<=hi:
        mid=(lo+hi)//2;p,m=trial(mid);size=count(tokenizer,m)
        if size<=limit and (best is None or abs(size-target)<best[0]):best=(abs(size-target),p,m,size)
        if size<target:lo=mid+1
        else:hi=mid-1
    if best is None:return None,build(None)
    return best[1],best[2]

def execute(args):
    plan=validate(args.output/'inputs');state={};original_messages=study.messages
    def packet(key,n):
        package='A1' if args.arm.endswith('A1') else 'A3'
        donor=key if args.arm=='dots_A3' else plan['donor_maps'][str(args.seed)]['same' if '_same_' in args.arm else 'different'][key]
        seq=read_json(args.output/'inputs/sequences'/str(args.seed)/f'{donor}.json')[package]
        selected=select(seq,n)
        audit={'donor_id':donor if args.arm!='dots_A3' else None,'length_reference_id':donor,
               'source_proposal':selected['proposal'] if selected else None,'requested_proposal':n,
               'repeated_previous':bool(selected and selected['proposal']<n),'package':package}
        state['audit']=audit
        write_json(args.output/f'seed-{args.seed}'/args.arm/key/f'attempt_{n:02d}/donor-selection.json',audit)
        return {'_reference':selected['packet'] if selected else None} if args.arm=='dots_A3' else copy.deepcopy(selected['packet'] if selected else None)
    def initial(inputs,key,arm):return packet(key,1)
    def refresh(folder,case,code,verification,action,history,context,tokenizer,plan,arm):
        return packet(folder.parent.name,int(folder.name.split('_')[-1])+1),dict(state.get('audit',{}))
    def messages(case,code,verification,action,history,context,p,arm):
        if p and '_dots' in p:return legacy_messages(case,code,verification,action,history,context,prose=p['_dots'])
        if p and '_reference' in p:p=p['_reference']
        return original_messages(case,code,verification,action,history,context,p,arm)
    def fit(p,build,tokenizer,config):
        if not p or '_reference' not in p:return fit_packet(p,build,tokenizer,config)
        _,_,audit=fit_packet(p['_reference'],build,tokenizer,config)
        target=audit['input_tokens_after']
        dots,prompt=dot_match(build,target,tokenizer,config['max_model_len']-config['max_tokens'])
        actual=count(tokenizer,prompt)
        audit.update(input_tokens_after=actual,dots_target_tokens=target,dots_delta_tokens=actual-target,
            after={k:0 for k in audit['after']},serviceable=actual<=audit['input_token_limit'])
        return dots,prompt,audit
    import fcntl
    root=args.output/f'seed-{args.seed}'/args.arm;root.mkdir(parents=True,exist_ok=True)
    with (root/'.run.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with patch.object(study,'initial_packet',initial),patch.object(study,'refreshed',refresh),patch.object(study,'messages',messages),patch.object(runner,'fit_packet',fit):runner.run(args)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['prepare','run','report'])
    p.add_argument('--source',type=Path,default=Path('results/solver-needs-feedback-ladder462'))
    p.add_argument('--third-source',type=Path,default=Path('results/solver-needs-feedback-ladder462-seed20270115'))
    p.add_argument('--output',type=Path,default=Path('results/solver-needs-ladder-controls462'))
    p.add_argument('--seed',type=int,choices=SEEDS)
    p.add_argument('--arm',choices=ARMS)
    a=p.parse_args();a.output=a.output.resolve()
    if a.command=='prepare':prepare(a)
    elif a.command=='run':
        if a.seed is None or a.arm is None:p.error('Need seed and arm')
        execute(a)
    else:
        with patch.object(study,'ARMS',ARMS):study.report(a)
if __name__=='__main__':main()
