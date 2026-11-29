import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import time
import sys

from baseline.prompts import ROOT
from baseline.storage import digest, read_json, write_json, write_text
from solver_needs_study.actions import EMPTY, parse_response, render
from solver_needs_study.feedback import internals, messages
from solver_needs_study.verify import StudyVerifier
from .packets import ARMS, dump, structure, restore, payload

CONFIG = ROOT / 'configs/smt-scope-qwen30b.json'
PROMPT = ROOT / 'prompts/smt-scope/system.txt'


def implementation():
    paths = [CONFIG, PROMPT, *sorted((ROOT / 'scope_study').glob('*.py')),
             *sorted((ROOT / 'tools/smt_scope_export').rglob('*.rs')),
             *sorted((ROOT / 'solver_needs_study').glob('*.py')),
             *sorted((ROOT / 'repair_study').glob('*.py')),
             *sorted((ROOT / 'baseline').glob('*.py')),
             *sorted((ROOT / 'diagnostics').glob('*.py')),
             *sorted((ROOT / 'prompts/solver-needs').glob('*.txt'))]
    return {str(p.relative_to(ROOT)): digest(p.read_bytes()) for p in paths}


def tokenizer(config):
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(config['model'], revision=config['model_revision'])


def model_config():
    from huggingface_hub import HfApi
    config = read_json(CONFIG)
    config['model_revision'] = HfApi().model_info(config['model']).sha
    # The old task/action instruction is retained verbatim, with the proposal
    # budget corrected; new interpretation guidance is shared across all arms.
    original = (ROOT / 'prompts/solver-needs/system.txt').read_text(encoding='utf-8')
    config['system_prompt_text'] = original.replace('FOUR', 'THREE') + '\n' + PROMPT.read_text(encoding='utf-8')
    return config


def verifier(config):
    return StudyVerifier(os.environ['VERUS_BIN'], os.environ['Z3_BIN'], config['verification_timeout'])


def build(folder, code, checked, action, history, tok, config):
    from .collect import collect
    if (folder / 'scope-feedback.json').exists():
        return read_json(folder / 'scope-feedback.json')
    # Selection uses the old B layout and exact caps, before restructuring.
    b = internals(folder, code, checked, action, history, tok, config)
    content = {'internals': b['internals'], 'complement': b.get('complement')}
    base = structure(content)
    assert restore(base) == content
    result = {'context': b['context'], 'base': base, 'extras': collect(folder, tok, config),
              'base_content_sha256': digest(dump(content).encode())}
    # Fit once against G; every arm then receives the same retained X/Y.
    omitted = {'X': 0, 'Y': 0}
    result['extras']['availability']['bundles_omitted_for_full_context'] = omitted
    while True:
        msg = prompt(code, checked, action, history, result, 'G', config)
        count = len(tok.apply_chat_template(msg, tokenize=True, add_generation_prompt=True))
        if count + config['max_tokens'] <= config['max_model_len']:
            break
        available = [key for key in ('X','Y') if result['extras'][key]]
        if not available:
            raise ValueError('Structured C alone exceeds context; original B content will not be truncated')
        key = max(available, key=lambda k: len(tok.encode(dump(result['extras'][k]), add_special_tokens=False)))
        result['extras'][key].pop()
        omitted[key] += 1
    write_json(folder / 'scope-feedback.json', result)
    return result


def prepare(root, source=None):
    from solver_needs_study.download import source as download
    from solver_needs_study.data import selected_cases, split_task
    download()
    if (root / 'manifest.json').exists():
        validate(root)
        print('Already prepared:', root)
        return
    settings = root / 'preparation.json'
    if settings.exists():
        prep = read_json(settings)
        if prep['implementation'] != implementation():
            raise ValueError('Code changed during preparation; use a new output directory')
        config = prep['config']
    else:
        config = model_config()
        write_json(settings, {'config': config, 'implementation': implementation()})
    tok, check = tokenizer(config), verifier(config)
    native_selftest(root)
    rows = selected_cases(100)
    if source:
        previous = read_json(source / 'manifest.json')
        if [c['id'] for c in previous['cases']] != [r['id'] for r in rows]:
            raise ValueError('Source must contain exactly the same frozen 100 task IDs in the same order')
        previous_config = previous['config']
        for key in ('internals_token_budget','complement_token_budget','max_quantifiers','max_instances_each'):
            if previous_config.get(key) != config[key]:
                raise ValueError('Source is not the required B configuration: ' + key)
    cases = []
    for row in rows:
        folder = root / 'inputs' / row['id']
        if not (folder / 'verification.json').exists():
            if source:
                origin = source / 'inputs' / row['id']
                for name in ('task.json', 'candidate.rs', 'verification.json', 'feedback.json'):
                    if not (origin / name).is_file():
                        raise ValueError(f'Missing frozen input: {origin / name}')
                b = read_json(origin / 'feedback.json')
                if not b.get('complement'):
                    raise ValueError('Source must be the base24k + complement16k study, not base-only')
                shutil.copytree(origin, folder, dirs_exist_ok=True)
                # Ignore any previous structured/advanced cache, retain B evidence.
                for name in ('scope-feedback.json',):
                    (folder / name).unlink(missing_ok=True)
                if (folder / 'scope').exists():
                    raise ValueError('Source contains a Scope cache: choose an original B input directory')
            else:
                task = split_task(row)
                write_json(folder / 'task.json', {k: v for k, v in task.items() if k != 'reference'})
                write_text(folder / 'candidate.rs', render(task, EMPTY))
                checked = check.verify(folder / 'candidate.rs')
                if checked['error_type'] == 'verifier_error':
                    raise RuntimeError('Verus infrastructure error')
                write_json(folder / 'verification.json', checked)
        checked = read_json(folder / 'verification.json')
        code = (folder / 'candidate.rs').read_text(encoding='utf-8')
        evidence = build(folder, code, checked, EMPTY, [], tok, config)
        audit = audit_evidence(code, checked, EMPTY, [], evidence, tok, config)
        write_json(folder / 'scope-audit.json', audit)
        if not audit['fits_all_arms']:
            raise ValueError('Initial prompt exceeds context: ' + row['id'])
        cases.append({'id': row['id'], 'paper_label': row['paper_label']})
        print('Prepared', row['id'], flush=True)
    files = {str(p.relative_to(root)): digest(p.read_bytes()) for p in (root / 'inputs').rglob('*') if p.is_file()}
    coverage = {'X_inputs': 0, 'Y_inputs': 0}
    for case in cases:
        packet = read_json(root / 'inputs' / case['id'] / 'scope-feedback.json')
        coverage['X_inputs'] += bool(packet['extras']['X'])
        coverage['Y_inputs'] += bool(packet['extras']['Y'])
    write_json(root / 'coverage.json', coverage)
    if not coverage['X_inputs'] or not coverage['Y_inputs']:
        raise RuntimeError('No usable X or Y on all initial inputs; inspect coverage.json and Scope logs before inference')
    manifest = {'config': config, 'cases': cases, 'files': files, 'implementation': implementation(),
        'source': str(source) if source else 'fresh B selection',
        'scope_commit': '665f9263c6102ff63494dafb39976d015c675951',
        'tools': {k: digest(Path(os.environ[k]).read_bytes()) for k in ('VERUS_BIN', 'Z3_BIN', 'SMT_SCOPE_EXPORTER')}}
    write_json(root / 'manifest.json', manifest)
    write_json(root / 'selected_ids.json', [c['id'] for c in cases])
    report(root)


def native_selftest(root):
    from baseline.verifier import execute
    from diagnostics.z3_internals import api_env
    folder = root / 'native-selftest'
    if (folder / 'passed.json').exists():
        return
    write_text(folder / 'query.smt2', '(declare-fun f (Int) Int)\n'
        '(assert (forall ((x Int)) (! (> (f x) 0) :pattern ((f x)) :qid scope_control)))\n'
        '(assert (< (f 0) 0))\n(check-sat)\n')
    call = execute([sys.executable, '-m', 'scope_study', 'native-worker',
        '--query', str((folder/'query.smt2').resolve()), '--output', str(folder.resolve())], 20, env=api_env())
    write_json(folder / 'replay-process.json', call)
    if call['returncode'] != 0 or call['timed_out']:
        raise RuntimeError('Native replay self-test failed; inspect native-selftest/replay-process.json')
    call = execute([os.environ['SMT_SCOPE_EXPORTER'], str((folder/'trace.log').resolve()),
        str((folder/'export.json').resolve())], 90)
    write_json(folder / 'export-process.json', call)
    if call['returncode'] != 0 or call['timed_out']:
        raise RuntimeError('SMT Scope parser self-test failed; inspect native-selftest/export-process.json')
    data = read_json(folder/'export.json')
    if not data['instances'] or read_json(folder/'replay.json')['result'] != 'unsat':
        raise RuntimeError('Native control did not expose expected instantiation evidence')
    write_json(folder / 'passed.json', {'instances': len(data['instances']), 'proof_steps': len(data['proofs'])})


def validate(root):
    data = read_json(root / 'manifest.json')
    if data['implementation'] != implementation():
        raise ValueError('Code/prompts changed: use a new study directory. Reporting remains possible.')
    for name, expected in data['files'].items():
        if digest((root / name).read_bytes()) != expected:
            raise ValueError('Frozen input changed: ' + name)
    for key, expected in data['tools'].items():
        if digest(Path(os.environ[key]).read_bytes()) != expected:
            raise ValueError('Tool changed: ' + key)
    return data


def prompt(code, checked, action, history, evidence, arm, config):
    msg = messages(code, checked, action, evidence['context'], None, history, config=config)
    block = payload(evidence['base'], evidence['extras'], arm)
    msg[-1]['content'] += '\n<structured_solver_feedback>\n' + dump(block) + '\n</structured_solver_feedback>'
    return msg


def audit_evidence(code, checked, action, history, evidence, tok, config):
    costs = {arm: len(tok.apply_chat_template(prompt(code, checked, action, history, evidence, arm, config),
        tokenize=True, add_generation_prompt=True)) for arm in ARMS}
    return {'prompt_tokens': costs, 'fits_all_arms': all(n+config['max_tokens'] <= config['max_model_len'] for n in costs.values()),
        'X_tokens': len(tok.encode(dump(evidence['extras']['X']), add_special_tokens=False)),
        'Y_tokens': len(tok.encode(dump(evidence['extras']['Y']), add_special_tokens=False)),
        'availability': evidence['extras']['availability']}


class Inference:
    def __init__(self, config):
        from huggingface_hub import snapshot_download
        from vllm import LLM
        local = ROOT / '.cluster/models' / config['model'].split('/')[-1] / config['model_revision']
        snapshot_download(config['model'], revision=config['model_revision'], local_dir=local,
                          allow_patterns=['*.json', '*.safetensors', '*.txt', '*.model', '*.jinja'], max_workers=1)
        self.engine = LLM(model=str(local), tokenizer=str(local), dtype='bfloat16',
            tensor_parallel_size=config['tensor_parallel_size'], max_model_len=config['max_model_len'],
            max_num_seqs=1, max_num_batched_tokens=2048, enable_chunked_prefill=True,
            gpu_memory_utilization=0.90, enforce_eager=True, generation_config='vllm', seed=config['seed'])
        self.tokenizer = self.engine.get_tokenizer()

    def generate(self, msg, config, seed):
        from vllm import SamplingParams
        rendered = self.tokenizer.apply_chat_template(msg, tokenize=False, add_generation_prompt=True)
        started = time.perf_counter()
        output = self.engine.generate([rendered], SamplingParams(temperature=config['temperature'],
            top_p=config['top_p'], top_k=20, max_tokens=config['max_tokens'], seed=seed), use_tqdm=False)[0]
        response = output.outputs[0]
        return {'text': response.text, 'input_tokens': len(output.prompt_token_ids),
            'output_tokens': len(response.token_ids), 'truncated': response.finish_reason == 'length',
            'inference_seconds': time.perf_counter()-started}


def run(root, smoke=False):
    manifest = validate(root)
    config = manifest['config']
    inference, check = Inference(config), verifier(config)
    selected = manifest['cases'][:1] if smoke else manifest['cases']
    for case in selected:
        frozen = root / 'inputs' / case['id']
        for arm in ARMS:
            code = (frozen / 'candidate.rs').read_text(encoding='utf-8')
            task, checked = read_json(frozen / 'task.json'), read_json(frozen / 'verification.json')
            evidence = read_json(frozen / 'scope-feedback.json')
            action, history, records = dict(EMPTY), [], []
            if checked['success']:
                write_json(root / arm / case['id'] / 'task.json', {'initially_verified': True, 'success': False, 'attempts': []})
                continue
            for index in range(1, config['max_attempts']+1):
                folder = root / arm / case['id'] / f'attempt_{index:02}'
                if not (folder / 'result.json').exists():
                    msg = prompt(code, checked, action, history, evidence, arm, config)
                    count = len(inference.tokenizer.apply_chat_template(msg, tokenize=True, add_generation_prompt=True))
                    if count + config['max_tokens'] > config['max_model_len']:
                        raise ValueError(f'Context does not fit: {case["id"]}/{arm}/{index}; no silent truncation')
                    request = {'messages': msg, 'input_tokens': count, 'reserved_output_tokens': config['max_tokens'],
                        'seed': config['seed']+index, 'candidate_sha256': digest(code.encode()),
                        'base_content_sha256': evidence['base_content_sha256'],
                        'X_sha256': digest(dump(evidence['extras']['X']).encode()) if arm in ('CX','G') else None,
                        'Y_sha256': digest(dump(evidence['extras']['Y']).encode()) if arm in ('CY','G') else None}
                    if (folder / 'request.json').exists() and read_json(folder / 'request.json') != request:
                        raise ValueError('Saved request changed')
                    write_json(folder / 'request.json', request)
                    if not (folder / 'response.json').exists():
                        write_json(folder / 'response.json', inference.generate(msg, config, request['seed']))
                    response = read_json(folder / 'response.json')
                    edit_error = None
                    proposed = action
                    new_code = code
                    try:
                        proposed = parse_response(response['text'])
                        new_code = render(task, proposed)
                        from baseline.integrity import tokens
                        if tokens(new_code) == tokens(code) and proposed['nla'] == action['nla']:
                            raise ValueError('No effective proof/solver-setting change')
                    except (ValueError, TypeError, KeyError) as error:
                        proposed, new_code, edit_error = action, code, str(error)
                    write_json(folder / 'action.json', proposed)
                    write_text(folder / 'candidate.rs', new_code)
                    outcome = check.verify(folder / 'candidate.rs', nla=proposed['nla'])
                    if outcome['error_type'] == 'verifier_error':
                        raise RuntimeError('Infrastructure error; response saved, attempt not finalized')
                    write_json(folder / 'verification.json', outcome)
                    write_json(folder / 'result.json', {'attempt': index, 'success': outcome['success'] and edit_error is None,
                        'edit_error': edit_error, 'error_type': outcome['error_type'], **{k: response[k] for k in
                        ('input_tokens','output_tokens','inference_seconds','truncated')}})
                result = read_json(folder / 'result.json')
                records.append(result)
                if result['success']:
                    break
                code = (folder / 'candidate.rs').read_text(encoding='utf-8')
                action, checked = read_json(folder / 'action.json'), read_json(folder / 'verification.json')
                history.append({'attempt': index, 'action': action, 'edit_error': result['edit_error'], 'error_type': result['error_type']})
                if index < config['max_attempts']:
                    evidence = build(folder, code, checked, action, history, inference.tokenizer, config)
            write_json(root / arm / case['id'] / 'task.json', {'id': case['id'],
                'success': any(r['success'] for r in records), 'attempts': records})
            print(arm, case['id'], records[-1]['success'], flush=True)
        report(root)


def report(root):
    manifest = read_json(root / 'manifest.json')
    rows, summaries = [], {}
    for arm in ARMS:
        results = [read_json(root / arm / c['id'] / 'task.json') for c in manifest['cases']
                   if (root / arm / c['id'] / 'task.json').exists()]
        curve = {str(n): sum(any(a['success'] and a['attempt'] <= n for a in r['attempts']) for r in results)
                 for n in (1,2,3)}
        summaries[arm] = {'completed': len(results), 'expected': len(manifest['cases']), 'solved_by_attempt': curve}
        rows.append(f'| {arm} | {len(results)}/{len(manifest["cases"])} | {curve["1"]} | {curve["2"]} | {curve["3"]} |')
    pairs = {}
    for left, right in (('C','CX'),('C','CY'),('C','G'),('CX','G'),('CY','G')):
        both, only_left, only_right, neither, missing = [], [], [], [], []
        for case in manifest['cases']:
            paths = [root / arm / case['id'] / 'task.json' for arm in (left,right)]
            if not all(p.exists() for p in paths):
                missing.append(case['id'])
                continue
            a, b = [read_json(p)['success'] for p in paths]
            (both if a and b else only_left if a else only_right if b else neither).append(case['id'])
        pairs[f'{left}_vs_{right}'] = {'both': both, 'only_left': only_left, 'only_right': only_right,
                                      'neither': neither, 'missing': missing}
    write_json(root / 'comparison.json', {'summaries': summaries, 'paired': pairs,
        'scope': 'four-arm repair-only study; C is not a no-internals control'})
    write_text(root / 'comparison.md', '# SMT Scope: four feedback arms\n\n| Arm | Completed | Through 1 | Through 2 | Through 3 |\n|---|---|---|---|---|\n'+'\n'.join(rows)+'\n')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('prepare','run','report','native-worker'))
    parser.add_argument('--study', type=Path, default=ROOT/'results/smt-scope-qwen30b-100')
    parser.add_argument('--source', type=Path)
    parser.add_argument('--query', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--smoke', action='store_true')
    args = parser.parse_args()
    if args.command == 'native-worker':
        from .collect import native_worker
        native_worker(args.query, args.output)
    elif args.command == 'prepare':
        prepare(args.study.resolve(), args.source.resolve() if args.source else None)
    elif args.command == 'run':
        run(args.study.resolve(), args.smoke)
    else:
        report(args.study.resolve())


if __name__ == '__main__':
    main()
