"""Four one-component diagnostics around the historical Base24k + complement16k."""
import argparse
import copy
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from baseline.prompts import ROOT
from baseline.storage import digest, read_json, write_json
from solver_needs_study.actions import EMPTY
from scope_ablation import study as scope
from feedback_diagnostics.source import Source
from feedback_diagnostics.tokenizer import Tokenizer
from feedback_diagnostics.study import count
from .assets import Assets
from .transforms import ARMS, variants, reselect, inline, add_fragments, add_scope

DEFAULT_OUTPUT=ROOT/'results/solver-needs-packet-components462'


def implementation():
    from feedback_diagnostics.study import implementation as dependencies
    paths=list(Path(__file__).parent.glob('*.py'))+[Path(__file__).with_name('prompt.txt')]
    return {**dependencies(),**{p.relative_to(ROOT).as_posix():digest(p.read_bytes().replace(b'\r\n',b'\n')) for p in paths}}


def messages(case,code,verification,action,history,context,packet,arm):
    from feedback_controls.study import messages as legacy
    return legacy(case,code,verification,action,history,context,packet=packet)


def initial_packet(inputs,key,arm):
    return read_json(inputs/'packets'/f'{key}.json')[arm]


def validate(inputs,code=True):
    plan=read_json(inputs/'manifest.json')
    if plan['ids']!=scope.selected_ids():raise ValueError('Expected the same 462 frozen IDs')
    if code and plan['implementation']!=implementation():raise ValueError('Code changed; preserve this checkout or use another output')
    for name,sha in plan['files'].items():
        path=(inputs/name).resolve()
        if not path.is_relative_to(inputs.resolve()) or digest(path.read_bytes())!=sha:raise ValueError('Frozen input changed: '+name)
    return plan


def ensure_fits(tokenizer,prompt,config,label,reserve=0):
    n=count(tokenizer,prompt)
    # Independently verify the exact final chat serialization.
    if n!=scope.count(tokenizer,prompt):raise ValueError('Tokenizer count mismatch: '+label)
    if n+config['max_tokens']+reserve>config['max_model_len']:
        raise ValueError(f'Context overflow for {label}: input={n}, output={config["max_tokens"]}, headroom={reserve}, context={config["max_model_len"]}. No core content was removed. Use a larger common --context and a new output.')
    return n


def prepare(args):
    output=args.output/'inputs';output.mkdir(parents=True,exist_ok=True)
    if (output/'manifest.json').exists():
        plan=validate(output)
        if plan['config']['max_model_len']!=args.context:raise ValueError('Prepared context differs; use another output')
        print('Reusing complete preparation',flush=True);return
    tokenizer=Tokenizer(args.tokenizer)
    with Source(args.reference) as reference,Source(args.old_source,legacy=True) as old:
        ref=reference.manifest;oldplan=old.manifest;ids=scope.selected_ids()
        if ref['ids']!=ids:raise ValueError('Reference must contain all 462 tasks')
        if ref['source_manifest_sha256']!=digest(old.manifest_bytes):raise ValueError('Historical source differs from the reference receipt')
        config=copy.deepcopy(ref['config']);old_config=copy.deepcopy(oldplan['config'])
        for field in ('model','model_revision','temperature','top_p','top_k'):
            if old_config.get(field)!=config.get(field):raise ValueError('Inference setting differs: '+field)
        for field,value in [('internals_token_budget',24576),('complement_token_budget',16384),('max_quantifiers',50),('max_instances_each',3),('max_queries',3)]:
            if old_config.get(field)!=value:raise ValueError('Unexpected historical package: '+field)
        config.update(model='Qwen/Qwen2.5-Coder-14B-Instruct',max_model_len=args.context,max_tokens=4096,max_attempts=3,gpu_memory_utilization=args.gpu_memory_utilization,
            context_overflow_policy='trim_internals_then_skip_unserviceable_task',
            rope_scaling={'rope_type':'yarn','factor':2.0 if args.context<=65536 else 3.0,'original_max_position_embeddings':32768})
        old_config.update(max_model_len=args.context,max_tokens=4096,max_attempts=3,seed=config['seed'])
        receipt={'ids':ids,'config':config,'old_config':old_config,'tools':ref['tools'],'implementation':implementation(),
            'reference_manifest_sha256':digest(reference.manifest_bytes),'old_manifest_sha256':digest(old.manifest_bytes),
            'tokenizer_sha256':digest(args.tokenizer.read_bytes()),'initial_history_headroom':args.headroom}
        identity=output/'preparation-identity.json'
        if identity.exists() and read_json(identity)!=receipt:raise ValueError('Partial preparation differs; use another output')
        write_json(identity,receipt)
        legend=Path(__file__).with_name('prompt.txt').read_text(encoding='utf-8')

        def one(key):
            done=output/'prepared'/f'{key}.json'
            if done.exists():return key,'reused'
            case=reference.read('cases/'+key+'.json');historical=old.read('cases/'+key+'.json')
            for field in ('code','task','conventional_template'):
                if case[field]!=historical[field]:raise ValueError('Frozen candidate/template differs: '+key+'/'+field)
            case['system']=case['system'].replace('FOUR total proposals','THREE total proposals')+'\n\n'+legend
            packet=old.read('packets/'+key+'.json') if old.exists('packets/'+key+'.json') else None
            command=historical.get('verification',{}).get('command',[])
            extra=Path(command[1]).parent/'solver' if len(command)>1 else None
            assets=Assets(reference,key,'initial/'+key,tokenizer,extra_solver=extra)
            packets,audits=variants(packet,assets,case['initial_context'],tokenizer)
            lengths={}
            for arm in ARMS:
                from .budget import fit_packet
                prompt=messages(case,case['code'],case['verification'],EMPTY,[],case['initial_context'],packets[arm],arm)
                lengths[arm]=scope.count(tokenizer,prompt)
                _,_,budget=fit_packet(packets[arm],lambda p:messages(case,case['code'],case['verification'],EMPTY,[],case['initial_context'],p,arm),tokenizer,config)
                audits[arm]['context_budget']=budget
            write_json(output/'cases'/f'{key}.json',case)
            write_json(output/'packets'/f'{key}.json',packets)
            write_json(done,{'id':key,'old_packet_sha256':digest(json.dumps(packet,sort_keys=True,ensure_ascii=False).encode()),
                'initial_input_tokens':lengths,'selection':audits})
            return key,'prepared'
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures=[pool.submit(one,key) for key in ids]
            try:
                for n,future in enumerate(as_completed(futures),1):
                    key,status=future.result();print(status,n,'/462',key,flush=True)
            except BaseException:
                for future in futures:future.cancel()
                raise
        plan={**receipt,'scope':'462 frozen failures; four changes to the historical Base24k + complement16k; common prompt, seed, slot/catalogue/NLA acceptance; three proposals',
            'arms':list(ARMS),'reference':str(reference.path),'old_source':str(old.path),
            'policies':{'new_selector':'Scope behaviour/relevance/activity order; legacy layout, 50x3 and base24k; old unobserved formulas preserved',
                'query_fragment':'unchanged historical packet plus last active assertion, at most 4096 tokens/query, hash matched',
                'inline_counts':'historical profile entries moved beside their exact base formulas',
                'scope_metrics':'unchanged historical packet plus Scope aggregate/per-formula metrics; original instance sampling'},
            'historical_comparisons_only':True,'new_selector_pool':'saved outcome-concordant reference replay for the same query SHA; historical samples preferred on unique structural matches'}
        prepared=[read_json(output/'prepared'/f'{k}.json') for k in ids]
        summary={'context':args.context,'output_reservation':4096,'initial_history_headroom':args.headroom,'arms':{}}
        for arm in ARMS:
            values=[r['initial_input_tokens'][arm] for r in prepared]
            summary['arms'][arm]={'min_input_tokens':min(values),'max_input_tokens':max(values),
                'mean_input_tokens':sum(values)/len(values),'minimum_remaining_after_output':args.context-4096-max(values)}
        summary['missing_query_fragments']=[{'task':r['id'],**q} for r in prepared for q in r['selection']['query_fragment']['missing']]
        summary['scope_unmatched_groups']=sum(r['selection']['scope_metrics']['missing_groups'] for r in prepared)
        write_json(output/'preparation-summary.json',summary)
        plan['files']={p.relative_to(output).as_posix():digest(p.read_bytes()) for p in output.rglob('*') if p.is_file() and p.name!='manifest.json'}
        write_json(output/'manifest.json',plan)
        print('Preparation complete: saved evidence only; no inference, Verus or replay.',flush=True)


class Folder:
    def __init__(self,root):self.root=root
    def exists(self,name):return (self.root/name).exists()
    def raw(self,name):return (self.root/name).read_bytes()
    def read(self,name):return json.loads(self.raw(name))


def refreshed(folder,case,code,verification,action,history,context,tokenizer,plan,arm):
    from solver_needs_study.feedback import internals
    def builder(c,v,a,ctx,p,h,**kw):
        return messages(case,c,v,a,h,ctx,{'base':p,'complement':kw.get('complement')},arm)
    result=internals(folder,code,verification,action,history,tokenizer,plan['old_config'],saved_context=context,
        message_builder=builder,feedback_name='component-legacy-feedback.json')
    packet={'base':result['internals'],'complement':result.get('complement')}
    if arm=='inline_counts':return inline(packet)
    if arm in ('new_selector','scope_metrics'):
        from feedback_diagnostics.collect import collect
        collect(folder,context,tokenizer,plan['config'])
    assets=Assets(Folder(folder),case['task'].get('id',''),'',tokenizer)
    if arm=='new_selector':return reselect(packet,assets,context,tokenizer)
    if arm=='query_fragment':return add_fragments(packet,assets)
    return add_scope(packet,assets)


def report(args):
    from feedback_diagnostics.study import report as legacy_report
    # The reporter iterates the explicit requested arm. It does not validate current code.
    if args.arm:
        legacy_report(args)
        path=args.output/args.arm/'comparison.json';data=read_json(path);s=data['summaries'][args.arm]
        plan=read_json(args.output/'inputs/manifest.json')
        tasks=[read_json(args.output/args.arm/key/'task.json') for key in plan['ids'] if (args.output/args.arm/key/'task.json').exists()]
        attempts=[a for t in tasks for a in t['attempts']]
        s['internals_trimmed_attempts']=sum(bool(a.get('context_trimmed')) for a in attempts)
        s['context_unserviceable_tasks']=sum(any(a['error_type']=='context_without_internals_too_large' for a in t['attempts']) for t in tasks)
        s['model_calls']=sum(a.get('model_called',True) for a in attempts)
        write_json(path,data)
        return
    from types import SimpleNamespace
    from baseline.storage import write_text
    summaries={}
    for arm in ARMS:
        report(SimpleNamespace(output=args.output,arm=arm))
        summaries.update(read_json(args.output/arm/'comparison.json')['summaries'])
    plan=read_json(args.output/'inputs/manifest.json')
    write_json(args.output/'comparison.json',{'scope':plan['scope'],'summaries':summaries,'context':plan['config']['max_model_len'],
        'complete':all(s['completed']==len(plan['ids']) for s in summaries.values()),'actual_proposals':3})
    lines=['# Solver Needs: packet components','','| Arm | Completed | Through 1 | Through 2 | Through 3 |','|---|---|---|---|---|']
    for arm,s in summaries.items():lines.append(f'| {arm} | {s["completed"]}/{len(plan["ids"])} | '+' | '.join(str(s['through_proposal'][str(n)]) for n in (1,2,3))+' |')
    write_text(args.output/'comparison.md','\n'.join(lines)+'\n')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=('prepare','adapt','check','run','report'))
    p.add_argument('--reference',type=Path,default=ROOT/'results/solver-needs-scope-ablation462')
    p.add_argument('--old-source',type=Path,default=ROOT/'data/solver-needs-feedback-controls462')
    p.add_argument('--output',type=Path,default=DEFAULT_OUTPUT)
    p.add_argument('--tokenizer',type=Path,default=ROOT/'.cluster/aux-tokenizer/tokenizer.json')
    p.add_argument('--workers',type=int,default=2)
    p.add_argument('--context',type=int,choices=(65536,),default=65536)
    p.add_argument('--headroom',type=int,default=4096)
    p.add_argument('--arm',choices=ARMS)
    p.add_argument('--reuse-inputs',type=Path)
    p.add_argument('--gpu-memory-utilization',type=float,default=.95)
    args=p.parse_args();args.output=args.output.resolve()
    if not .80<=args.gpu_memory_utilization<=.97:p.error('GPU memory utilization must be between 0.80 and 0.97')
    if args.command=='prepare':
        if not 1<=args.workers<=8 or args.headroom<0:p.error('Invalid workers/headroom')
        prepare(args)
    elif args.command=='adapt':
        if args.reuse_inputs is None:p.error('adapt requires --reuse-inputs SOURCE_STUDY')
        from .adapt import adapt
        adapt(args)
    elif args.command=='check':validate(args.output/'inputs');print('Frozen packet-component inputs: OK')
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
