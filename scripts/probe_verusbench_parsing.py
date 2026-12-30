"""Diagnose saved parser rejections with Lynette self-comparisons; no LLM/Verus/Z3."""
import argparse
from collections import Counter
import difflib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.audit_verusbench_ladder import read,table


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def invoke(binary,left,right,timeout):
    command=[binary,'additions',str(left.resolve()),str(right.resolve())];start=time.perf_counter()
    try:
        p=subprocess.run(command,capture_output=True,text=True,timeout=timeout)
        reason=p.stdout+'\n'+p.stderr
        status='parse_rejected' if 'unable to parse' in reason.lower() else 'self_accepted' if p.returncode==0 else 'other_failure'
        return {'command':command,'returncode':p.returncode,'stdout':p.stdout,'stderr':p.stderr,
                'status':status,'seconds':time.perf_counter()-start}
    except subprocess.TimeoutExpired:
        return {'command':command,'status':'timeout','seconds':time.perf_counter()-start}


def changed_candidate(study,folder,key,phase,warnings):
    if (folder/'candidate.rs').exists():return (folder/'candidate.rs').read_text(encoding='utf-8'),'saved_candidate'
    response=read(folder/'response.json',warnings)
    if response is None:return None,'response_missing'
    if phase=='initial':
        from baseline.inference import extract_code
        return extract_code(response.get('text',''),False),'extracted_saved_response'
    seedroot=folder.parents[2]
    current=seedroot/'shared'/key/'candidate.rs'
    n=int(folder.name.split('_')[-1])
    for previous in sorted(folder.parent.glob('proposal_*')):
        if int(previous.name.split('_')[-1])>=n:continue
        result=read(previous/'result.json',warnings)
        if result and result.get('accepted'):current=previous/'candidate.rs'
    if not current.exists():return None,'current_candidate_missing'
    from localized_sft.editor import apply,regions
    code=current.read_text(encoding='utf-8')
    request=read(folder/'request.json',warnings)
    offered=None
    if request:
        for message in request.get('messages',[]):
            text=message.get('content','')
            if '<editable_sites>' in text:
                offered=json.loads(text.split('<editable_sites>',1)[1].split('</editable_sites>',1)[0]);break
    return apply(code,response['text'],offered if offered is not None else regions(code)),'reconstructed_saved_edits'


def probe(args):
    study=args.study.resolve();out=args.output.resolve()
    if out==study or out.is_relative_to(study):raise ValueError('Use output outside source study')
    out.mkdir(parents=True,exist_ok=True);warnings=[]
    plan=read(study/'manifest.json',warnings)
    if not plan:raise ValueError('Missing study manifest')
    binary=str(Path(args.lynette).resolve())
    toolsha=hashlib.sha256(Path(binary).read_bytes()).hexdigest()
    cases=[]
    for seed in plan['seeds']:
        root=study/f'seed-{seed}'
        for task in plan['tasks']:
            key=task['id']
            paths=[('initial','shared',root/'shared'/key)]
            paths.extend(('repair',arm,p) for arm in plan['arms'] for p in sorted((root/arm/key).glob('proposal_*')) if p.is_dir())
            for phase,arm,folder in paths:
                gate=read(folder/'integrity.json',warnings)
                if gate and gate.get('status')=='unparseable':cases.append((seed,key,phase,arm,folder,gate))
    selected=cases[:args.max_cases] if args.max_cases else cases
    # Deduplicate self-tests by exact file content; new run directory isolates binary changes.
    cache={};results=[]
    def selftest(path):
        sha=hashlib.sha256(path.read_bytes()).hexdigest()
        if sha not in cache:
            target=out/'probes'/f'{sha}.rs';target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(path.read_bytes())
            record=invoke(binary,target,target,args.timeout)
            save(out/'probes'/f'{sha}.json',record);cache[sha]=record
        return {'sha256':sha,**cache[sha]}
    for index,(seed,key,phase,arm,folder,gate) in enumerate(selected):
        dest=out/'cases'/f'{index:04d}-{seed}-{arm}-{key}-{folder.name}';dest.mkdir(parents=True,exist_ok=True)
        sources={'original_raw':study/'inputs'/key/'original.rs',
                 'original_normalized':folder/'preservation-input.rs',
                 'candidate_normalized':folder/'preservation-copy.rs'}
        reconstruction=None
        try:
            text,reconstruction=changed_candidate(study,folder,key,phase,warnings)
            if text is not None:
                (dest/'candidate-raw.rs').write_text(text,encoding='utf-8');sources['candidate_raw']=dest/'candidate-raw.rs'
        except (ValueError,KeyError,OSError) as error:
            reconstruction=str(error);warnings.append(f'Cannot reconstruct {folder}: {error}')
        checks={}
        for name,path in sources.items():
            if path.exists():
                copy=dest/(name+'.rs');copy.write_bytes(path.read_bytes());checks[name]=selftest(copy)
            else:checks[name]={'status':'missing'}
        a=checks['original_normalized']['status'];b=checks['candidate_normalized']['status']
        if a=='parse_rejected' and b=='parse_rejected':classification='both_normalized_fail'
        elif a=='parse_rejected' and b=='self_accepted':classification='original_normalized_fails'
        elif a=='self_accepted' and b=='parse_rejected':classification='candidate_normalized_fails'
        elif a==b=='self_accepted':classification='both_self_tests_pass'
        else:classification='inconclusive'
        pair_test=None
        if a==b=='self_accepted':
            pair_test=invoke(binary,dest/'original_normalized.rs',dest/'candidate_normalized.rs',args.timeout)
            save(dest/'normalized-pair-process.json',pair_test)
        comparisons=[('original_raw','candidate_raw'),('original_normalized','candidate_normalized'),
                     ('original_raw','original_normalized'),('candidate_raw','candidate_normalized')]
        for left,right in comparisons:
            l=dest/(left+'.rs');r=dest/(right+'.rs')
            if l.exists() and r.exists():
                diff=''.join(difflib.unified_diff(l.read_text(encoding='utf-8').splitlines(True),r.read_text(encoding='utf-8').splitlines(True),fromfile=left,tofile=right))
                (dest/f'{left}--{right}.diff').write_text(diff,encoding='utf-8')
        row={'seed':seed,'id':key,'phase':phase,'arm':arm,'source':str(folder),'output':str(dest),
             'classification':classification,'checks':checks,'candidate_reconstruction':reconstruction,
             'normalized_pair_test':pair_test,'saved_gate':gate}
        save(dest/'diagnosis.json',row);results.append(row)
        print(index+1,len(selected),key,classification,flush=True)
    lines=['# Lynette parser investigation','',
        'No inference, Verus or Z3. Each self-test calls Lynette additions FILE FILE. Acceptance establishes that this command can parse/compare that file; other failures remain inconclusive. These tests use the currently staged binary, not necessarily the historical binary.',
        '',f'Lynette SHA256: `{toolsha}`',f'Selected {len(selected)} of {len(cases)} saved parser rejections; unique self-tests: {len(cache)}.','']
    table(lines,['Phase','Diagnosis','Count'],[[*k,n] for k,n in sorted(Counter((r['phase'],r['classification']) for r in results).items())])
    lines+=['## Normalization effects','','Raw self-test accepted but normalized self-test rejected suggests a normalization/parser interaction. It does not establish that the raw program is a valid proof.','']
    table(lines,['Phase','File','Raw accepted / normalized rejected'],[[phase,kind,sum(r['checks'].get(kind+'_raw',{}).get('status')=='self_accepted' and r['checks'].get(kind+'_normalized',{}).get('status')=='parse_rejected' for r in results if r['phase']==phase)] for phase in ('initial','repair') for kind in ('original','candidate')])
    table(lines,['Seed','Task','Phase','Arm','Diagnosis','Files/diffs'],[[r['seed'],r['id'],r['phase'],r['arm'],r['classification'],r['output']] for r in results])
    lines+=['## Warnings','',*warnings]
    (out/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    save(out/'audit.json',{'lynette_sha256':toolsha,'historical_tools':plan.get('tools'),'total_rejections':len(cases),
                         'selected':len(selected),'results':results,'warnings':warnings})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--study',type=Path,default=Path('results/verusbench-feedback-ladder150'))
    p.add_argument('--output',type=Path,default=Path('analysis/verusbench-parser-probe'))
    p.add_argument('--lynette',default=os.environ.get('LYNETTE_BIN'))
    p.add_argument('--max-cases',type=int,default=0,help='0 = all saved parser rejections')
    p.add_argument('--timeout',type=int,default=30)
    a=p.parse_args()
    if not a.lynette:p.error('--lynette or LYNETTE_BIN required')
    probe(a)


if __name__=='__main__':main()
