"""150 VerusBench tasks: shared generation per seed, then two multi-edit repairs."""
import argparse
from collections import Counter
import copy
import json
import os
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from baseline.storage import read_json,write_json,write_text,digest
from baseline.prompts import ROOT, build_messages
from baseline.benchmark import load_tasks,CATEGORIES
from baseline.inference import LocalVLLM,extract_code
from baseline.integrity import tokens
from localized_sft.editor import regions,apply
from safe_internals.validation import preservation
from sft_eval.__main__ import verifier,tool_hashes
from localized_sft.evaluate import diagnostic
from feedback_ladder.study import Folder
from feedback_ladder.packets import build,derive
from feedback_ladder.budget import fit_packet
from feedback_diagnostics.collect import collect
from packet_components.assets import Assets
from repair_study.relevance import source_context

SEEDS=(20261018,20261228,20270115)
ARMS=('A0','A1','A3')


def initial_messages(code):
    return build_messages(code, version='v4')


def repair_system():
    old=(ROOT/'feedback_ladder/prompts/system.txt').read_text(encoding='utf-8')
    guide=old[old.index('All solver-feedback fields described below are OPTIONAL.'):]
    guide=guide.replace('the required four-field JSON repair action','the required JSON object containing the edits list')
    return (ROOT/'prompts/safe-multiedit.txt').read_text(encoding='utf-8')+'\n\n'+guide


def messages(code,verification,offered,rejection,packet):
    user='<current_program>\n```rust\n'+code+'\n```\n</current_program>\n'
    user+='<verus_diagnostics>\n'+diagnostic(verification)+'\n</verus_diagnostics>\n'
    user+='<editable_sites>\n'+json.dumps(offered,ensure_ascii=False,indent=2)+'\n</editable_sites>\n'
    if rejection:user+='<previous_edit_rejection>\n'+rejection+'\n</previous_edit_rejection>\n'
    if packet:user+='<solver_internals>\n'+json.dumps(packet,ensure_ascii=False,indent=2)+'\n</solver_internals>\n'
    return [{'role':'system','content':repair_system()},{'role':'user','content':user}]


def identity():
    from localized_sft.evaluate import implementation
    from feedback_ladder.study import implementation as feedback_implementation
    prompt_files=[ROOT/'prompts/v4/system.txt',ROOT/'prompts/v4/initial.txt',ROOT/'baseline/prompts.py']
    return {**implementation(),**feedback_implementation(),
            **{p.relative_to(ROOT).as_posix():digest(p.read_bytes().replace(b'\r\n',b'\n')) for p in prompt_files},
            'scripts/run_verusbench_ladder_v2.py':digest(Path(__file__).read_bytes().replace(b'\r\n',b'\n'))}


def prepare(args):
    root=args.output;tasks=load_tasks(args.manifest)
    if Counter(t['category'] for t in tasks)!=Counter(CATEGORIES):raise ValueError('Expected official 150 tasks')
    config=copy.deepcopy(read_json(args.reference)['config'])
    if config.get('model')!='Qwen/Qwen2.5-Coder-14B-Instruct' or config.get('adapter'):raise ValueError('Expected untuned 14B')
    config.update(max_model_len=65536,max_tokens=4096,max_num_seqs=1,base_token_budget=24576,
                  complement_token_budget=16384,max_queries=3,max_quantifiers=50,max_instances_each=3,
                  max_unobserved_quantifiers=20,query_fragment_tokens=4096,behaviour_policy='annotate',
                  rope_scaling={'rope_type':'yarn','factor':2.,'original_max_position_embeddings':32768})
    config.pop('system_prompt_text',None)
    plan={'config':config,'seeds':list(SEEDS),'arms':list(ARMS),'implementation':identity(),
          'tools':tool_hashes(),'tasks':[{k:t[k] for k in ('id','category','sha256')} for t in tasks],
          'repair_system':repair_system(),'protocol':'verusbench-ladder-v2-historical-prompts',
          'initial_prompt_template':initial_messages('PROGRAM_PLACEHOLDER'),'scope':'150 tasks; shared full-file proposal per seed; two multi-edit repairs per arm; no adapter'}
    if (root/'manifest.json').exists():
        if read_json(root/'manifest.json')!=plan:raise ValueError('Prepared protocol changed; use a new output')
    for task in tasks:
        target=root/'inputs'/task['id']/'original.rs';raw=Path(task['file']).read_bytes()
        if target.exists() and target.read_bytes()!=raw:raise ValueError('Frozen input changed')
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    write_json(root/'manifest.json',plan)
    write_text(root/'prompts/initial-system.txt',initial_messages('')[0]['content'])
    write_text(root/'prompts/repair-system.txt',repair_system())


def verify(checker,folder,code):
    write_text(folder/'candidate.rs',code)
    if not (folder/'verification.json').exists():
        value=checker.verify(folder/'candidate.rs')
        if value.get('error_type')=='verifier_error':raise RuntimeError('Verifier infrastructure failure')
        write_json(folder/'verification.json',value)
    return read_json(folder/'verification.json')


def call(engine,config,folder,prompt,seed):
    request={'messages':prompt,'seed':seed}
    if (folder/'request.json').exists() and read_json(folder/'request.json')!=request:raise ValueError('Saved request changed')
    write_json(folder/'request.json',request)
    if not (folder/'response.json').exists():write_json(folder/'response.json',engine.generate(prompt,config,seed))
    return read_json(folder/'response.json')


def gate(original,code,folder):
    result=preservation(original,code,folder,os.environ['LYNETTE_BIN'])
    write_json(folder/'integrity.json',result)
    return result


def run(args):
    root=args.output;plan=read_json(root/'manifest.json')
    if plan['implementation']!=identity() or plan['tools']!=tool_hashes():raise ValueError('Code/tools changed; preserve output and use a new directory')
    for task in plan['tasks']:
        if digest((root/'inputs'/task['id']/'original.rs').read_bytes())!=task['sha256']:raise ValueError('Frozen source changed')
    config=plan['config'];checker=verifier('verusbench');engine=LocalVLLM(config)
    import fcntl
    lockpath=root/f'seed-{args.seed}/.lock';lockpath.parent.mkdir(parents=True,exist_ok=True)
    with lockpath.open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for i,task in enumerate(plan['tasks']):
            key=task['id'];base=root/f'seed-{args.seed}';shared=base/'shared'/key
            original=(root/'inputs'/key/'original.rs').read_text(encoding='utf-8')
            if not (shared/'result.json').exists():
                prompt=initial_messages(original)
                from scope_ablation.study import count
                if count(engine.tokenizer,prompt)+config['max_tokens']>config['max_model_len']:raise ValueError('Initial program exceeds context')
                response=call(engine,config,shared,prompt,args.seed+i*10)
                code=extract_code(response['text'],False)
                integrity=gate(original,code,shared) if code.strip() else {'status':'invalid'}
                value=verify(checker,shared,code) if integrity['status']=='valid' else None
                write_json(shared/'result.json',{'status':'initial_success' if value and value['success'] else 'eligible' if value else 'initial_rejected',
                    'success':bool(value and value['success']),
                    'no_effect':tokens(original)==tokens(code),'truncated':response.get('truncated',False),
                    'input_tokens':response.get('input_tokens'),'output_tokens':response.get('output_tokens')})
            initial=read_json(shared/'result.json')
            for arm in ARMS:
                target=base/arm/key
                if (target/'task.json').exists():continue
                if initial['status']!='eligible':
                    write_json(target/'task.json',{'id':key,'status':initial['status'],'initial_success':initial['success'],'attempts':[]});continue
                current=(shared/'candidate.rs').read_text(encoding='utf-8');value=read_json(shared/'verification.json')
                state=shared;rejection=None;attempts=[]
                for n in (2,3):
                    folder=target/f'proposal_{n:02d}'
                    if not (folder/'result.json').exists():
                        started=time.perf_counter()
                        try:offered=regions(current)
                        except ValueError:offered=[]
                        result={'proposal':n,'success':False,'accepted':False}
                        if not offered:result.update(category='editor_unavailable',error='No parseable editable regions')
                        else:
                            packet=None;collection={}
                            if arm!='A0':
                                cache=state/'ladder-full.json'
                                if not cache.exists():
                                    context=source_context(current,value);collect(state,context,engine.tokenizer,config)
                                    reader=Folder(state);assets=Assets(reader,key,'',engine.tokenizer)
                                    full,audit=build(reader,'',context,assets,engine.tokenizer,config)
                                    write_json(cache,{'full':full,'collection':audit})
                                saved=read_json(cache);packet=derive(saved['full'],arm);collection=saved['collection']
                            packet,prompt,budget=fit_packet(packet,lambda p:messages(current,value,offered,rejection,p),engine.tokenizer,config)
                            write_json(folder/'exposure.json',{'packet':packet,'collection':collection,'budget':budget})
                            result['feedback_seconds']=time.perf_counter()-started
                            if not budget['serviceable']:result.update(category='context_budget',error='Conventional prompt exceeds context')
                            else:
                                response=call(engine,config,folder,prompt,args.seed+i*10+n-1)
                                result.update({k:response[k] for k in ('input_tokens','output_tokens','truncated','inference_seconds')})
                                result['exposed']=bool(packet and packet.get('base',{}).get('queries'))
                                try:changed=apply(current,response['text'],offered)
                                except ValueError as error:result.update(category=getattr(error,'category','editor_error'),error=str(error))
                                else:
                                    integrity=gate(original,changed,folder)
                                    if integrity['status']!='valid':result.update(category='integrity_'+integrity['status'],error=str(integrity))
                                    else:
                                        started=time.perf_counter();v=verify(checker,folder,changed)
                                        result.update(accepted=True,success=bool(v['success']),category='success' if v['success'] else v['error_type'],verification_seconds=time.perf_counter()-started)
                        write_json(folder/'result.json',result)
                    result=read_json(folder/'result.json');attempts.append(result)
                    if result['success']:break
                    if result['accepted']:
                        current=(folder/'candidate.rs').read_text(encoding='utf-8');value=read_json(folder/'verification.json');state=folder;rejection=None
                    else:rejection=str(result.get('category'))+': '+str(result.get('error'))
                write_json(target/'task.json',{'id':key,'status':'eligible','initial_success':False,'attempts':attempts})
                print(args.seed,arm,key,any(a['success'] for a in attempts),flush=True)
            report(root)


def report(root):
    plan=read_json(root/'manifest.json');summary={}
    for seed in SEEDS:
        summary[str(seed)]={}
        for arm in ARMS:
            rows=[read_json(root/f'seed-{seed}'/arm/t['id']/'task.json') for t in plan['tasks'] if (root/f'seed-{seed}'/arm/t['id']/'task.json').exists()]
            attempts=[a for r in rows for a in r['attempts']]
            summary[str(seed)][arm]={'completed':len(rows),'expected':150,'initial_success':sum(r['initial_success'] for r in rows),
                'through_proposal':{str(n):sum(r['initial_success'] or any(a['success'] and a['proposal']<=n for a in r['attempts']) for r in rows) for n in (1,2,3)},
                'statuses':dict(Counter(r['status'] for r in rows)),'outcomes':dict(Counter(a['category'] for a in attempts)),
                'additional_repairs':sum(any(a['success'] for a in r['attempts']) for r in rows),
                'truncated':sum(a.get('truncated',False) for a in attempts),'exposed_attempts':sum(a.get('exposed',False) for a in attempts)}
    initial={}
    for seed in SEEDS:
        saved=[read_json(root/f'seed-{seed}/shared'/t['id']/'result.json') for t in plan['tasks']
               if (root/f'seed-{seed}/shared'/t['id']/'result.json').exists()]
        initial[str(seed)]={'completed':len(saved),'statuses':dict(Counter(r['status'] for r in saved)),
                            'no_effect':sum(r.get('no_effect',False) for r in saved),
                            'truncated':sum(r.get('truncated',False) for r in saved)}
    write_json(root/'comparison.json',{'scope':plan['scope'],'by_seed':summary,'initial_generation':initial})
    lines=['# VerusBench: shared generation and two multi-edit repairs','','| Seed | Arm | Completed | Through 1 | Through 2 | Through 3 |','|---|---|---|---|---|---|']
    for seed,arms in summary.items():
        for arm,s in arms.items():lines.append('| '+' | '.join(map(str,[seed,arm,f'{s["completed"]}/150',*[s['through_proposal'][str(n)] for n in (1,2,3)]]))+' |')
    write_text(root/'comparison.md','\n'.join(lines)+'\n')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['prepare','run','report'])
    p.add_argument('--output',type=Path,default=Path('results/verusbench-feedback-ladder150-v2'))
    p.add_argument('--manifest',type=Path,default=Path('data/manifest.json'))
    p.add_argument('--reference',type=Path,default=Path('results/solver-needs-feedback-ladder462/inputs/manifest.json'))
    p.add_argument('--seed',type=int,choices=SEEDS)
    args=p.parse_args();args.output=args.output.resolve()
    if args.command=='prepare':prepare(args)
    elif args.command=='report':report(args.output)
    elif args.seed is None:p.error('run requires --seed')
    else:run(args)


if __name__=='__main__':main()
