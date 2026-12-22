"""Four-arm ablation on all 462 frozen Solver Needs IDs."""
import argparse
from collections import Counter
import copy
import json
import os
from pathlib import Path
import time

from baseline.prompts import ROOT
from baseline.storage import digest, read_json, write_json, write_text
from baseline.integrity import tokens
from repair_study.relevance import source_context
from solver_needs_study.actions import EMPTY, parse_response, render
from solver_needs_study.verify import StudyVerifier
from .selection import ARMS, build_packets
from .collect import collect

DEFAULT_SOURCE=ROOT/'data/solver-needs-feedback-controls462'
DEFAULT_OUTPUT=ROOT/'results/solver-needs-scope-ablation462'
SELECTION_FILES=('configs/solver-needs-tasks100.json','configs/solver-needs-tasks-remaining362.json')


def selected_ids():
    selections=[read_json(ROOT/name) for name in SELECTION_FILES]
    if selections[0]['revision']!=selections[1]['revision']:
        raise ValueError('Selection revisions differ')
    first,remaining=[s['ids'] for s in selections]
    ids=first+remaining
    if len(first)!=100 or len(remaining)!=362 or len(ids)!=462 or len(set(ids))!=462:
        raise ValueError('Expected the original 100 plus 362 disjoint remaining IDs')
    return ids


def implementation():
    paths=[*Path(__file__).parent.glob('*.py'),Path(__file__).parent/'prompt.txt',
        ROOT/'solver_needs_study/actions.py',ROOT/'solver_needs_study/verify.py',
        ROOT/'repair_study/relevance.py',ROOT/'baseline/integrity.py',
        ROOT/'baseline/inference.py',ROOT/'baseline/obligation.py',ROOT/'diagnostics/z3_probe.py',
        ROOT/'diagnostics/z3_feedback_pilot.py',ROOT/'diagnostics/z3_internals.py',
        ROOT/'tools/smt_scope_ablation_export/src/main.rs',ROOT/'tools/smt_scope_ablation_export/Cargo.toml',
        ROOT/'tools/smt_scope_ablation_export/Cargo.lock', ROOT/'prompts/solver-needs/system.txt']
    return {p.relative_to(ROOT).as_posix():digest(p.read_bytes().replace(b'\r\n',b'\n')) for p in paths}


def messages(case,code,verification,action,history,context,packet=None):
    from shuffled_internals.study import replace_tag
    text=case['conventional_template']
    fields={'current_program':code,'current_action':json.dumps(action,ensure_ascii=False),
        'verus_diagnostics':verification['stdout']+'\n'+verification['stderr'],
        'source_failure_context':json.dumps(context,ensure_ascii=False,indent=2),
        'attempt_history':json.dumps(history,ensure_ascii=False)}
    for key,value in fields.items(): text=replace_tag(text,key,value)
    ending='Return only the four-field JSON action.'
    if text.count(ending)!=1: raise ValueError('Expected the frozen four-field prompt template')
    block='' if packet is None else '<solver_internals>\n'+json.dumps(packet,ensure_ascii=False,indent=2)+'\n</solver_internals>\n'
    return [{'role':'system','content':case['system']},{'role':'user','content':text.replace(ending,block+ending)}]


def count(tokenizer,prompt):
    return len(tokenizer.apply_chat_template(prompt,tokenize=True,add_generation_prompt=True))


def packets_for(case,code,verification,action,history,context,evidence,tokenizer,config):
    def fits(packet):
        return count(tokenizer,messages(case,code,verification,action,history,context,packet))+config['max_tokens']<=config['max_model_len']
    if not fits(None): raise ValueError('Conventional prompt exceeds context')
    return build_packets(evidence,fits,config)


def tools():
    return {key:{'sha256':digest(Path(os.environ[env]).read_bytes())}
            for key,env in (('verus','VERUS_BIN'),('z3','Z3_BIN'))}


def validate(inputs,code=True):
    plan=read_json(inputs/'manifest.json')
    if code and plan['implementation']!=implementation():
        raise ValueError('Code/prompt changed: preserve this checkout or prepare a NEW output directory')
    if plan['ids']!=selected_ids(): raise ValueError('Expected all 462 frozen IDs in the selected order')
    for name,sha in plan['files'].items():
        path=(inputs/name).resolve()
        if not path.is_relative_to(inputs.resolve()) or digest(path.read_bytes())!=sha:
            raise ValueError('Frozen input changed: '+name)
    return plan


def prepare(args):
    inputs=args.output/'inputs'; inputs.mkdir(parents=True,exist_ok=True)
    if (inputs/'manifest.json').exists():
        validate(inputs); print('Frozen preparation already complete',flush=True); return
    source=args.source.resolve(); source_plan=read_json(source/'manifest.json')
    selection=selected_ids()
    total=len(selection)
    missing=[key for key in selection if not (source/'cases'/f'{key}.json').is_file()]
    if missing: raise ValueError(f'Source is missing {len(missing)} of 462 cases: '+', '.join(missing[:10]))
    config=copy.deepcopy(source_plan['config'])
    for key,expected in [('max_model_len',61440),('max_tokens',4096)]:
        if config[key]!=expected: raise ValueError('Historical token settings differ: '+key)
    for obsolete in ('internals_token_budget','complement_token_budget','advanced_token_budget',
                     'reuse_initial_events_required','shared_initial_events_required','replay_max_instances'):
        config.pop(obsolete,None)
    config.update(max_attempts=3,max_queries=3,max_quantifiers=50,max_instances_each=3,
        max_unobserved_quantifiers=20,query_fragment_tokens=4096,max_num_seqs=1,
        seed=args.seed,experiment='scope-ablation-four-arms',packet_budget_policy='global_prompt_only')
    from transformers import AutoTokenizer
    local=ROOT/'.cluster/models'/config['model'].split('/')[-1]/config['model_revision']
    tokenizer=AutoTokenizer.from_pretrained(str(local) if (local/'tokenizer_config.json').exists() else config['model'],
        **({} if (local/'tokenizer_config.json').exists() else {'revision':config['model_revision']}))
    system=(ROOT/'prompts/solver-needs/system.txt').read_text(encoding='utf-8').split('Optional Z3 internals:')[0]
    system=system.replace('at most FOUR total proposals','at most THREE total proposals')
    system+='\n'+(Path(__file__).parent/'prompt.txt').read_text(encoding='utf-8')
    checker=StudyVerifier(os.environ['VERUS_BIN'],os.environ['Z3_BIN'],config['verification_timeout'])
    preparation_identity={'implementation':implementation(),'config':config,'tools':tools(),
        'source_manifest_sha256':digest((source/'manifest.json').read_bytes()),'ids':selection}
    for name,value in preparation_identity['tools'].items():
        expected=source_plan.get('tools',{}).get(name,{}).get('sha256')
        if expected and expected!=value['sha256']:
            raise ValueError('Native tool differs from historical source: '+name)
    identity_path=inputs/'preparation-identity.json'
    if identity_path.exists() and read_json(identity_path)!=preparation_identity:
        raise ValueError('Partial preparation changed; use a new output directory')
    write_json(identity_path,preparation_identity)
    for index,key in enumerate(selection,1):
        done=inputs/'prepared'/f'{key}.json'
        if done.exists(): print('Reused',key,flush=True); continue
        print('Preparing',index,f'/{total}',key,flush=True)
        path=source/'cases'/f'{key}.json'
        expected=source_plan.get('files',{}).get('cases/'+key+'.json')
        if expected and digest(path.read_bytes().replace(b'\r\n',b'\n'))!=expected:
            raise ValueError('Source case changed: '+key)
        case=read_json(path); case['system']=system
        # Re-render the empty slot with the exact same permitted actions.
        if tokens(render(case['task'],EMPTY))!=tokens(case['code']):
            raise ValueError('Frozen candidate is not the empty-slot candidate: '+key)
        folder=inputs/'initial'/key; write_text(folder/'candidate.rs',case['code'])
        if (folder/'verification.json').exists(): checked=read_json(folder/'verification.json')
        else:
            checked=checker.verify(folder/'candidate.rs',capture=True)
            write_json(folder/'verification.json',checked)
        if checked['success'] or checked['error_type']=='verifier_error':
            raise ValueError('Initial candidate no longer an eligible failure: '+key)
        case['verification']=checked
        context=source_context(case['code'],checked); case['initial_context']=context
        write_json(inputs/'cases'/f'{key}.json',case)
        evidence=collect(folder,context,tokenizer,config)
        packets,audit=packets_for(case,case['code'],checked,EMPTY,[],context,evidence,tokenizer,config)
        write_json(inputs/'packets'/f'{key}.json',packets)
        lengths={arm:count(tokenizer,messages(case,case['code'],checked,EMPTY,[],context,packet))
                 for arm,packet in packets.items()}
        write_json(done,{'id':key,'selection':audit,'initial_input_tokens':lengths,
                         'evidence_available':bool(evidence['queries'])})
        print('Prepared',index,f'/{total}',key,'groups',audit['selected_groups'],flush=True)
    plan={**preparation_identity,'scope':f'{total} fixed Solver Needs failures; untuned 14B; three localized slot/catalogue/NLA proposals; one system prompt across four arms',
        'selection_files':list(SELECTION_FILES),'source':str(source),
        'scope_commit':'665f9263c6102ff63494dafb39976d015c675951'}
    prepared=[read_json(inputs/'prepared'/f'{key}.json') for key in selection]
    plan['availability']={'with_evidence':sum(p['evidence_available'] for p in prepared),
        'with_selected_groups':sum(p['selection']['selected_groups']>0 for p in prepared),
        'with_selected_instances':sum(p['selection']['selected_instances']>0 for p in prepared)}
    if not plan['availability']['with_evidence'] or not plan['availability']['with_selected_instances']:
        raise ValueError('No usable SMT Scope/instance evidence: inspect scope-collection reports before inference')
    plan['files']={p.relative_to(inputs).as_posix():digest(p.read_bytes()) for p in inputs.rglob('*') if p.is_file() and p.name!='manifest.json'}
    write_json(inputs/'manifest.json',plan)
    print(f'Prepared all {total}; context=61440 output=4096',flush=True)


def run(args):
    from baseline.inference import LocalVLLM
    from solver_needs_study.download import source
    inputs=args.output/'inputs'; plan=validate(inputs); source()
    if tools()!=plan['tools']: raise ValueError('Native tools differ from preparation')
    root=args.output/args.arm; root.mkdir(parents=True,exist_ok=True)
    identity={'manifest_sha256':digest((inputs/'manifest.json').read_bytes()),'arm':args.arm}
    if (root/'identity.json').exists() and read_json(root/'identity.json')!=identity:
        raise ValueError('Output identity changed')
    write_json(root/'identity.json',identity)
    pending=[k for k in plan['ids'] if not (root/k/'task.json').exists()]
    if not pending: report(args); return
    config=plan['config']; engine=LocalVLLM(config)
    checker=StudyVerifier(os.environ['VERUS_BIN'],os.environ['Z3_BIN'],config['verification_timeout'])
    for key in pending:
        case=read_json(inputs/'cases'/f'{key}.json')
        code=case['code']; verification=case['verification']; action=dict(EMPTY); history=[]; attempts=[]
        for n in range(1,4):
            folder=root/key/f'attempt_{n:02d}'
            if (folder/'result.json').exists(): result=read_json(folder/'result.json')
            else:
                started=time.perf_counter()
                context=case['initial_context'] if n==1 else source_context(code,verification)
                if n==1:
                    packet=read_json(inputs/'packets'/f'{key}.json')[args.arm]; audit=read_json(inputs/'prepared'/f'{key}.json')['selection']
                elif args.arm=='no_internals': packet=None; audit={}
                else:
                    previous=root/key/f'attempt_{n-1:02d}'
                    evidence=collect(previous,context,engine.tokenizer,config)
                    packets,audit=packets_for(case,code,verification,action,history,context,evidence,engine.tokenizer,config)
                    packet=packets[args.arm]
                prompt=messages(case,code,verification,action,history,context,packet)
                request={'messages':prompt,'seed':config['seed']+n,'input_tokens':count(engine.tokenizer,prompt),
                         'arm':args.arm,'candidate_sha256':digest(code.encode())}
                if request['input_tokens']+config['max_tokens']>config['max_model_len']:
                    raise ValueError('Context invariant violated; candidate was not truncated')
                if (folder/'request.json').exists() and read_json(folder/'request.json')!=request:
                    raise ValueError('Saved request differs: '+str(folder))
                write_json(folder/'request.json',request)
                write_json(folder/'exposure.json',{'packet':packet,'selection':audit})
                refresh=time.perf_counter()-started
                if not (folder/'response.json').exists():
                    write_json(folder/'response.json',engine.generate(prompt,config,request['seed']))
                response=read_json(folder/'response.json'); rejection=None; proposed=action; candidate=code
                try:
                    proposed=parse_response(response['text']); candidate=render(case['task'],proposed)
                    if tokens(candidate)==tokens(code) and proposed['nla']==action['nla']:
                        raise ValueError('No effective proof/solver-setting change')
                except (ValueError,TypeError,KeyError) as error:
                    rejection=str(error); proposed=action; candidate=code
                write_text(folder/'candidate.rs',candidate); write_json(folder/'action.json',proposed)
                # Even rejected/no-op proposals use the same verifier as the
                # historical protocol; no special success shortcut is applied.
                checked=checker.verify(folder/'candidate.rs',nla=proposed['nla'],capture=True)
                if checked['error_type']=='verifier_error': raise RuntimeError('Verifier infrastructure error')
                write_json(folder/'verification.json',checked)
                result={'attempt':n,'success':bool(checked['success'] and rejection is None),
                    'error_type':checked['error_type'],'edit_error':rejection,
                    'unchanged':tokens(candidate)==tokens(code) and proposed['nla']==action['nla'],
                    'nla_enabled':proposed['nla'],'law':proposed['law'],'feedback_seconds':refresh,
                    'verification_seconds':checked['seconds'],
                    **{k:response[k] for k in ('input_tokens','output_tokens','inference_seconds','truncated')}}
                write_json(folder/'result.json',result)
            attempts.append(result)
            if result['success']: break
            code=(folder/'candidate.rs').read_text(encoding='utf-8')
            action=read_json(folder/'action.json'); verification=read_json(folder/'verification.json')
            history.append({'attempt':n,'action':action,'error_type':result['error_type'],
                            'edit_error':result['edit_error'],'unchanged':result['unchanged']})
        write_json(root/key/'task.json',{'id':key,'success':any(a['success'] for a in attempts),'attempts':attempts})
        print(args.arm,key,'solved' if any(a['success'] for a in attempts) else 'failed',flush=True)
        report(args)


def report(args):
    inputs=args.output/'inputs'; plan=read_json(inputs/'manifest.json'); summaries={}
    total=len(plan['ids'])
    for arm in ((args.arm,) if args.arm else ARMS):
        tasks=[read_json(args.output/arm/k/'task.json') for k in plan['ids'] if (args.output/arm/k/'task.json').exists()]
        attempts=[a for t in tasks for a in t['attempts']]
        solved=[t['id'] for t in tasks if t['success']]
        summaries[arm]={'expected':total,'completed':len(tasks),'solved':len(solved),'solved_ids':solved,
            'through_proposal':{str(n):sum(any(a['success'] and a['attempt']<=n for a in t['attempts']) for t in tasks) for n in (1,2,3)},
            'by_category':dict(Counter(read_json(inputs/'cases'/f'{k}.json')['paper_label'] for k in solved)),
            'errors':dict(Counter(a['error_type'] for a in attempts)),
            'edit_errors':dict(Counter(a['edit_error'] for a in attempts if a.get('edit_error'))),
            'nla_enabled_attempts':sum(bool(a.get('nla_enabled')) for a in attempts),
            'law_selected_attempts':sum(a.get('law') is not None for a in attempts),
            'missing':[k for k in plan['ids'] if not (args.output/arm/k/'task.json').exists()],
            **{name:sum(a.get(name,0) for a in attempts) for name in (
                'input_tokens','output_tokens','inference_seconds','verification_seconds','feedback_seconds','truncated')}}
    destination=args.output/args.arm if args.arm else args.output
    write_json(destination/'comparison.json',{'scope':plan['scope'],'summaries':summaries,
        'token_limits':{k:plan['config'][k] for k in ('max_model_len','max_tokens')},
        'complete':all(v['completed']==total for v in summaries.values())})
    lines=['# Solver Needs: four structured-feedback arms','',plan['scope'],'',
        '| Arm | Completed | Through 1 | Through 2 | Through 3 |','|---|---|---|---|---|']
    for arm,s in summaries.items(): lines.append(f'| {arm} | {s["completed"]}/{total} | '+ ' | '.join(str(s['through_proposal'][str(n)]) for n in (1,2,3))+' |')
    write_text(destination/'comparison.md','\n'.join(lines)+'\n')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=('prepare','check','run','report'))
    p.add_argument('--source',type=Path,default=DEFAULT_SOURCE)
    p.add_argument('--output',type=Path,default=DEFAULT_OUTPUT)
    p.add_argument('--seed',type=int,default=20261018)
    p.add_argument('--arm',choices=ARMS)
    args=p.parse_args(); args.output=args.output.resolve()
    if args.command=='prepare': prepare(args)
    elif args.command=='check': validate(args.output/'inputs'); print('Frozen inputs: OK')
    elif args.command=='report': report(args)
    else:
        if not args.arm: p.error('run requires --arm')
        import fcntl
        folder=args.output/args.arm; folder.mkdir(parents=True,exist_ok=True)
        with (folder/'.run.lock').open('w') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB); run(args)


if __name__=='__main__': main()
