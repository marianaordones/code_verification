"""Six nested feedback arms, two seeds, 462 fixed Solver Needs candidates."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor,as_completed
import copy
import json
from pathlib import Path

from baseline.prompts import ROOT
from baseline.storage import digest,read_json,write_json,write_text
from feedback_diagnostics.source import Source
from feedback_diagnostics.tokenizer import Tokenizer
from scope_ablation import study as scope
from solver_needs_study.actions import EMPTY
from packet_components.assets import Assets
from .packets import ARMS,build,derive
from .budget import fit_packet

DEFAULT_OUTPUT=ROOT/'results/solver-needs-feedback-ladder462'


class Folder:
    def __init__(self,root):self.root=root
    def exists(self,name):return (self.root/name).exists()
    def raw(self,name):return (self.root/name).read_bytes()
    def read(self,name):return json.loads(self.raw(name))


def implementation():
    from feedback_diagnostics.study import implementation as dependencies
    files=[*Path(__file__).parent.glob('*.py'),Path(__file__).parent/'prompts/system.txt',
        ROOT/'packet_components/assets.py']
    return {**dependencies(),**{p.relative_to(ROOT).as_posix():digest(p.read_bytes().replace(b'\r\n',b'\n')) for p in files}}


def messages(case,code,verification,action,history,context,packet,arm):
    from feedback_controls.study import messages as legacy
    return legacy(case,code,verification,action,history,context,packet=packet)


def validate(inputs,code=True):
    plan=read_json(inputs/'manifest.json')
    if plan['ids']!=scope.selected_ids():raise ValueError('Expected all 462 fixed IDs')
    if code and plan['implementation']!=implementation():raise ValueError('Code/prompt changed; use a new output and preserve completed jobs')
    for name,sha in plan['files'].items():
        path=(inputs/name).resolve()
        if not path.is_relative_to(inputs.resolve()) or digest(path.read_bytes())!=sha:raise ValueError('Frozen input changed: '+name)
    return plan


def prepare(args):
    inputs=args.output/'inputs';inputs.mkdir(parents=True,exist_ok=True)
    if (inputs/'manifest.json').exists():
        plan=validate(inputs)
        if plan['seeds']!=args.seeds or plan['config']['gpu_memory_utilization']!=args.gpu_memory_utilization:
            raise ValueError('Prepared seeds/GPU memory setting differ; use a new output')
        print('Reusing completed preparation',flush=True);return
    tokenizer=Tokenizer(args.tokenizer)
    with Source(args.reference) as source:
        ids=scope.selected_ids();ref=source.manifest
        if ref['ids']!=ids:raise ValueError('Reference does not contain the same 462 tasks')
        config=copy.deepcopy(ref['config'])
        if config.get('model')!='Qwen/Qwen2.5-Coder-14B-Instruct':raise ValueError('Expected untuned Qwen2.5-Coder-14B-Instruct')
        if config.get('adapter'):raise ValueError('This is an untuned-model study')
        config.update(max_model_len=65536,max_tokens=4096,max_attempts=3,max_num_seqs=1,
            gpu_memory_utilization=args.gpu_memory_utilization,max_queries=3,max_quantifiers=50,
            max_instances_each=3,max_unobserved_quantifiers=20,base_token_budget=24576,complement_token_budget=16384,
            query_fragment_tokens=4096,behaviour_policy='annotate',
            context_overflow_policy='trim_internals_then_continue',
            rope_scaling={'rope_type':'yarn','factor':2.0,'original_max_position_embeddings':32768})
        config.pop('system_prompt_text',None)
        system=Path(__file__).with_name('prompts').joinpath('system.txt').read_text(encoding='utf-8')
        identity={'ids':ids,'seeds':args.seeds,'config':config,'tools':ref['tools'],'implementation':implementation(),
            'reference_manifest_sha256':digest(source.manifest_bytes),'tokenizer_sha256':digest(args.tokenizer.read_bytes())}
        marker=inputs/'preparation-identity.json'
        if marker.exists() and read_json(marker)!=identity:raise ValueError('Partial preparation changed; use a new output')
        write_json(marker,identity)
        def one(key):
            done=inputs/'prepared'/f'{key}.json'
            if done.exists():return key,'reused'
            case=source.read('cases/'+key+'.json');case['system']=system
            assets=Assets(source,key,'initial/'+key,tokenizer)
            full,audit=build(source,'initial/'+key,case['initial_context'],assets,tokenizer,config)
            lengths={};budgets={}
            for arm in ARMS:
                packet=derive(full,arm)
                _,_,budget=fit_packet(packet,lambda p:messages(case,case['code'],case['verification'],EMPTY,[],case['initial_context'],p,arm),tokenizer,config)
                lengths[arm]=budget['input_tokens_after'];budgets[arm]=budget
            write_json(inputs/'cases'/f'{key}.json',case)
            write_json(inputs/'full'/f'{key}.json',full)
            write_json(done,{'id':key,'collection':audit,'initial_input_tokens':lengths,'initial_context_budget':budgets})
            return key,'prepared'
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures=[pool.submit(one,key) for key in ids]
            try:
                for n,future in enumerate(as_completed(futures),1):
                    key,status=future.result();print(status,n,'/462',key,flush=True)
            except BaseException:
                for future in futures:future.cancel()
                raise
        plan={**identity,'scope':'462 fixed Solver Needs failures; six nested content arms; identical prompt/actions and three proposals per task/arm/seed',
            'arms':list(ARMS),'reference':str(source.path),'initial_evidence_shared_across_seeds':True,
            'selection_policy':'same selected superset; arm derivation before independent audited context fitting; no token-space refilling',
            'measurement':'feedback exposure ablation, not a collection-cost ablation; selector may use hidden events/metrics',
            'initial_content_source':'saved Scope reference inputs, including their callback inventory; not the historical old complement',
            'behaviour_encoding':'nonempty lists only; possible_ prefix preserves suspicious detections'}
        rows=[read_json(inputs/'prepared'/f'{key}.json') for key in ids]
        write_json(inputs/'preparation-summary.json',{'tasks':len(ids),'seeds':args.seeds,'arms':{
            arm:{'max_input_tokens':max(r['initial_input_tokens'][arm] for r in rows),
                'trimmed_initial_cases':sum(r['initial_context_budget'][arm]['trimmed'] for r in rows),
                'unserviceable_initial_cases':sum(not r['initial_context_budget'][arm]['serviceable'] for r in rows)} for arm in ARMS}})
        plan['files']={p.relative_to(inputs).as_posix():digest(p.read_bytes()) for p in inputs.rglob('*') if p.is_file() and p.name!='manifest.json'}
        write_json(inputs/'manifest.json',plan)
        print('Prepared once for all arms/seeds. No inference, Verus, or new replay executed.',flush=True)


def initial_packet(inputs,key,arm):return derive(read_json(inputs/'full'/f'{key}.json'),arm)


def refreshed(folder,case,code,verification,action,history,context,tokenizer,plan,arm):
    if arm=='A0':return None,{'availability':'withheld_by_design','new_replay':False}
    cache=folder/'ladder-feedback-full.json'
    if cache.exists():saved=read_json(cache)
    else:
        from feedback_diagnostics.collect import collect
        collect(folder,context,tokenizer,plan['config'])
        reader=Folder(folder);assets=Assets(reader,case['task'].get('id',''),'',tokenizer)
        full,audit=build(reader,'',context,assets,tokenizer,plan['config'])
        saved={'full':full,'collection':audit};write_json(cache,saved)
    return derive(saved['full'],arm),saved['collection']


def report(args):
    inputs=args.output/'inputs';plan=read_json(inputs/'manifest.json');all_summaries={}
    for seed in ([args.seed] if args.seed is not None else plan['seeds']):
        summaries={}
        for arm in ([args.arm] if args.arm else ARMS):
            root=args.output/f'seed-{seed}'/arm
            tasks=[read_json(root/key/'task.json') for key in plan['ids'] if (root/key/'task.json').exists()]
            attempts=[a for t in tasks for a in t['attempts']];solved=[t['id'] for t in tasks if t['success']]
            summaries[arm]={'expected':len(plan['ids']),'completed':len(tasks),'solved':len(solved),'solved_ids':solved,
                'through_proposal':{str(n):sum(any(a['success'] and a['attempt']<=n for a in t['attempts']) for t in tasks) for n in (1,2,3)},
                'by_category':dict(Counter(read_json(inputs/'cases'/f'{key}.json')['paper_label'] for key in solved)),
                'errors':dict(Counter(a['error_type'] for a in attempts)),
                'edit_errors':dict(Counter(a['edit_error'] for a in attempts if a.get('edit_error'))),
                'missing':[key for key in plan['ids'] if not (root/key/'task.json').exists()],
                'model_calls':sum(a.get('model_called',True) for a in attempts),
                'internals_trimmed_attempts':sum(bool(a.get('context_trimmed')) for a in attempts),
                'context_unserviceable_tasks':sum(any(a['error_type']=='context_without_internals_too_large' for a in t['attempts']) for t in tasks),
                'nla_enabled_attempts':sum(bool(a.get('nla_enabled')) for a in attempts),
                'attempts_with_behaviour_labels':sum(bool(a.get('exposure_counts',{}).get('behaviour_groups')) for a in attempts),
                'exposure_totals':{k:sum(a.get('exposure_counts',{}).get(k,0) for a in attempts) for k in ('groups','instances','unobserved_formulas','query_fragments','behaviour_groups')},
                **{k:sum(a.get(k,0) for a in attempts) for k in ('input_tokens','output_tokens','inference_seconds','feedback_seconds','verification_seconds','truncated')}}
        all_summaries[str(seed)]=summaries
        destination=args.output/f'seed-{seed}'/(args.arm or '')
        write_json(destination/'comparison.json',{'scope':plan['scope'],'seed':seed,'summaries':summaries,
            'complete':all(s['completed']==len(plan['ids']) for s in summaries.values())})
        if args.arm:
            s=summaries[args.arm]
            write_text(destination/'comparison.md',f'# Solver Needs: {args.arm}, seed {seed}\n\n'
                '| Completed | Through 1 | Through 2 | Through 3 | Trimmed |\n|---|---|---|---|---|\n'
                +f'| {s["completed"]}/{s["expected"]} | '+ ' | '.join(str(s['through_proposal'][str(n)]) for n in (1,2,3))
                +f' | {s["internals_trimmed_attempts"]} |\n')
    if args.arm:return
    lines=['# Solver Needs: six feedback arms','','| Seed | Arm | Completed | Through 1 | Through 2 | Through 3 | Trimmed |',
        '|---|---|---|---|---|---|---|']
    for seed,summaries in all_summaries.items():
        for arm,s in summaries.items():lines.append(f'| {seed} | {arm} | {s["completed"]}/{s["expected"]} | '+' | '.join(str(s['through_proposal'][str(n)]) for n in (1,2,3))+f' | {s["internals_trimmed_attempts"]} |')
    destination=args.output if args.seed is None else args.output/f'seed-{args.seed}'
    write_text(destination/'comparison.md','\n'.join(lines)+'\n')
    write_json(destination/'comparison.json',{'scope':plan['scope'],'by_seed':all_summaries,
        'complete':all(s['completed']==s['expected'] for ss in all_summaries.values() for s in ss.values()),
        'note':'Seeds repeat the same tasks; do not treat them as independent new benchmark tasks.'})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=('prepare','check','run','report'))
    p.add_argument('--reference',type=Path,default=ROOT/'results/solver-needs-scope-ablation462')
    p.add_argument('--output',type=Path,default=DEFAULT_OUTPUT)
    p.add_argument('--tokenizer',type=Path,default=ROOT/'.cluster/aux-tokenizer/tokenizer.json')
    p.add_argument('--workers',type=int,default=2)
    p.add_argument('--seeds',type=int,nargs='+',default=[20261018,20261228])
    p.add_argument('--seed',type=int)
    p.add_argument('--arm',choices=ARMS)
    p.add_argument('--gpu-memory-utilization',type=float,default=.95)
    args=p.parse_args();args.output=args.output.resolve()
    if not 1<=args.workers<=8 or not .8<=args.gpu_memory_utilization<=.97:p.error('Invalid worker/GPU utilization setting')
    if len(args.seeds)!=len(set(args.seeds)) or any(x<0 or x>2**32-4 for x in args.seeds):p.error('Seeds must be unique valid generation seeds')
    if args.command=='prepare':prepare(args)
    elif args.command=='check':
        plan=validate(args.output/'inputs')
        if args.seed is not None and args.seed not in plan['seeds']:p.error('Seed was not prepared')
        print('Six-arm frozen inputs: OK')
    elif args.command=='report':report(args)
    else:
        if args.arm is None or args.seed is None:p.error('run requires --arm and --seed')
        import fcntl
        root=args.output/f'seed-{args.seed}'/args.arm;root.mkdir(parents=True,exist_ok=True)
        with (root/'.run.lock').open('w') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            from .runner import run
            run(args)


if __name__=='__main__':main()
