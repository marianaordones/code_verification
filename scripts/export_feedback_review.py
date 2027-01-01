"""Export saved evaluation evidence for offline review; stdlib only, no models/tools."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import zipfile

STUDIES=('solver-needs-feedback-ladder462','solver-needs-feedback-ladder462-seed20270115',
         'solver-needs-ladder-controls462','solver-needs-ladder-prose462',
         'verusbench-feedback-ladder150-v2','verusbench-feedback-ladder150')
ATTEMPT_FILES={'request.json','response.json','candidate.rs','action.json','result.json','verification.json',
               'integrity.json','exposure.json','donor-selection.json','prose-selection.json','context-budget.json',
               'preservation-input.rs','preservation-copy.rs','editor-audit.json','source-context.json'}
ANALYSES=('ladder-controls','feedback-ladder','feedback-ladder-three-seeds','consistent-internals-cases',
          'verusbench-ladder-audit','verusbench-parser-probe')


def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))


def evidence(root):
    for name in ('manifest.json','run.json','comparison.json','comparison.md','preparation.json'):
        p=root/name
        if p.is_file():yield p
    for name in ('manifest.json','preparation-identity.json','preparation-summary.json'):
        p=root/'inputs'/name
        if p.is_file():yield p
    for p in sorted((root/'inputs/cases').glob('*.json')):yield p
    # VerusBench freezes one original source per task.
    for p in sorted((root/'inputs').glob('*/original.rs')):yield p
    for p in sorted((root/'prompts').glob('*.txt')):yield p
    for seed in sorted(root.glob('seed-*')):
        if not seed.is_dir():continue
        for condition in sorted(seed.iterdir()):
            if not condition.is_dir():continue
            for task in sorted(condition.iterdir()):
                if not task.is_dir():continue
                for name in ATTEMPT_FILES|{'task.json'}:
                    p=task/name
                    if p.is_file():yield p
                for attempt in sorted(task.iterdir()):
                    if not attempt.is_dir() or not attempt.name.startswith(('attempt_','proposal_')):continue
                    for name in ATTEMPT_FILES:
                        p=attempt/name
                        if p.is_file():yield p


class Parts:
    def __init__(self,output,limit):self.output=output;self.limit=limit;self.parts=[];self.archive=None;self.index=[]
    def add(self,name,data,source):
        if self.archive is None or self.archive.fp.tell()>=self.limit:
            if self.archive:self.archive.close()
            path=self.output/f'feedback-review-part{len(self.parts)+1:02d}.zip'
            self.parts.append(path);self.archive=zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED)
        self.archive.writestr(name,data)
        self.index.append({'path':name,'part':self.parts[-1].name,'source':str(source),
                           'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    def close(self):
        if self.archive:self.archive.close();self.archive=None


def export(args):
    repo=args.repo.resolve();output=args.output.resolve()
    output.mkdir(parents=True,exist_ok=True)
    if any(output.glob('feedback-review-part*.zip')):raise ValueError('Export ZIPs already exist; choose a fresh --output')
    writer=Parts(output,args.part_mb*1024**2);warnings=[];counts={};omissions=Counter();processed=set()
    def add(path):
        if path in processed:return
        processed.add(path)
        try:
            data=path.read_bytes()
            if path.name=='response.json':
                value=json.loads(data.decode('utf-8-sig'))
                # Preserve exact output text and metrics. The request already stores full inputs.
                for field in ('token_ids','prompt_token_ids','output_token_ids'):
                    if field in value:omissions[field]+=1;value.pop(field)
                if (path.parent/'request.json').exists() and 'rendered_prompt' in value:
                    omissions['rendered_prompt_duplicate']+=1;value.pop('rendered_prompt')
                data=(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()
            writer.add(path.relative_to(repo).as_posix(),data,path)
        except (OSError,ValueError) as error:warnings.append(f'Could not export {path}: {error}')
    try:
        for name in args.studies:
            root=repo/'results'/name
            if not root.is_dir():warnings.append('Study missing: '+str(root));continue
            if output==root or output.is_relative_to(root):raise ValueError('Output must be outside study')
            count=Counter();completed=Counter()
            for path in evidence(root):
                add(path);count[path.name]+=1
                if path.name=='task.json':
                    try:
                        value=read(path);parts=path.relative_to(root).parts
                        completed['/'.join(parts[:2])]+=1
                    except (OSError,ValueError):pass
            counts[name]={'files_by_name':dict(count),'saved_tasks':dict(completed)}
        for name in ANALYSES:
            root=repo/'analysis'/name
            if not root.is_dir():continue
            for path in root.iterdir():
                if path.is_file() and path.suffix in ('.json','.csv','.md','.txt'):add(path)
        # Runtime failures and versions are useful; do not export environment/credential files.
        for pattern in ('vb-ladder-v2-*.out','vb-ladder-v2-*.err','verusbench_ladder_v2.slurm-*.out',
                        'verusbench_ladder_v2.slurm-*.err'):
            for path in (repo/'logs').glob(pattern):add(path)
    finally:writer.close()
    summary={'studies':counts,'warnings':warnings,'omitted_duplicate_fields':dict(omissions),
             'files':writer.index,'parts':[{'name':p.name,'bytes':p.stat().st_size} for p in writer.parts],
             'note':'Saved evidence snapshot, including partial runs. No inference/solver. Response text preserved; duplicated token arrays/rendered inputs omitted. No raw SMT, traces or weights.'}
    (output/'export-index.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    lines=['# Offline feedback review export','','Saved records only, including partial evaluations. Each ZIP part is independently extractable. Download every part and export-index.json.','',
           '| Study | Tasks saved by seed/condition | Responses | Exposures |','|---|---|---|---|']
    for name,c in counts.items():lines.append(f'| {name} | {c["saved_tasks"]} | {c["files_by_name"].get("response.json",0)} | {c["files_by_name"].get("exposure.json",0)} |')
    lines+=['','## Parts','',*[f'- {p.name}: {p.stat().st_size/1024**2:.1f} MiB' for p in writer.parts],
            '','## Warnings','',*warnings]
    (output/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('Export:',output,flush=True)
    for p in writer.parts:print(p.name,f'{p.stat().st_size/1024**2:.1f} MiB',flush=True)
    print('Warnings:',len(warnings),flush=True)
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path('.'))
    p.add_argument('--output',type=Path,default=Path('analysis/feedback-review-export'))
    p.add_argument('--studies',nargs='+',default=list(STUDIES),choices=STUDIES)
    p.add_argument('--part-mb',type=int,default=180,help='Approximate compressed size per independent ZIP')
    args=p.parse_args()
    if args.part_mb<1:p.error('--part-mb must be positive')
    export(args)


if __name__=='__main__':main()
