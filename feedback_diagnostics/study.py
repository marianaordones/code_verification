"""Prompt/package/selector diagnostics on the same 462 frozen Solver Needs failures."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import copy
import json
import os
from pathlib import Path
import time

from baseline.prompts import ROOT
from baseline.storage import digest, read_json, write_json, write_text
from solver_needs_study.actions import EMPTY
from scope_ablation import study as scope
from .source import Source
from .selection import build
from .tokenizer import Tokenizer

ARMS=('A_old_prompt_none','B_old_prompt_old_packet','C_new_prompt_old_packet','D_new_prompt_old_selector')
DEFAULT_OUTPUT=ROOT/'results/solver-needs-feedback-diagnostics462'


def count(tokenizer,prompt):
    return tokenizer.count_messages(prompt) if hasattr(tokenizer,'count_messages') else scope.count(tokenizer,prompt)


def implementation():
    files=[*Path(__file__).parent.glob('*.py'),ROOT/'solver_needs_study/feedback.py',
        ROOT/'solver_needs_study/complement.py',ROOT/'repair_study/worker.py',
        ROOT/'feedback_controls/study.py',ROOT/'shuffled_internals/study.py',
        ROOT/'auxiliary_sft/build.py']
    return {**scope.implementation(),**{p.relative_to(ROOT).as_posix():digest(p.read_bytes().replace(b'\r\n',b'\n')) for p in files}}


def messages(case,code,verification,action,history,context,packet,arm):
    c={**case,'system':case['old_system'] if arm.startswith(('A_','B_')) else case['system']}
    if arm.startswith('D_'):
        return scope.messages(c,code,verification,action,history,context,packet)
    from feedback_controls.study import messages as legacy_messages
    return legacy_messages(c,code,verification,action,history,context,packet=packet)


def initial_packet(inputs,key,arm):
    if arm.startswith('A_'):return None
    data=read_json(inputs/'packets'/f'{key}.json')
    return data['new_old_selector'] if arm.startswith('D_') else data['old']


def validate(inputs,code=True):
    plan=read_json(inputs/'manifest.json')
    if plan['ids']!=scope.selected_ids():raise ValueError('Expected the same 462 frozen IDs')
    if code and plan['implementation']!=implementation():raise ValueError('Code changed; preserve the checkout or use a new output')
    for name,sha in plan['files'].items():
        p=(inputs/name).resolve()
        if not p.is_relative_to(inputs.resolve()) or digest(p.read_bytes())!=sha:raise ValueError('Frozen input changed: '+name)
    return plan


def prepare(args):
    output=args.output/'inputs';output.mkdir(parents=True,exist_ok=True)
    if (output/'manifest.json').exists():validate(output);print('Reusing complete frozen preparation');return
    tokenizer=Tokenizer(args.tokenizer)
    with Source(args.reference) as reference,Source(args.old_source,legacy=True) as old:
        ref=reference.manifest;oldplan=old.manifest;ids=scope.selected_ids()
        if ref['ids']!=ids:raise ValueError('Reference must contain all 462 ablation inputs')
        if ref['source_manifest_sha256']!=digest(old.manifest_bytes):raise ValueError('Old source does not match the ablation source receipt')
        config=copy.deepcopy(ref['config'])
        for k,value in [('model','Qwen/Qwen2.5-Coder-14B-Instruct'),('max_model_len',61440),('max_tokens',4096),('max_attempts',3)]:
            if config.get(k)!=value:raise ValueError('Unexpected reference configuration: '+k)
        old_config=copy.deepcopy(oldplan['config'])
        for k in ('model','model_revision','temperature','top_p','top_k','max_model_len','max_tokens'):
            if old_config.get(k)!=config.get(k):raise ValueError('Historical inference setting differs: '+k)
        for k,v in [('internals_token_budget',24576),('complement_token_budget',16384),('max_quantifiers',50),('max_instances_each',3),('max_queries',3)]:
            if old_config.get(k)!=v:raise ValueError('Unexpected old package limit: '+k)
        old_config.update(seed=config['seed'],max_attempts=3)
        receipt={'ids':ids,'config':config,'old_config':old_config,'tools':ref['tools'],
            'implementation':implementation(),'reference_manifest_sha256':digest(reference.manifest_bytes),
            'old_manifest_sha256':digest(old.manifest_bytes),'tokenizer_sha256':digest(args.tokenizer.read_bytes())}
        path=output/'preparation-identity.json'
        if path.exists() and read_json(path)!=receipt:raise ValueError('Partial preparation changed; use a new output')
        write_json(path,receipt)

        def one(key):
            done=output/'prepared'/f'{key}.json'
            if done.exists():return key,'reused'
            case=reference.read('cases/'+key+'.json');historical=old.read('cases/'+key+'.json')
            for field in ('code','task','conventional_template'):
                if case[field]!=historical[field]:raise ValueError('Candidate/template differs: '+key+'/'+field)
            case['old_system']=historical['system']
            old_packet=old.read('packets/'+key+'.json') if old.exists('packets/'+key+'.json') else None
            # Do not rebuild or trim old initial evidence: B and C get this exact object.
            for label,field in [('base','internals_token_budget'),('complement','complement_token_budget')]:
                block=(old_packet or {}).get(label)
                if block and len(tokenizer.encode(json.dumps(block,ensure_ascii=False,indent=2)))>old_config[field]:
                    raise ValueError('Frozen old packet exceeds its historical block budget: '+key+'/'+label)
            context=case['initial_context'];code=case['code'];verification=case['verification']
            fits=lambda p:count(tokenizer,messages(case,code,verification,EMPTY,[],context,p,ARMS[3]))+config['max_tokens']<=config['max_model_len']
            evidence=reference.read('initial/'+key+'/scope-evidence.json')
            packet,audit=build(reference,'initial/'+key,context,evidence,fits,config)
            lengths={}
            for arm in ARMS:
                current=None if arm==ARMS[0] else packet if arm==ARMS[3] else old_packet
                prompt=messages(case,code,verification,EMPTY,[],context,current,arm)
                n=count(tokenizer,prompt)
                if n!=scope.count(tokenizer,prompt):raise ValueError('Final exact tokenizer verification failed: '+key+'/'+arm)
                if n+config['max_tokens']>config['max_model_len']:
                    raise ValueError('Frozen initial prompt does not fit; no truncation: '+key+'/'+arm)
                lengths[arm]=n
            write_json(output/'cases'/f'{key}.json',case)
            write_json(output/'packets'/f'{key}.json',{'old':old_packet,'new_old_selector':packet})
            write_json(done,{'id':key,'old_available':bool(((old_packet or {}).get('base') or {}).get('queries')),
                'old_packet_sha256':digest(json.dumps(old_packet,sort_keys=True,ensure_ascii=False).encode()),
                'initial_input_tokens':lengths,'D_selection':audit})
            return key,'prepared'
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures=[pool.submit(one,key) for key in ids]
            try:
                for i,future in enumerate(as_completed(futures),1):
                    key,status=future.result();print(status,i,'/462',key,flush=True)
            except BaseException:
                for future in futures:future.cancel()
                raise
        plan={**receipt,'scope':'462 frozen failures; old/new prompt and package diagnostics; three proposals; one slot/catalogue/NLA acceptance policy',
            'arms':list(ARMS),'reference':str(reference.path),'old_source':str(old.path),
            'policies':{'A':'exact old system, no internals','B':'exact old system and frozen old initial 24k+16k; legacy refresh',
                'C':'exact reference new system and identical old initial 24k+16k; legacy refresh',
                'D':'exact reference new system; new core without complement; API universe and historical selector; global token budget'},
            'old_prompt_four_proposals_text_preserved':True,'actual_proposals':3}
        plan['files']={p.relative_to(output).as_posix():digest(p.read_bytes()) for p in output.rglob('*') if p.is_file() and p.name!='manifest.json'}
        write_json(output/'manifest.json',plan)
        print('Frozen preparation complete. No Verus, solver, replay or model inference was executed.',flush=True)


class Folder:
    def __init__(self,root):self.root=root
    def exists(self,name):return (self.root/name).exists()
    def raw(self,name):return (self.root/name).read_bytes()


def refreshed(folder,case,code,verification,action,history,context,tokenizer,plan,arm):
    if arm.startswith('A_'):return None,{}
    if arm.startswith(('B_','C_')):
        from solver_needs_study.feedback import internals
        # Same package fitting rule in B/C for an identical candidate: use the
        # more restrictive system prompt. The actual response prompt stays arm-specific.
        budget_arm=max(ARMS[1:3],key=lambda a:count(tokenizer,messages(case,code,verification,action,history,context,None,a)))
        def builder(c,v,a,ctx,p,h,**kw):
            return messages(case,c,v,a,h,ctx,{'base':p,'complement':kw.get('complement')},budget_arm)
        result=internals(folder,code,verification,action,history,tokenizer,plan['old_config'],
            saved_context=context,message_builder=builder,feedback_name='legacy-diagnostic-feedback.json')
        packet={'base':result['internals'],'complement':result.get('complement')}
        return packet,{'policy':'legacy 24k+16k refresh','budget_prompt':budget_arm,'availability':result['availability']}
    from .collect import collect
    evidence=collect(folder,context,tokenizer,plan['config'])
    fits=lambda p:count(tokenizer,messages(case,code,verification,action,history,context,p,arm))+plan['config']['max_tokens']<=plan['config']['max_model_len']
    return build(Folder(folder),'',context,evidence,fits,plan['config'])


def report(args):
    inputs=args.output/'inputs';plan=read_json(inputs/'manifest.json');summaries={};total=len(plan['ids'])
    for arm in ((args.arm,) if args.arm else ARMS):
        tasks=[read_json(args.output/arm/k/'task.json') for k in plan['ids'] if (args.output/arm/k/'task.json').exists()]
        attempts=[a for t in tasks for a in t['attempts']];solved=[t['id'] for t in tasks if t['success']]
        summaries[arm]={'expected':total,'completed':len(tasks),'solved':len(solved),'solved_ids':solved,
            'through_proposal':{str(n):sum(any(a['success'] and a['attempt']<=n for a in t['attempts']) for t in tasks) for n in (1,2,3)},
            'by_category':dict(Counter(read_json(inputs/'cases'/f'{k}.json')['paper_label'] for k in solved)),
            'errors':dict(Counter(a['error_type'] for a in attempts)),
            'edit_errors':dict(Counter(a['edit_error'] for a in attempts if a.get('edit_error'))),
            'missing':[k for k in plan['ids'] if not (args.output/arm/k/'task.json').exists()],
            'nla_enabled_attempts':sum(bool(a.get('nla_enabled')) for a in attempts),
            **{k:sum(a.get(k,0) for a in attempts) for k in ('input_tokens','output_tokens','inference_seconds','verification_seconds','feedback_seconds','truncated')}}
    destination=args.output/args.arm if args.arm else args.output
    write_json(destination/'comparison.json',{'scope':plan['scope'],'summaries':summaries,
        'complete':all(s['completed']==total for s in summaries.values()),'actual_proposals':3})
    lines=['# Solver Needs: prompt/package diagnostics','',plan['scope'],'',
        '| Arm | Completed | Through 1 | Through 2 | Through 3 |','|---|---|---|---|---|']
    for a,s in summaries.items():lines.append(f'| {a} | {s["completed"]}/{total} | '+' | '.join(str(s['through_proposal'][str(n)]) for n in (1,2,3))+' |')
    write_text(destination/'comparison.md','\n'.join(lines)+'\n')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=('prepare','check','run','report'))
    p.add_argument('--reference',type=Path,default=ROOT/'results/solver-needs-scope-ablation462')
    p.add_argument('--old-source',type=Path,default=ROOT/'data/solver-needs-feedback-controls462')
    p.add_argument('--output',type=Path,default=DEFAULT_OUTPUT)
    p.add_argument('--tokenizer',type=Path,default=ROOT/'.cluster/aux-tokenizer/tokenizer.json')
    p.add_argument('--workers',type=int,default=2)
    p.add_argument('--arm',choices=ARMS)
    args=p.parse_args();args.output=args.output.resolve()
    if args.command=='prepare':
        if not 1<=args.workers<=8:p.error('workers must be between 1 and 8')
        prepare(args)
    elif args.command=='check':validate(args.output/'inputs');print('Frozen diagnostic inputs: OK')
    elif args.command=='report':report(args)
    else:
        if not args.arm:p.error('run requires --arm')
        import fcntl
        folder=args.output/args.arm;folder.mkdir(parents=True,exist_ok=True)
        with (folder/'.run.lock').open('w') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            from .runner import run
            run(args)


if __name__=='__main__':main()
