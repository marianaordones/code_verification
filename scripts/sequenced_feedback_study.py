"""Standardized correct versus category-conditioned wrong feedback trajectories."""
import argparse
from collections import Counter
import copy
import json
import os
from pathlib import Path
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
from baseline.storage import read_json, write_json, write_text, digest
from baseline.integrity import tokens
from feedback_controls import study as base
from category_wrong_controls import mapping
from repair_study.relevance import source_context
from solver_needs_study.actions import EMPTY, parse_response, render
from solver_needs_study.verify import StudyVerifier

ARMS = ('correct', 'wrong_same', 'wrong_different')


def implementation():
    return {**base.implementation(), **{f'scripts/{name}': base.old.code_hash(ROOT / 'scripts' / name)
            for name in ('sequenced_feedback_study.py', 'category_wrong_controls.py')}}


def usable(packet):
    return isinstance(packet, dict) and bool((packet.get('base') or {}).get('queries'))


def choose(sequence, proposal):
    available = [s for s in sequence if s['proposal'] <= proposal]
    if not available:
        return None, {'source_proposal': None, 'fallback': True, 'reason': 'no_prior_usable_packet'}
    selected = max(available, key=lambda s: s['proposal'])
    return selected['packet'], {'source_proposal': selected['proposal'],
        'fallback': selected['proposal'] != proposal,
        'reason': 'latest_available_packet' if selected['proposal'] != proposal else 'corresponding_proposal'}


def prepare(args):
    source, history, output = args.source.resolve(), args.history.resolve(), args.inputs.resolve()
    if any(output == p or p in output.parents or output in p.parents for p in (source, history)):
        raise ValueError('Use a separate preparation directory')
    if output.exists() and any(output.iterdir()):
        validate(output)
        saved = read_json(output / 'manifest.json')
        if saved['generation_seed'] != args.seed or saved['source'] != str(source) or saved['history'] != str(history):
            raise ValueError('Preparation arguments changed')
        print('Reusing complete frozen preparation'); return
    original = read_json(source / 'manifest.json')
    if len(original['ids']) != 462 or len(set(original['ids'])) != 462:
        raise ValueError('Expected 462 unique source IDs')
    for name, expected in original['files'].items():
        if base.old.code_hash(base.old.local_file(source, name)) != expected:
            raise ValueError('Source hash mismatch: ' + name)
    identity = read_json(history / 'correct/identity.json')
    if identity['input_manifest_sha256'] != base.old.code_hash(source / 'manifest.json') or identity['arm'] != 'correct':
        raise ValueError('Donor history was not run from these frozen inputs')
    cases = {k: read_json(source / 'cases' / (k + '.json')) for k in original['ids']}
    sequences, evidence = {}, {}
    for key in original['ids']:
        sequence = []
        initial = base.initial_feedback(source, key)
        if usable(initial): sequence.append({'proposal': 1, 'packet': initial})
        for n in (2, 3):
            folder = history / 'correct' / key / f'attempt_{n:02d}'
            exposure = folder / 'exposure.json'
            if not exposure.exists(): continue
            request = read_json(folder / 'request.json')
            if request.get('arm') != 'correct': raise ValueError('Non-correct donor request')
            packet = read_json(exposure).get('packet')
            evidence[str(exposure)] = base.old.code_hash(exposure)
            if usable(packet): sequence.append({'proposal': n, 'packet': packet})
        sequences[key] = sequence
    donors = [k for k, seq in sequences.items() if seq and seq[0]['proposal'] == 1
              and seq[0]['packet'].get('complement')]
    maps = {'wrong_same': mapping(cases, donors, True, args.seed),
            'wrong_different': mapping(cases, donors, False, args.seed)}
    output.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source / 'cases', output / 'cases')
    shutil.copytree(source / 'packets', output / 'packets')
    # One versioned protocol for all arms: remove the historical FOUR/three mismatch.
    for key, case in cases.items():
        case['system'] = case['system'].replace('at most FOUR total proposals', 'at most THREE total proposals')
        write_json(output / 'cases' / (key + '.json'), case)
    for key, sequence in sequences.items():
        write_json(output / 'sequences' / (key + '.json'), sequence)
    config = copy.deepcopy(original['config']); config['seed'] = args.seed
    plan = {'ids': original['ids'], 'config': config, 'generation_seed': args.seed,
        'tools': original['tools'], 'mapping': maps, 'source': str(source), 'history': str(history),
        'source_manifest_sha256': base.old.code_hash(source / 'manifest.json'),
        'history_identity': identity, 'history_exposure_hashes': evidence,
        'implementation': implementation(), 'proposals': 3,
        'prompt_revision': 'historical system with FOUR replaced by THREE, identical across arms',
        'scope': '462 frozen failures, untuned 14B, three proposals; same prompt/actions/verifier. Correct refreshed; wrong packets follow one saved donor trajectory with latest-prior fallback. Paper labels hidden.',
        'sequence_availability': dict(Counter(','.join(str(x['proposal']) for x in seq) or 'none' for seq in sequences.values()))}
    plan['files'] = {p.relative_to(output).as_posix(): base.old.code_hash(p) for p in output.rglob('*') if p.is_file()}
    write_json(output / 'manifest.json', plan)
    print('Prepared 462 tasks; donor trajectories:', plan['sequence_availability'])


def validate(inputs):
    plan = read_json(inputs / 'manifest.json')
    if plan['implementation'] != implementation(): raise ValueError('Implementation changed; use a new preparation/output')
    if plan['config']['seed'] != plan['generation_seed']: raise ValueError('Seed mismatch')
    for name, expected in plan['files'].items():
        if base.old.code_hash(base.old.local_file(inputs, name)) != expected: raise ValueError('Frozen file changed: ' + name)
    for arm, assignments in plan['mapping'].items():
        for key, value in assignments.items():
            donor = value['donor_id']
            a, b = [read_json(inputs / 'cases' / (k + '.json')) for k in (key, donor)]
            if key == donor or a['family'] == b['family'] or a['candidate_token_sha256'] == b['candidate_token_sha256']:
                raise ValueError('Invalid donor: ' + key)
            if (a['paper_label'] == b['paper_label']) != (arm == 'wrong_same'): raise ValueError('Category mismatch')
    return plan


def run(inputs, output, arm):
    from baseline.inference import LocalVLLM
    from solver_needs_study.download import source
    plan = validate(inputs); source()
    for name, env in [('verus', 'VERUS_BIN'), ('z3', 'Z3_BIN')]:
        if digest(Path(os.environ[env]).read_bytes()) != plan['tools'][name]['sha256']:
            raise ValueError('Native tool differs: ' + name)
    root = output / arm; root.mkdir(parents=True, exist_ok=True)
    identity = {'input_manifest_sha256': base.old.code_hash(inputs / 'manifest.json'),
                'arm': arm, 'implementation': implementation()}
    if (root / 'identity.json').exists():
        if read_json(root / 'identity.json') != identity: raise ValueError('Output identity differs')
    elif any(p.name != '.run.lock' for p in root.iterdir()): raise ValueError('Nonempty output without identity')
    write_json(root / 'identity.json', identity)
    pending = [k for k in plan['ids'] if not (root / k / 'task.json').exists()]
    if not pending: report(inputs, output, arm); return
    config = plan['config']; engine = LocalVLLM(config)
    checker = StudyVerifier(os.environ['VERUS_BIN'], os.environ['Z3_BIN'], config['verification_timeout'])
    for index, key in enumerate(plan['ids'], 1):
        if key not in pending: continue
        case = read_json(inputs / 'cases' / (key + '.json'))
        donor = None if arm == 'correct' else plan['mapping'][arm][key]['donor_id']
        sequence = read_json(inputs / 'sequences' / (donor + '.json')) if donor else []
        code, verification = case['code'], case['verification']
        action, history, attempts = dict(EMPTY), [], []
        for n in range(1, 4):
            folder = root / key / f'attempt_{n:02d}'
            if (folder / 'result.json').exists():
                result = read_json(folder / 'result.json')
            else:
                started = time.perf_counter()
                context = case['initial_context'] if n == 1 else source_context(code, verification)
                if arm == 'correct':
                    if n == 1: packet = base.initial_feedback(inputs, key)
                    else:
                        packet, context = base.refresh(root / key / f'attempt_{n-1:02d}', case,
                            code, verification, action, history, engine.tokenizer, config)
                    selection = {'source_proposal': n, 'fallback': False, 'reason': 'own_current_candidate'}
                else: packet, selection = choose(sequence, n)
                refresh_seconds = time.perf_counter() - started
                request = {'messages': base.messages(case, code, verification, action, history, context, packet=packet),
                    'seed': config['seed'] + n, 'arm': arm, 'donor_id': donor,
                    'candidate_sha256': digest(code.encode()), 'selection': selection}
                count = len(engine.tokenizer.apply_chat_template(request['messages'], tokenize=True, add_generation_prompt=True))
                request['input_tokens'] = count
                if (folder / 'request.json').exists():
                    if read_json(folder / 'request.json') != request: raise ValueError('Saved request differs: ' + str(folder))
                else: write_json(folder / 'request.json', request)
                write_json(folder / 'exposure.json', {'packet': packet, **selection, 'donor_id': donor})
                result = {'attempt': n, 'success': False, 'edit_error': None, 'unchanged': False,
                          'feedback_refresh_seconds': refresh_seconds, **selection}
                if count + config['max_tokens'] > config['max_model_len']:
                    result.update(error_type='context_budget', input_tokens=count)
                else:
                    if not (folder / 'response.json').exists():
                        write_json(folder / 'response.json', engine.generate(request['messages'], config, request['seed']))
                    response = read_json(folder / 'response.json')
                    try:
                        proposed = parse_response(response['text']); candidate = render(case['task'], proposed)
                        unchanged = tokens(candidate) == tokens(code) and proposed['nla'] == action['nla']
                        if unchanged: raise ValueError('No effective proof/solver-setting change')
                    except (ValueError, TypeError, KeyError) as error:
                        proposed, candidate, unchanged = action, code, True
                        result['edit_error'] = str(error)
                    write_json(folder / 'action.json', proposed); write_text(folder / 'candidate.rs', candidate)
                    checked = checker.verify(folder / 'candidate.rs', nla=proposed['nla'], capture=arm == 'correct')
                    if checked['error_type'] == 'verifier_error': raise RuntimeError('Verifier infrastructure failure')
                    write_json(folder / 'verification.json', checked)
                    result.update(success=checked['success'] and result['edit_error'] is None,
                        error_type=checked['error_type'], unchanged=unchanged, nla_enabled=proposed['nla'], law=proposed['law'],
                        verification_seconds=checked['seconds'],
                        **{k: response[k] for k in ('input_tokens', 'output_tokens', 'inference_seconds', 'truncated')})
                write_json(folder / 'result.json', result)
            attempts.append(result)
            if result['success'] or result['error_type'] == 'context_budget': break
            code = (folder / 'candidate.rs').read_text(encoding='utf-8')
            action, verification = read_json(folder / 'action.json'), read_json(folder / 'verification.json')
            history.append({'attempt': n, 'action': action, 'error_type': result['error_type'],
                            'edit_error': result['edit_error'], 'unchanged': result['unchanged']})
        write_json(root / key / 'task.json', {'id': key, 'success': any(a['success'] for a in attempts), 'attempts': attempts})
        print(arm, key, 'solved' if any(a['success'] for a in attempts) else 'failed', flush=True)
        if index % 10 == 0: report(inputs, output, arm)
    report(inputs, output, arm)


def report(inputs, output, arm=None):
    plan = read_json(inputs / 'manifest.json'); summaries = {}
    for label in ((arm,) if arm else ARMS):
        tasks = [read_json(output / label / k / 'task.json') for k in plan['ids'] if (output / label / k / 'task.json').exists()]
        attempts = [a for t in tasks for a in t['attempts']]
        solved = {t['id'] for t in tasks if t['success']}
        labels = {k: read_json(inputs / 'cases' / (k + '.json'))['paper_label'] for k in plan['ids']}
        summaries[label] = {'expected': 462, 'completed': len(tasks), 'solved': len(solved),
            'through_proposal': {str(n): sum(any(a['success'] and a['attempt'] <= n for a in t['attempts']) for t in tasks) for n in (1, 2, 3)},
            'by_category': dict(Counter(labels[k] for k in solved)), 'errors': dict(Counter(a['error_type'] for a in attempts)),
            'edit_errors': dict(Counter(a['edit_error'] for a in attempts if a.get('edit_error'))),
            'nla_enabled_attempts': sum(bool(a.get('nla_enabled')) for a in attempts),
            'law_selected_attempts': sum(a.get('law') is not None for a in attempts),
            'fallback_by_proposal': {str(n): sum(a.get('fallback', False) for a in attempts if a['attempt'] == n) for n in (1, 2, 3)},
            'solved_ids': sorted(solved), 'missing': [k for k in plan['ids'] if not (output / label / k / 'task.json').exists()],
            **{k: sum(a.get(k, 0) for a in attempts) for k in ('input_tokens', 'output_tokens', 'inference_seconds', 'verification_seconds', 'feedback_refresh_seconds', 'truncated')}}
    destination = output / arm if arm else output
    write_json(destination / 'comparison.json', {'scope': plan['scope'], 'seed': plan['generation_seed'], 'summaries': summaries,
        'complete': all(v['completed'] == 462 for v in summaries.values())})
    lines = ['# Sequenced feedback controls', '', plan['scope'], '', '| Arm | Completed | Through 1 | Through 2 | Through 3 |', '|---|---|---|---|---|']
    for k, v in summaries.items(): lines.append(f'| {k} | {v["completed"]}/462 | ' + ' | '.join(str(v['through_proposal'][str(n)]) for n in (1, 2, 3)) + ' |')
    write_text(destination / 'comparison.md', '\n'.join(lines) + '\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=['prepare', 'check', 'run', 'report'])
    p.add_argument('--source', type=Path, default=ROOT / 'data/solver-needs-feedback-controls462')
    p.add_argument('--history', type=Path, default=ROOT / 'results/solver-needs-feedback-controls462-seed20261205')
    p.add_argument('--inputs', type=Path, default=ROOT / 'data/solver-needs-sequenced-feedback462')
    p.add_argument('--output', type=Path, default=ROOT / 'results/solver-needs-sequenced-feedback462-seed20261209')
    p.add_argument('--seed', type=int, default=20261209)
    p.add_argument('--arm', choices=ARMS)
    args = p.parse_args()
    if args.command == 'prepare': prepare(args)
    elif args.command == 'check': validate(args.inputs); print('Frozen experiment: OK')
    elif args.command == 'report': report(args.inputs, args.output, args.arm)
    else:
        if not args.arm: p.error('run requires --arm')
        import fcntl
        folder = args.output / args.arm; folder.mkdir(parents=True, exist_ok=True)
        with (folder / '.run.lock').open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            run(args.inputs, args.output, args.arm)


if __name__ == '__main__': main()
