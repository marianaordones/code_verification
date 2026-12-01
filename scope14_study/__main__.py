import argparse
import copy
import json
import os
from pathlib import Path
import random
import time
from baseline.prompts import ROOT
from baseline.storage import digest,read_json,write_json,write_text
from scope_study.packets import dump,restore,structure,payload
from solver_needs_study.actions import EMPTY,parse_response,render
from solver_needs_study.feedback import messages,internals
from solver_needs_study.verify import StudyVerifier


def implementation():
    paths=[*sorted((ROOT/'scope14_study').glob('*.py')),
        *sorted((ROOT/'scope_study').glob('*.py')),*sorted((ROOT/'solver_needs_study').glob('*.py')),
        *sorted((ROOT/'repair_study').glob('*.py')),*sorted((ROOT/'baseline').glob('*.py')),
        *sorted((ROOT/'diagnostics').glob('*.py')),*sorted((ROOT/'prompts/solver-needs').glob('*.txt'))]
    return {str(p.relative_to(ROOT)):digest(p.read_bytes()) for p in paths}


def prompt(code,checked,action,history,evidence,config):
    msg=messages(code,checked,action,evidence['context'],None,history,config=config)
    msg[-1]['content']+='\n<structured_solver_feedback>\n'+dump(payload(evidence['base'],evidence['extras'],'G'))+'\n</structured_solver_feedback>'
    return msg


def fit(evidence,code,checked,action,history,tok,config):
    result=copy.deepcopy(evidence)
    cap=config['max_model_len']-config['max_tokens']
    audit={'X_removed':0,'Y_removed':0}
    result['extras']['availability']['migration_fit']=audit
    for key,budget in (('X',config['x_budget']),('Y',config['y_budget'])):
        while len(tok.encode(dump(result['extras'][key]),add_special_tokens=False))>budget:
            result['extras'][key].pop();audit[key+'_removed']+=1
    while True:
        count=len(tok.apply_chat_template(prompt(code,checked,action,history,result,config),tokenize=True,add_generation_prompt=True))
        if count<=cap:
            return result,{'prompt_tokens':count,'headroom_after_output_reserve':cap-count,**audit}
        choices=[key for key in ('X','Y') if result['extras'][key]]
        if not choices:raise ValueError('C alone exceeds 14B context; will not truncate base, program or diagnostics')
        key=max(choices,key=lambda k:len(tok.encode(dump(result['extras'][k]),add_special_tokens=False)))
        result['extras'][key].pop();audit[key+'_removed']+=1


def tokenizer(config):
    from transformers import AutoTokenizer
    local=ROOT/'.cluster/models'/config['model'].split('/')[-1]/config['model_revision']
    if (local/'tokenizer.json').is_file() and (local/'tokenizer_config.json').is_file():
        return AutoTokenizer.from_pretrained(local,local_files_only=True)
    return AutoTokenizer.from_pretrained(config['model'],revision=config['model_revision'])


def prepare(source,root,tok=None):
    if source==root or root.is_relative_to(source) or source.is_relative_to(root):
        raise ValueError('Source and new output must be separate directories')
    if (root/'manifest.json').exists():
        validate(root);print('Migration already complete',flush=True);return
    old=read_json(source/'manifest.json')
    if [c['id'] for c in old['cases']]!=read_json(ROOT/'configs/solver-needs-tasks100.json')['ids']:
        raise ValueError('Expected exactly the frozen original 100 tasks')
    config={**old['config'],'model':'Qwen/Qwen2.5-Coder-14B-Instruct',
        'model_revision':'aedcc2d42b622764e023cf882b6652e646b95671',
        'tensor_parallel_size':1,'max_num_seqs':1,'enable_chunked_prefill':True,
        'max_num_batched_tokens':2048,'gpu_memory_utilization':0.90,
        'rope_scaling':{'rope_type':'yarn','factor':2.0,'original_max_position_embeddings':32768}}
    # Keep 64k and existing feedback caps; never downgrade the source context silently.
    if config['max_model_len']!=65536:raise ValueError('Expected the prepared 64k Scope experiment')
    tok=tok or tokenizer(config)
    plan={'source_manifest_sha256':digest((source/'manifest.json').read_bytes()),'implementation':implementation(),'config':config}
    if (root/'migration-plan.json').exists() and read_json(root/'migration-plan.json')!=plan:
        raise ValueError('Migration settings changed; choose a new output directory')
    write_json(root/'migration-plan.json',plan)
    files={}; coverage={'X':0,'Y':0,'modified_packets':0}
    for case in old['cases']:
        start=time.perf_counter();task=case['id'];origin=source/'inputs'/task;target=root/'inputs'/task
        raw_files={}
        for name in ('task.json','candidate.rs','verification.json','scope-feedback.json'):
            relative=f'inputs/{task}/{name}'
            expected=old['files'].get(relative)
            raw=(origin/name).read_bytes()
            if expected is None or digest(raw)!=expected:raise ValueError('Source frozen file mismatch: '+relative)
            raw_files[name]=raw
        code=raw_files['candidate.rs'].decode('utf-8'); checked=json.loads(raw_files['verification.json'])
        evidence=json.loads(raw_files['scope-feedback.json'])
        if 'reference' in json.loads(raw_files['task.json']):raise ValueError('Reference unexpectedly present')
        # No Verus, replay or Scope parser: only retokenization of the selected packet.
        for name in ('task.json','candidate.rs','verification.json'):
            if name.endswith('.json'):write_json(target/name,json.loads(raw_files[name]))
            else:write_text(target/name,code)
        migrated,audit=fit(evidence,code,checked,EMPTY,[],tok,config)
        assert restore(migrated['base'])==restore(evidence['base'])
        write_json(target/'scope-feedback.json',migrated)
        write_json(target/'migration-audit.json',{**audit,'seconds':time.perf_counter()-start,
            'base_preserved':True,'source':str(origin),'source_packet_sha256':digest(raw_files['scope-feedback.json'])})
        coverage['modified_packets']+=bool(audit['X_removed'] or audit['Y_removed'])
        for key in ('X','Y'):coverage[key]+=bool(migrated['extras'][key])
        for name in ('task.json','candidate.rs','verification.json','scope-feedback.json','migration-audit.json'):
            files[f'inputs/{task}/{name}']=digest((target/name).read_bytes())
        print('Reused',task,'tokens',audit['prompt_tokens'],'removed X/Y',audit['X_removed'],audit['Y_removed'],flush=True)
    write_json(root/'manifest.json',{**plan,'cases':old['cases'],'files':files,'tools':old['tools'],
        'source':str(source),'coverage':coverage,'arms':['G'],'scope_commit':old['scope_commit'],
        'scope':'single G arm; historical comparisons are cross-run; initial solver evidence reused without execution'})
    write_json(root/'selected_ids.json',[c['id'] for c in old['cases']])
    report(root)


def validate(root,tools=False):
    manifest=read_json(root/'manifest.json')
    if manifest['implementation']!=implementation():raise ValueError('Code changed; use a new output or restore the frozen code')
    for name,sha in manifest['files'].items():
        if digest((root/name).read_bytes())!=sha:raise ValueError('Migrated input changed: '+name)
    if tools:
        for env,sha in manifest['tools'].items():
            if digest(Path(os.environ[env]).read_bytes())!=sha:raise ValueError('Native tool changed: '+env)
    return manifest


def next_feedback(folder,code,checked,action,history,tok,config):
    cached=folder/'scope-feedback.json'
    if cached.exists():return read_json(cached)
    from .collect import collect
    start=time.perf_counter()
    print('Collecting next feedback:',folder,flush=True)
    b=internals(folder,code,checked,action,history,tok,config)
    content={'internals':b['internals'],'complement':b.get('complement')}
    raw={'base':structure(content),'context':b['context'],'base_content_sha256':digest(dump(content).encode()),
        'extras':collect(folder,tok,config)}
    result,audit=fit(raw,code,checked,action,history,tok,config)
    write_json(folder/'scope-fit.json',{**audit,'seconds':time.perf_counter()-start})
    write_json(cached,result)
    return result


def run(root,smoke=False):
    from baseline.inference import LocalVLLM
    from baseline.integrity import tokens
    manifest=validate(root,tools=True);config=manifest['config']
    from solver_needs_study.download import source
    source()
    cases=manifest['cases'][:1] if smoke else manifest['cases']
    if all((root/'G'/case['id']/'task.json').exists() for case in cases):
        print('No pending tasks; skipping model load',flush=True);report(root);return
    print('Loading Qwen14B on ONE GPU; no NCCL tensor parallelism',flush=True)
    started=time.perf_counter(); model=LocalVLLM(config)
    write_json(root/f'session-{time.time_ns()}.json',{'model_load_seconds':time.perf_counter()-started})
    check=StudyVerifier(os.environ['VERUS_BIN'],os.environ['Z3_BIN'],config['verification_timeout'])
    for case in cases:
        task=case['id'];base=root/'inputs'/task;end=root/'G'/task/'task.json'
        if end.exists():continue
        code=(base/'candidate.rs').read_text(encoding='utf-8');spec=read_json(base/'task.json')
        checked=read_json(base/'verification.json');evidence=read_json(base/'scope-feedback.json')
        action=dict(EMPTY);history=[];records=[]
        if checked['success']:
            write_json(end,{'id':task,'initially_verified':True,'success':False,'attempts':[]});report(root);continue
        for index in range(1,4):
            folder=root/'G'/task/f'attempt_{index:02}';start=time.perf_counter()
            if not (folder/'result.json').exists():
                msg=prompt(code,checked,action,history,evidence,config)
                count=len(model.tokenizer.apply_chat_template(msg,tokenize=True,add_generation_prompt=True))
                if count+config['max_tokens']>config['max_model_len']:raise ValueError('Prompt overflow')
                request={'messages':msg,'seed':config['seed']+index,'input_tokens':count,
                    'candidate_sha256':digest(code.encode()),'reserved_output_tokens':config['max_tokens']}
                if (folder/'request.json').exists() and read_json(folder/'request.json')!=request:raise ValueError('Request changed')
                write_json(folder/'request.json',request)
                print('Generating',task,'G proposal',index,'tokens',count,flush=True)
                if not (folder/'response.json').exists():write_json(folder/'response.json',model.generate(msg,config,request['seed']))
                response=read_json(folder/'response.json');edit_error=None
                try:
                    proposed=parse_response(response['text']);candidate=render(spec,proposed)
                    if tokens(candidate)==tokens(code) and proposed['nla']==action['nla']:raise ValueError('No effective change')
                except (ValueError,KeyError,TypeError) as error:
                    proposed,candidate,edit_error=action,code,str(error)
                write_json(folder/'action.json',proposed);write_text(folder/'candidate.rs',candidate)
                identical=(candidate==code and proposed['nla']==action['nla'])
                if identical:
                    print('Reusing verification for identical candidate',task,index,flush=True)
                    outcome={**checked,'seconds':0,'reused_for_identical_candidate':True,
                             'candidate_sha256':digest(code.encode())}
                else:
                    print('Verifying',task,index,flush=True)
                    outcome=check.verify(folder/'candidate.rs',nla=proposed['nla'])
                write_json(folder/'verification.json',outcome)
                if outcome['error_type']=='verifier_error':raise RuntimeError('Infrastructure failure; response saved')
                write_json(folder/'result.json',{'attempt':index,'success':outcome['success'] and edit_error is None,
                    'edit_error':edit_error,'error_type':outcome['error_type'],'processing_seconds':time.perf_counter()-start,
                    'reuse_identical_feedback':identical,
                    'verification_seconds':outcome['seconds'],**{k:response[k] for k in ('input_tokens','output_tokens','inference_seconds','truncated')}})
                report(root)
            result=read_json(folder/'result.json');records.append(result)
            if result['success']:break
            code=(folder/'candidate.rs').read_text(encoding='utf-8');action=read_json(folder/'action.json');checked=read_json(folder/'verification.json')
            history.append({'attempt':index,'action':action,'edit_error':result['edit_error'],'error_type':result['error_type']})
            if index<3:
                if result.get('reuse_identical_feedback'):
                    if (folder/'scope-feedback.json').exists():evidence=read_json(folder/'scope-feedback.json')
                    else:
                        evidence,audit=fit(evidence,code,checked,action,history,model.tokenizer,config)
                        write_json(folder/'scope-feedback.json',evidence)
                        write_json(folder/'scope-fit.json',{**audit,'reused_same_candidate_events':True,
                            'scope':'earlier captured evidence for exactly the same code/NLA; no new solver search'})
                else:evidence=next_feedback(folder,code,checked,action,history,model.tokenizer,config)
        write_json(end,{'id':task,'success':any(r['success'] for r in records),'attempts':records})
        print('Completed',task,records[-1]['success'],flush=True);report(root)


def report(root):
    manifest=read_json(root/'manifest.json');records=[];completed=0;curve={str(n):0 for n in (1,2,3)}
    for case in manifest['cases']:
        folder=root/'G'/case['id'];completed+=(folder/'task.json').exists()
        ats=[read_json(folder/f'attempt_{i:02}/result.json') for i in (1,2,3) if (folder/f'attempt_{i:02}/result.json').exists()]
        records.extend(ats)
        for n in (1,2,3):curve[str(n)]+=any(a['success'] and a['attempt']<=n for a in ats)
    data={'arm':'G','expected':len(manifest['cases']),'completed':completed,'attempts':len(records),'solved_by_attempt':curve,
        'scope':manifest['scope'],'coverage':manifest['coverage'],
        'input_tokens':sum(r['input_tokens'] for r in records),'output_tokens':sum(r['output_tokens'] for r in records)}
    write_json(root/'comparison.json',data)
    write_text(root/'comparison.md','# SMT Scope: Qwen14B, G only\n\n| Completed | Saved proposals | Through 1 | Through 2 | Through 3 |\n|---|---|---|---|---|\n'
        f'| {completed}/{len(manifest["cases"])} | {len(records)} | {curve["1"]} | {curve["2"]} | {curve["3"]} |\n\nInitial evidence reused; no contemporaneous control.\n')


def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=('migrate','run','all','report'))
    p.add_argument('--source',type=Path,default=ROOT/'results/smt-scope-qwen30b-100')
    p.add_argument('--study',type=Path,default=ROOT/'results/smt-scope-qwen14b-G-100')
    p.add_argument('--smoke',action='store_true');a=p.parse_args()
    if a.command in ('migrate','all'):prepare(a.source.resolve(),a.study.resolve())
    if a.command in ('run','all'):run(a.study.resolve(),a.smoke)
    if a.command=='report':report(a.study.resolve())


if __name__=='__main__':main()
