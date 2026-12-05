import argparse
import copy
import json
import os
from pathlib import Path
import random
import re
import zipfile

from baseline.prompts import ROOT
from baseline.storage import digest, read_json, write_json, write_text

CASES = ('VB-20','VB-63','V-135','VB-34','V-210')
ARMS = ('full','remove_related','instructions_only')
SEEDS = (20261019,20261020,20261021,20261022,20261023)
TERMS = {'VB-20': ('min_list',), 'VB-63': ('candidate!f.?',),
         'V-135': ('count_even',), 'VB-34': ('max_rcur',), 'V-210': ('a_spec',)}
SINGLE = '\n\nCONTROLLED REPAIR TRIAL: You have ONE proposal for the current frozen candidate. Return the same four-field JSON action. Do not plan future proposals. All previously stated proof-preservation rules remain in force.'


def related(item, task):
    text = json.dumps(item, ensure_ascii=False)
    return any(term in text for term in TERMS[task])


def remove_related(base, complement, task):
    base, complement = copy.deepcopy(base), copy.deepcopy(complement)
    receipt = {'base_groups_removed': 0, 'complement_formulas_removed': 0, 'removed_base_formulas': [], 'removed_complement_formulas': []}
    for query in (base or {}).get('queries', []):
        kept, mapping = [], {}
        for index, group in enumerate(query.get('quantifiers', [])):
            if related(group, task):
                receipt['base_groups_removed'] += 1
                receipt['removed_base_formulas'].append(group['quantifier_smt'])
            else:
                mapping[index] = len(kept)
                kept.append(group)
        query['quantifiers'] = kept
        for other in (complement or {}).get('queries', []):
            if other['id'] == query['id']:
                other['observed_profile_for_base_groups'] = [
                    {**p,'base_group_index':mapping[p['base_group_index']]}
                    for p in other.get('observed_profile_for_base_groups', []) if p['base_group_index'] in mapping]
    if complement:
        kept = []
        for formula in complement.get('quantifiers_without_observed_events', []):
            if related(formula, task):
                receipt['complement_formulas_removed'] += 1
                receipt['removed_complement_formulas'].append(formula['quantifier_smt'])
            else:
                kept.append(formula)
        complement['quantifiers_without_observed_events'] = kept
        # Raw collection coverage stays raw. Selection counters describe the
        # original packet, so omit those rather than presenting stale counts.
        complement.pop('selection', None)
    return base, complement, receipt


def replace_block(text, tag, value):
    pattern = r'<'+tag+r'>\s*.*?\s*</'+tag+r'>\s*'
    replacement = '' if value is None else '<'+tag+'>\n'+json.dumps(value,ensure_ascii=False,indent=2)+'\n</'+tag+'>\n'
    if re.search(pattern,text,re.S):
        return re.sub(pattern,lambda _:replacement,text,count=1,flags=re.S)
    if value is not None:
        raise ValueError('Expected saved feedback block: '+tag)
    return text


def messages(original, base, complement):
    result = copy.deepcopy(original)
    result[0]['content'] += SINGLE
    result[1]['content'] = replace_block(result[1]['content'],'solver_internals',base)
    result[1]['content'] = replace_block(result[1]['content'],'complementary_internals',complement)
    return result


def prepare(destination, archive):
    if (destination/'manifest.json').exists():
        validate(destination)
        print('Already prepared:',destination)
        return
    with zipfile.ZipFile(archive) as z:
        prefix = next(n[:-len('manifest.json')] for n in z.namelist() if n.endswith('/study/manifest.json'))
        def read(path):
            return json.loads(z.read(prefix+path))
        original_manifest = read('manifest.json')
        config = original_manifest['config']
        files, cases = {}, []
        for task in CASES:
            winning = next(i for i in (1,2,3) if read(f'with_internals/{task}/attempt_{i:02}/result.json')['success'])
            folder = f'with_internals/{task}/attempt_{winning:02}/'
            request, exposure = read(folder+'request.json'), read(folder+'exposure.json')
            code = re.search(r'<current_program>\n(.*?)\n</current_program>',request['messages'][1]['content'],re.S).group(1)
            if digest(code.encode()) != request['candidate_sha256']:
                raise ValueError('Saved request/candidate mismatch: '+task)
            current_action = json.loads(re.search(r'<current_action>\n(.*?)\n</current_action>',request['messages'][1]['content'],re.S).group(1))
            specification = read(f'inputs/{task}/task.json')
            base, complement = exposure.get('payload'), exposure.get('complement')
            reduced_base,reduced_extra,receipt = remove_related(base,complement,task)
            if receipt['base_groups_removed']+receipt['complement_formulas_removed']==0:
                raise ValueError('No targeted content removed: '+task)
            variants = {'full':messages(request['messages'],base,complement),
                'remove_related':messages(request['messages'],reduced_base,reduced_extra),
                'instructions_only':messages(request['messages'],None,None)}
            data = {'id':task,'source_proposal':winning,'candidate_sha256':request['candidate_sha256'],
                'current_action':current_action,'task':specification,'messages':variants,
                'historical_seed':request['seed']}
            path = destination/'inputs'/task
            write_json(path/'case.json',data)
            write_text(path/'candidate.rs',code)
            write_json(path/'removal.json',receipt)
            # The historical winning action is never stored in the model inputs.
            for name in ('case.json','candidate.rs','removal.json'):
                relative = str((path/name).relative_to(destination))
                files[relative] = digest((path/name).read_bytes())
            cases.append({'id':task,'source_proposal':winning,'removed_base':receipt['base_groups_removed'],
                          'removed_complement':receipt['complement_formulas_removed']})
    write_json(destination/'manifest.json',{'config':config,'cases':cases,'seeds':list(SEEDS),'arms':list(ARMS),
        'files':files,'implementation':implementation(),'source_archive':archive.name,
        'scope':'post-hoc success-selected, one proposal per seed/arm; frozen historical winning-request contexts, not benchmark success rates',
        'tools':original_manifest['tool_hashes']})
    print('Prepared',len(cases),'cases;',len(cases)*len(SEEDS)*len(ARMS),'independent generations')
    print(json.dumps(cases,indent=2))


def implementation():
    paths = [*sorted((ROOT/'internals_ablation').glob('*.py')),
        ROOT/'solver_needs_study/actions.py',ROOT/'solver_needs_study/verify.py',
        ROOT/'baseline/integrity.py',ROOT/'baseline/inference.py']
    return {str(p.relative_to(ROOT)):digest(p.read_bytes()) for p in paths}


def validate(root):
    manifest = read_json(root/'manifest.json')
    if manifest['implementation'] != implementation():
        raise ValueError('Implementation changed; prepare a new study directory')
    for path,sha in manifest['files'].items():
        if digest((root/path).read_bytes())!=sha:
            raise ValueError('Frozen input changed: '+path)
    return manifest


def run(inputs, output, smoke=False):
    from baseline.inference import LocalVLLM
    from baseline.integrity import tokens
    from solver_needs_study.actions import render, parse_response
    from solver_needs_study.verify import StudyVerifier
    from solver_needs_study.download import source
    manifest = validate(inputs)
    source()
    for key,env in (('verus','VERUS_BIN'),('z3','Z3_BIN')):
        if digest(Path(os.environ[env]).read_bytes()) != manifest['tools'][key]['sha256']:
            raise ValueError('Tool binary differs from historical study: '+key)
    config = manifest['config']
    identity = {'inputs_manifest_sha256':digest((inputs/'manifest.json').read_bytes()),'implementation':implementation()}
    if (output/'identity.json').exists() and read_json(output/'identity.json')!=identity:
        raise ValueError('Another experiment already occupies output directory')
    write_json(output/'identity.json',identity)
    model = LocalVLLM(config)
    verifier = StudyVerifier(os.environ['VERUS_BIN'],os.environ['Z3_BIN'],config['verification_timeout'])
    schedule = [(case['id'],seed,arm) for case in manifest['cases'] for seed in manifest['seeds'] for arm in ARMS]
    random.Random(20261130).shuffle(schedule)
    if smoke:
        schedule=[('VB-63',manifest['seeds'][0],arm) for arm in ARMS]
    for task,seed,arm in schedule:
        folder=output/task/f'seed-{seed}'/arm
        if (folder/'result.json').exists():
            continue
        data=read_json(inputs/'inputs'/task/'case.json')
        code=(inputs/'inputs'/task/'candidate.rs').read_text(encoding='utf-8')
        if render(data['task'],data['current_action']) != code:
            raise ValueError('Action cannot reproduce frozen candidate: '+task)
        msg=data['messages'][arm]
        count=len(model.tokenizer.apply_chat_template(msg,tokenize=True,add_generation_prompt=True))
        if count+config['max_tokens']>config['max_model_len']:
            raise ValueError('Prompt exceeds context; no truncation')
        request={'messages':msg,'seed':seed,'input_tokens':count,'candidate_sha256':digest(code.encode())}
        if (folder/'request.json').exists() and read_json(folder/'request.json')!=request:
            raise ValueError('Saved request changed')
        write_json(folder/'request.json',request)
        if not (folder/'response.json').exists():
            write_json(folder/'response.json',model.generate(msg,config,seed))
        response=read_json(folder/'response.json')
        edit_error=None
        try:
            action=parse_response(response['text'])
            candidate=render(data['task'],action)
            if tokens(candidate)==tokens(code) and action['nla']==data['current_action']['nla']:
                raise ValueError('No effective change')
        except (ValueError,TypeError,KeyError) as error:
            action,candidate,edit_error=data['current_action'],code,str(error)
        write_json(folder/'action.json',action)
        write_text(folder/'candidate.rs',candidate)
        if edit_error is None:
            checked=verifier.verify(folder/'candidate.rs',nla=action['nla'],capture=False)
            write_json(folder/'verification.json',checked)
            if checked['error_type']=='verifier_error':
                raise RuntimeError('Infrastructure failure; response retained for resumption')
        else:
            checked={'success':False,'error_type':'edit_rejection','seconds':0}
        write_json(folder/'result.json',{'task':task,'seed':seed,'arm':arm,
            'success':checked['success'] and edit_error is None,'edit_error':edit_error,
            'error_type':checked['error_type'],'verification_seconds':checked['seconds'],
            **{k:response[k] for k in ('input_tokens','output_tokens','inference_seconds','truncated')}})
        print(task,seed,arm,checked['success'] and edit_error is None,flush=True)
        report(inputs,output)


def report(inputs,output):
    manifest=read_json(inputs/'manifest.json')
    all_results=[]
    rows=['# Frozen feedback ablation: five selected cases','',manifest['scope'],'',
        '| Case | Full | Related removed | Instructions only |','|---|---:|---:|---:|']
    for case in manifest['cases']:
        cells=[]
        for arm in ARMS:
            records=[]
            for seed in manifest['seeds']:
                p=output/case['id']/f'seed-{seed}'/arm/'result.json'
                if p.exists():records.append(read_json(p))
            all_results.extend(records)
            cells.append(f'{sum(r["success"] for r in records)}/{len(records)}')
        rows.append('| '+case['id']+' | '+' | '.join(cells)+' |')
    summary={arm:{'completed':sum(r['arm']==arm for r in all_results),
        'solved_trials':sum(r['success'] for r in all_results if r['arm']==arm),
        'input_tokens':sum(r['input_tokens'] for r in all_results if r['arm']==arm)} for arm in ARMS}
    write_json(output/'comparison.json',{'scope':manifest['scope'],'summary':summary,'records':all_results})
    write_text(output/'comparison.md','\n'.join(rows)+'\n')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=('prepare','run','report'))
    parser.add_argument('--inputs',type=Path,default=ROOT/'data/solver-needs-ablation5')
    parser.add_argument('--output',type=Path,default=ROOT/'results/solver-needs-ablation5')
    parser.add_argument('--archive',type=Path,default=ROOT/'download_2026-11-30_17-58-54.zip')
    parser.add_argument('--smoke',action='store_true')
    args=parser.parse_args()
    if args.command=='prepare':prepare(args.inputs,args.archive)
    elif args.command=='run':run(args.inputs,args.output,args.smoke)
    else:report(args.inputs,args.output)


if __name__=='__main__':main()
