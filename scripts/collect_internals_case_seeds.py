"""Bundle frozen selected case studies across seeds; standard library, saved files only."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import tempfile
import zipfile

SEEDS=(20261018,20261228,20270115)
FILES=('request.json','response.json','candidate.rs','action.json','result.json',
       'verification.json','integrity.json','exposure.json','donor-selection.json','context-budget.json')


def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))


def collect(args):
    selection=read(args.selection);selected=selection['selected']
    roots=list(dict.fromkeys(p.resolve() for p in args.studies));output=args.output.resolve()
    if any(output==root or output.is_relative_to(root) for root in roots):raise ValueError('Keep export outside source studies')
    output.mkdir(parents=True,exist_ok=True)
    warnings=[];available=[];protocols=[]
    for root in roots:
        manifest=root/'inputs/manifest.json'
        if not manifest.exists():warnings.append('Missing study: '+str(root));continue
        plan=read(manifest);available.append((root,plan))
        protocols.append({'root':str(root),'config':plan.get('config'),'tools':plan.get('tools'),
                          'manifest_sha256':hashlib.sha256(manifest.read_bytes()).hexdigest()})
    if not available:raise ValueError('No readable study inputs')
    added=set();inventory=[];source_paths=[];case_index=[]
    target=output/'case-studies-all-seeds.zip'
    with tempfile.NamedTemporaryFile(dir=output,suffix='.zip',delete=False) as tmp:temporary=Path(tmp.name)
    try:
        with zipfile.ZipFile(temporary,'w',compression=zipfile.ZIP_DEFLATED) as bundle:
            def add(path,name):
                if name not in added:
                    bundle.write(path,name);added.add(name)
            add(args.selection,'selection.json')
            for item in selected:
                key,arm=item['id'],item['arm']
                if arm not in ('A1','A3') or Path(key).name!=key or '/' in key or '\\' in key:raise ValueError('Invalid selected arm/ID')
                case_sources=[root/'inputs/cases'/f'{key}.json' for root,plan in available if key in plan['ids']]
                if not case_sources:raise ValueError('Selected case missing from manifests: '+key)
                case_values=[read(path) for path in case_sources]
                if any((c['code'],c['paper_label'])!=(case_values[0]['code'],case_values[0]['paper_label']) for c in case_values[1:]):
                    raise ValueError('Conflicting frozen cases: '+key)
                base=f'{arm}/{key}';add(case_sources[0],base+'/input-case.json')
                for seed in args.seeds:
                    for condition in (arm,'A0','wrong_same_'+arm,'wrong_different_'+arm):
                        folders=[root/f'seed-{seed}'/condition/key for root,plan in available
                                 if seed in plan['seeds'] and condition in plan.get('arms',[])
                                 and (root/f'seed-{seed}'/condition/key).exists()]
                        prefix=f'{base}/seed-{seed}/{condition}'
                        if not folders:
                            warnings.append('Missing task folder: '+prefix)
                            inventory.append({'case_arm':arm,'id':key,'seed':seed,'condition':condition,'status':'missing'})
                            continue
                        if len(folders)>1:raise ValueError('Ambiguous duplicate task folders: '+str(folders))
                        folder=folders[0];taskpath=folder/'task.json';task=read(taskpath) if taskpath.exists() else None
                        source_paths.append(str(folder))
                        if task:add(taskpath,prefix+'/task.json')
                        else:warnings.append('Task unfinished or missing task.json: '+str(folder))
                        attempts=sorted(p for p in folder.glob('attempt_*') if p.is_dir())
                        for attempt in attempts:
                            result=read(attempt/'result.json') if (attempt/'result.json').exists() else None
                            called=(result or {}).get('model_called',True)
                            if called and result and not (attempt/'response.json').exists():
                                warnings.append('Missing raw response: '+str(attempt))
                            for name in FILES:
                                path=attempt/name
                                if path.is_file():add(path,prefix+'/'+attempt.name+'/'+name)
                        row={'case_arm':arm,'id':key,'seed':seed,'condition':condition,
                             'status':'complete' if task else 'partial','success':task.get('success') if task else None,
                             'attempts':len(attempts),'source':str(folder)}
                        inventory.append(row)
                case_index.append({'arm':arm,'id':key,'category':item.get('category'),'tier':item.get('tier')})
            summary={'selection_sha256':hashlib.sha256(args.selection.read_bytes()).hexdigest(),
                     'seeds':args.seeds,'cases':case_index,'inventory':inventory,'protocols':protocols,
                     'warnings':warnings,'note':'Same frozen selection, no reranking. Saved records only; no inference or solver. Missing data are not failures.'}
            lines=['# Selected cases across seeds','','Selection reused exactly; no new model/solver calls. No raw SMT queries, traces or replay files.','',
                   '| Package | Case | Seed | Condition | Status | Success | Attempts |','|---|---|---|---|---|---|---|']
            for row in inventory:
                lines.append('| '+' | '.join(str(row.get(k,'—')) for k in ('case_arm','id','seed','condition','status','success','attempts'))+' |')
            lines+=['','## Warnings','',*warnings]
            report='\n'.join(lines)+'\n'
            bundle.writestr('collection.json',json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
            bundle.writestr('report.md',report)
        temporary.replace(target)
    finally:temporary.unlink(missing_ok=True)
    (output/'collection.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (output/'report.md').write_text(report,encoding='utf-8')
    (output/'download-paths.txt').write_text('\n'.join(dict.fromkeys(source_paths))+'\n',encoding='utf-8')
    print('Download:',target)
    print('Case/package pairs:',len(case_index),'Seeds:',args.seeds)
    print('Availability:',dict(Counter(row['status'] for row in inventory)),'Warnings:',len(warnings))
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--selection',type=Path,default=Path('analysis/consistent-internals-cases/selection.json'))
    p.add_argument('--studies',type=Path,nargs='+',default=[Path(x) for x in (
        'results/solver-needs-feedback-ladder462','results/solver-needs-feedback-ladder462-seed20270115',
        'results/solver-needs-ladder-controls462')])
    p.add_argument('--output',type=Path,default=Path('analysis/consistent-internals-cases-all-seeds'))
    p.add_argument('--seeds',type=int,nargs='+',default=list(SEEDS),choices=SEEDS)
    args=p.parse_args();args.seeds=list(dict.fromkeys(args.seeds));collect(args)


if __name__=='__main__':main()
