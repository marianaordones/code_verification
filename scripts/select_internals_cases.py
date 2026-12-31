"""Select consistent Solver Needs feedback wins from saved tasks; stdlib only."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

SEEDS=(20261018,20261228,20270115)
ARMS=('A0','A1','A3','wrong_same_A1','wrong_same_A3','wrong_different_A1','wrong_different_A3')
FILES=('request.json','response.json','candidate.rs','action.json','result.json',
       'verification.json','integrity.json','exposure.json','donor-selection.json','context-budget.json')


def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def counts(records,key,arm):
    items=[records.get((seed,arm,key)) for seed in SEEDS]
    return {'completed':sum(x is not None for x in items),
            'solved':sum(bool(x and x['success']) for x in items)}


def classify(correct,baseline,same,different):
    if correct['completed']!=3 or baseline['completed']!=3:return 'pending_primary'
    if baseline['solved']!=0 or correct['solved']<2:return 'not_selected'
    consistency='strict_3of3' if correct['solved']==3 else 'exploratory_2of3'
    if same['completed']==different['completed']==3:
        if same['solved']==different['solved']==0:return consistency+':both_wrong_fail'
        if different['solved']==0:return consistency+':different_wrong_fails'
        return consistency+':other'
    return consistency+':wrong_pending'


def run(args):
    output=args.output.resolve();roots=[p.resolve() for p in args.studies]
    if any(output==p or output.is_relative_to(p) for p in roots):raise ValueError('Use separate analysis output')
    warnings=[];cases={};records={};protocols=[]
    for root in roots:
        manifest=root/'inputs/manifest.json'
        if not manifest.exists():warnings.append('Missing study: '+str(root));continue
        plan=read(manifest)
        protocols.append({'source':str(root),'config':{k:v for k,v in plan['config'].items() if k!='seed'},'tools':plan.get('tools')})
        for key in plan['ids']:
            path=root/'inputs/cases'/f'{key}.json'
            try:case=read(path)
            except (OSError,ValueError) as error:warnings.append(f'Case unreadable {path}: {error}');continue
            signature=hashlib.sha256(case['code'].encode()).hexdigest()
            if key in cases and (cases[key]['sha256']!=signature or cases[key]['label']!=case['paper_label']):
                raise ValueError('Conflicting frozen code/label: '+key)
            cases[key]={'sha256':signature,'label':case['paper_label'],'source':str(path)}
            for seed in SEEDS:
                for arm in ARMS:
                    folder=root/f'seed-{seed}'/arm/key;task=folder/'task.json'
                    if not task.exists():continue
                    try:value=read(task)
                    except (OSError,ValueError) as error:warnings.append(f'Unreadable {task}: {error}');continue
                    if not isinstance(value.get('success'),bool):raise ValueError('Task success must be Boolean: '+str(task))
                    identity=(seed,arm,key)
                    if identity in records:
                        if records[identity]['task']!=value:raise ValueError('Conflicting duplicate task: '+str(identity))
                        continue
                    records[identity]={'success':value['success'],'task':value,'folder':str(folder)}
    if not cases:raise ValueError('No cases found')
    if any(p['config']!=protocols[0]['config'] or p['tools']!=protocols[0]['tools'] for p in protocols[1:]):
        warnings.append('Study configuration/tools differ: inspect protocols.json before interpreting comparisons')
    rows=[]
    for key in sorted(cases):
        baseline=counts(records,key,'A0')
        for arm in ('A1','A3'):
            correct=counts(records,key,arm);same=counts(records,key,'wrong_same_'+arm);different=counts(records,key,'wrong_different_'+arm)
            other='A3' if arm=='A1' else 'A1'
            row={'id':key,'category':cases[key]['label'],'arm':arm,
                 'tier':classify(correct,baseline,same,different)}
            for prefix,value in [('correct',correct),('A0',baseline),('wrong_same',same),('wrong_different',different)]:
                row.update({prefix+'_'+k:v for k,v in value.items()})
            row['other_package_wrong_solved']=sum(counts(records,key,'wrong_'+kind+'_'+other)['solved'] for kind in ('same','different'))
            successes=[]
            for seed in SEEDS:
                record=records.get((seed,arm,key))
                if record and record['success']:
                    attempt=next((a for a in record['task'].get('attempts',[]) if a.get('success')),None)
                    successes.append({'seed':seed,'attempt':attempt.get('attempt') if attempt else None,
                                      'nla_enabled':attempt.get('nla_enabled') if attempt else None,
                                      'folder':record['folder']})
            row['successful_attempts']=successes
            rows.append(row)
    priority={'both_wrong_fail':0,'different_wrong_fails':1,'other':2,'wrong_pending':3}
    candidates=[r for r in rows if r['tier'].startswith(('strict_','exploratory_'))]
    def rank(r):return (0 if r['tier'].startswith('strict_') else 1,priority[r['tier'].split(':')[1]],
                        r['wrong_same_solved']+r['wrong_different_solved'],r['other_package_wrong_solved'],r['id'])
    selected=[]
    # Category diversity within each evidence tier; never promotes a weaker tier.
    for arm in ('A1','A3'):
        ordered=sorted((r for r in candidates if r['arm']==arm),key=rank);chosen=[]
        for tier in dict.fromkeys(r['tier'] for r in ordered):
            pools={c:[r for r in ordered if r['tier']==tier and r['category']==c] for c in sorted({r['category'] for r in ordered})}
            while any(pools.values()) and len(chosen)<args.top:
                for pool in pools.values():
                    if pool and len(chosen)<args.top:chosen.append(pool.pop(0))
            if len(chosen)>=args.top:break
        selected.extend(chosen)
    output.mkdir(parents=True,exist_ok=True)
    save(output/'selection.json',{'seeds':SEEDS,'selected':selected,'all_candidates':sorted(candidates,key=rank),'warnings':warnings})
    save(output/'protocols.json',protocols)
    flat=[{k:v for k,v in r.items() if k!='successful_attempts'} for r in rows]
    with (output/'all-cases.csv').open('w',encoding='utf-8',newline='') as stream:
        w=csv.DictWriter(stream,fieldnames=list(flat[0]));w.writeheader();w.writerows(flat)
    lines=['# Consistent internals-only Solver Needs repairs','',
        'Saved records only. Three proposals per task. Strict = 3/3 correct-feedback successes, 0/3 A0 successes. Exploratory = 2/3 and 0/3. Wrong criteria compare the same A1/A3 package. Missing tasks are unknown, never failures. Success-selected cases are qualitative examples, not representative benchmark rates.','',
        '| Arm | Tier | Cases |','|---|---|---|']
    lines += [f'| {a} | {t} | {n} |' for (a,t),n in sorted(Counter((r['arm'],r['tier']) for r in candidates).items())]
    lines+=['','## Selected cases','','Counts below are successes / completed seeds.','',
            '| Arm | ID | Category | Tier | Correct | A0 | Wrong same | Wrong different |','|---|---|---|---|---|---|---|---|']
    for r in selected:
        values=[f'{r[p+"_solved"]}/{r[p+"_completed"]}' for p in ('correct','A0','wrong_same','wrong_different')]
        lines.append('| '+' | '.join([r['arm'],r['id'],r['category'],r['tier'],*values])+' |')
    lines+=['','## Availability','','| Seed | Arm | Completed |','|---|---|---|']
    for seed in SEEDS:
        for arm in ARMS:lines.append(f'| {seed} | {arm} | {sum((seed,arm,k) in records for k in cases)}/{len(cases)} |')
    lines+=['','## Files to download','',
        'case-studies.zip contains selected case inputs and one representative seed per case, with correct, A0 and available wrong controls. It omits raw SMT queries, trace logs and replay directories. download-paths.txt lists full directories for optional deeper analysis.','',
        '## Warnings','',*warnings]
    (output/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    paths=[]
    with zipfile.ZipFile(output/'case-studies.zip','w',compression=zipfile.ZIP_DEFLATED) as bundle:
        bundle.write(output/'selection.json','selection.json')
        bundle.write(output/'report.md','report.md')
        for row in selected:
            key,arm=row['id'],row['arm'];base=f'{arm}/{key}'
            bundle.write(cases[key]['source'],base+'/input-case.json')
            seed=row['successful_attempts'][0]['seed']
            for a in (arm,'A0','wrong_same_'+arm,'wrong_different_'+arm):
                record=records.get((seed,a,key))
                if not record:continue
                folder=Path(record['folder']);prefix=f'{base}/seed-{seed}/{a}'
                paths.append(str(folder));bundle.write(folder/'task.json',prefix+'/task.json')
                for attempt in sorted(folder.glob('attempt_*')):
                    for name in FILES:
                        f=attempt/name
                        if f.is_file():bundle.write(f,prefix+'/'+attempt.name+'/'+name)
        for name in ('protocols.json',):bundle.write(output/name,name)
    (output/'download-paths.txt').write_text('\n'.join(dict.fromkeys(paths))+'\n',encoding='utf-8')
    print('Report:',output/'report.md');print('Download:',output/'case-studies.zip')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--studies',nargs='+',type=Path,default=[Path(x) for x in (
        'results/solver-needs-feedback-ladder462','results/solver-needs-feedback-ladder462-seed20270115',
        'results/solver-needs-ladder-controls462')])
    p.add_argument('--output',type=Path,default=Path('analysis/consistent-internals-cases'))
    p.add_argument('--top',type=int,default=6,help='Maximum selected cases per correct-feedback arm')
    a=p.parse_args()
    if a.top<1:p.error('--top must be positive')
    run(a)


if __name__=='__main__':main()
