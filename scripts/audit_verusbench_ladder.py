"""Read-only audit of saved VerusBench generations, gates and Verus results (stdlib only)."""
import argparse
from collections import Counter,defaultdict
import csv
import json
from pathlib import Path
import re


def read(path,warnings):
    if not path.exists():return None
    try:return json.loads(path.read_text(encoding='utf-8-sig'))
    except (ValueError,OSError) as error:
        warnings.append(f'Unreadable {path}: {error}');return None


def group_reason(gate):
    if gate is None:return 'integrity_missing'
    status=gate.get('status') or 'unknown';reason=str(gate.get('reason',''))
    if status=='valid':return 'accepted'
    lower=reason.lower()
    if status=='unparseable':return 'unparseable'
    if 'infinite loop' in lower:return 'forbidden_infinite_loop'
    if 'trusted/bypass' in lower:return 'forbidden_trusted_construct'
    if 'changed ' in lower:
        return 'changed_'+reason.split('Changed ',1)[-1].split(' (',1)[0].lower().replace(' ','_')
    if 'disallowed' in lower or 'unsafe change' in lower:return 'disallowed_ast_change'
    if status=='checker_error':return 'checker_timeout' if gate.get('timed_out') else 'checker_error'
    return status


def headers(v):
    text=str(v.get('stdout',''))+'\n'+str(v.get('stderr',''))
    text=re.sub(r'\x1b\[[0-9;]*m','',text)
    return list(dict.fromkeys(line.strip() for line in text.splitlines()
                             if re.match(r'^\s*error(?:\[|:)',line)))


def table(lines,head,rows):
    def escape(x):return str(x).replace('|','\\|').replace('\n',' ')
    lines.extend(['| '+' | '.join(head)+' |','|'+'|'.join('---' for _ in head)+'|'])
    lines.extend('| '+' | '.join(escape(x) for x in row)+' |' for row in rows)
    lines.append('')


def audit(study,output):
    if study.resolve()==output.resolve() or output.resolve().is_relative_to(study.resolve()):
        raise ValueError('Keep audit output outside the source study')
    warnings=[];plan=read(study/'manifest.json',warnings)
    if not plan:raise ValueError('Missing/unreadable study manifest')
    rows=[];details=[];groups=defaultdict(list);initial_summary=[]
    for seed in plan['seeds']:
        initial=[]
        for task in plan['tasks']:
            key=task['id'];base=study/f'seed-{seed}'
            paths=[('initial','shared',base/'shared'/key)]
            paths.extend(('repair',arm,p) for arm in plan['arms']
                         for p in sorted((base/arm/key).glob('proposal_*')) if p.is_dir())
            for phase,arm,folder in paths:
                result=read(folder/'result.json',warnings)
                response=read(folder/'response.json',warnings)
                gate=read(folder/'integrity.json',warnings)
                v=read(folder/'verification.json',warnings)
                text=response.get('text','') if response else ''
                output_tokens=response.get('output_tokens') if response else None
                truncated=bool(response and (response.get('truncated') or response.get('finish_reason')=='length'))
                at_limit=output_tokens is not None and output_tokens>=plan['config']['max_tokens']
                reason=group_reason(gate)
                candidate=folder/'candidate.rs'
                diagnostic='\n'.join(headers(v)) if v else ''
                row={'seed':seed,'phase':phase,'arm':arm,'id':key,'category':task['category'],
                     'proposal':1 if phase=='initial' else int(folder.name.split('_')[-1]),
                     'saved_result':result is not None,'status':((result or {}).get('status') or (result or {}).get('category') or ('unknown' if result is not None else 'pending')),
                     'response_present':response is not None,'empty_response':response is not None and not str(text).strip(),
                     'output_tokens':output_tokens,'truncated':truncated,'at_output_limit':at_limit,
                     'candidate_present':candidate.exists(),'integrity_status':(gate.get('status') or 'unknown') if gate is not None else 'missing',
                     'rejection_group':reason,'integrity_reason':str((gate or {}).get('reason','')),
                     'verus_present':v is not None,'verus_error_type':('not_run_or_missing' if v is None else
                         ('null' if 'error_type' in v and v['error_type'] is None else str(v.get('error_type','unknown')))),
                     'verus_success':bool(v and v.get('success')),'verus_timed_out':bool(v and v.get('timed_out')),
                     'verus_error_headers':diagnostic,'path':str(folder)}
                rows.append(row)
                if phase=='initial':initial.append(row)
                if gate and gate.get('status')!='valid':groups[(phase,reason,row['integrity_reason'])].append(str(folder))
                details.append({'path':str(folder),'integrity':gate,'verification':v,
                                'finish_reason':(response or {}).get('finish_reason')})
                if result and result.get('status')=='eligible' and not v:warnings.append('Eligible initial lacks verification: '+str(folder))
                if result and result.get('status')=='initial_rejected' and not gate:warnings.append('Initial rejection without saved gate (possibly empty extracted code): '+str(folder))
                if v and gate and gate.get('status')!='valid':warnings.append('Verification exists despite gate rejection: '+str(folder))
        counts=Counter(r['status'] for r in initial)
        initial_summary.append({'seed':seed,'expected':len(initial),'saved_results':sum(r['saved_result'] for r in initial),
            'responses':sum(r['response_present'] for r in initial),'statuses':dict(counts),
            'truncated':sum(r['truncated'] for r in initial),'at_limit':sum(r['at_output_limit'] for r in initial),
            'verified':sum(r['verus_present'] for r in initial),'verified_success':sum(r['verus_success'] for r in initial),
            'integrity_statuses':dict(Counter(r['integrity_status'] for r in initial)),
            'verus_outcomes':dict(Counter(r['verus_error_type'] for r in initial))})
    lines=['# VerusBench generation and integrity audit','','Saved files only. No model, tokenizer, integrity checker, Verus or Z3 executed. No current-code hash validation. Partial runs are snapshots, not failed tasks.','',
           '## Initial generation, counted once per seed/task','']
    table(lines,['Seed','Saved results / expected','Responses','Initial success','Eligible','Initial rejected','Truncated','At output limit','Verus records'],
          [[s['seed'],f'{s["saved_results"]}/{s["expected"]}',s['responses'],s['statuses'].get('initial_success',0),s['statuses'].get('eligible',0),s['statuses'].get('initial_rejected',0),s['truncated'],s['at_limit'],s['verified']] for s in initial_summary])
    lines+=['Truncated uses the saved flag or finish_reason=length. At output limit is an independent check using saved output_tokens. A missing verification file does not prove a Verus failure: initial gate rejections skip Verus.','',
            '## Initial gate statuses and rejection groups','']
    initial=[r for r in rows if r['phase']=='initial']
    counts=Counter((r['seed'],r['integrity_status'],r['rejection_group']) for r in initial if r['response_present'] or r['saved_result'])
    table(lines,['Seed','Gate status','Reason group','Count'],[[*k,n] for k,n in sorted(counts.items())])
    lines+=['## Initial rejection versus truncation','']
    counts=Counter((r['seed'],r['status'],r['truncated']) for r in initial if r['saved_result'])
    table(lines,['Seed','Initial status','Truncated','Count'],[[*k,n] for k,n in sorted(counts.items())])
    lines+=['## Initial Verus outcomes','']
    counts=Counter((r['seed'],r['verus_error_type']) for r in initial if r['verus_present'])
    table(lines,['Seed','Saved Verus outcome','Count'],[[*k,n] for k,n in sorted(counts.items())])
    lines+=['## Repeated Verus error headers (initial generation)','']
    counts=Counter((r['seed'],h) for r in initial for h in r['verus_error_headers'].splitlines() if h)
    table(lines,['Seed','Error header','Candidates'],[[seed,h,n] for (seed,h),n in counts.most_common(60)])
    lines+=['## Repair outcomes (for context)','']
    counts=Counter((r['seed'],r['arm'],r['status']) for r in rows if r['phase']=='repair' and r['saved_result'])
    table(lines,['Seed','Arm','Outcome','Proposals'],[[*k,n] for k,n in sorted(counts.items())])
    lines+=['## Rejection examples','','Grouping preserves the original reason. Parser rejection alone does not establish malformed source: it can also reflect a parser/tool limitation. Full reasons and process output are in details.json and proposals.csv.','']
    for (phase,reason,raw),paths in sorted(groups.items(),key=lambda item:-len(item[1]))[:30]:
        lines.extend([f'### {phase}: {reason} ({len(paths)})','',f'Example: `{paths[0]}`','', '```text',raw[:3000],'```',''])
    lines+=['## Warnings','',*(['- '+w for w in warnings] or ['None.'])]
    output.mkdir(parents=True,exist_ok=True)
    (output/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    for name,value in [('audit.json',{'source':str(study),'initial_by_seed':initial_summary,'warnings':warnings,'proposals':rows}),
                       ('details.json',details),('rejection-groups.json',[{'phase':k[0],'group':k[1],'reason':k[2],'paths':v} for k,v in groups.items()])]:
        (output/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if rows:
        with (output/'proposals.csv').open('w',encoding='utf-8',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print('Report:',output/'report.md')
    return initial_summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--study',type=Path,default=Path('results/verusbench-feedback-ladder150'))
    p.add_argument('--output',type=Path,default=Path('analysis/verusbench-ladder-audit'))
    a=p.parse_args();audit(a.study.resolve(),a.output.resolve())


if __name__=='__main__':main()
