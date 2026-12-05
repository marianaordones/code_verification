"""Three-proposal replication: refreshed correct internals, frozen wrong, frozen prose."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import copy
import json
import os
from pathlib import Path
import random
import time
from types import SimpleNamespace

from baseline.prompts import ROOT
from baseline.storage import digest, read_json, write_json, write_text
from baseline.integrity import tokens
from repair_study.relevance import source_context
from shuffled_internals import study as old
from solver_needs_study.actions import EMPTY, parse_response, render
from solver_needs_study.feedback import internals
from solver_needs_study.verify import StudyVerifier

ARMS = ('correct', 'wrong', 'irrelevant')
DEFAULT_INPUTS = ROOT / 'data/solver-needs-feedback-controls462'
DEFAULT_OUTPUT = ROOT / 'results/solver-needs-feedback-controls462-seed20261205'


def implementation():
    paths = [*Path(__file__).parent.glob('*.py'), ROOT / 'solver_needs_study/feedback.py',
             ROOT / 'solver_needs_study/complement.py', ROOT / 'repair_study/worker.py',
             ROOT / 'diagnostics/z3_internals.py', ROOT / 'diagnostics/z3_probe.py',
             ROOT / 'baseline/obligation.py']
    return {**old.implementation(), **{p.relative_to(ROOT).as_posix(): old.code_hash(p) for p in paths}}


def packet_block(packet):
    if packet is None: return ''
    result = ''
    if (packet.get('base') or {}).get('queries'):
        result += '<solver_internals>\n' + json.dumps(packet['base'], ensure_ascii=False, indent=2) + '\n</solver_internals>\n'
    if packet.get('complement'):
        result += '<complementary_internals>\n' + json.dumps(packet['complement'], ensure_ascii=False, indent=2) + '\n</complementary_internals>\n'
    return result


def messages(case, code, verification, action, history, context, *, packet=None, prose=None):
    if packet is not None and prose is not None: raise ValueError('Cannot mix prose and internals')
    user = case['conventional_template']
    for key, value in [('current_program', code), ('current_action', json.dumps(action, ensure_ascii=False)),
                       ('verus_diagnostics', verification['stdout'] + '\n' + verification['stderr']),
                       ('source_failure_context', json.dumps(context, ensure_ascii=False, indent=2)),
                       ('attempt_history', json.dumps(history, ensure_ascii=False))]:
        user = old.replace_tag(user, key, value)
    block = packet_block(packet)
    if prose: block = '<additional_context>\n' + prose + '\n</additional_context>\n'
    ending = 'Return only the four-field JSON action.'
    if user.count(ending) != 1: raise ValueError('Historical prompt template changed')
    return [{'role': 'system', 'content': case['system']},
            {'role': 'user', 'content': user.replace(ending, block + ending)}]


def literary_body(raw):
    start = raw.find('It is a truth universally acknowledged,')
    end = raw.find('*** END OF THE PROJECT GUTENBERG EBOOK')
    if start < 0 or end <= start: raise ValueError('Unexpected Gutenberg edition/markers')
    return raw[start:end].strip()


def match_prose(case, packet, body, encoded, tokenizer, seed, target_override=None):
    # Match complete initial prompt length, including the respective wrappers.
    target = target_override if target_override is not None else tokenizer.count(
        messages(case, case['code'], case['verification'], EMPTY, [], case['initial_context'], packet=packet), generation=True)
    if not packet_block(packet):
        return '', {'target_prompt_tokens': target, 'actual_prompt_tokens': target,
                    'difference_tokens': 0, 'additional_tokens': 0, 'reason': 'no_correct_initial_packet'}
    base = tokenizer.count(messages(case, case['code'], case['verification'], EMPTY, [], case['initial_context']), generation=True)
    wanted = target - base
    rng = random.Random(str(seed) + ':' + case['id'])
    # Use a contiguous excerpt, never repeat the book to reach the requested length.
    offsets = encoded.offsets
    if len(offsets) < wanted + 2048: raise ValueError('Literary corpus too short')
    begin = rng.randrange(0, len(offsets) - wanted - 2048)
    n = max(1, wanted - 12)
    best = None
    for _ in range(12):
        text = body[offsets[begin][0]:offsets[begin + n][0]].strip()
        actual = tokenizer.count(messages(case, case['code'], case['verification'], EMPTY, [],
                                          case['initial_context'], prose=text), generation=True)
        candidate = (abs(actual - target), text, actual, n)
        if best is None or candidate[0] < best[0]: best = candidate
        if abs(actual - target) <= 2: break
        n = max(1, min(len(offsets) - begin - 1, n + target - actual))
    error, text, actual, n = best
    if error > 8: raise ValueError('Prose length matching failed: ' + case['id'])
    return text, {'target_prompt_tokens': target, 'actual_prompt_tokens': actual,
                  'difference_tokens': actual - target, 'additional_tokens': actual - base,
                  'corpus_token_start': begin, 'corpus_token_end': begin + n}


def prepare(inputs, tokenizer, seed=20261205):
    if (inputs / 'manifest.json').exists(): raise ValueError('Already prepared; use check or a fresh directory')
    allowed = {'pride-and-prejudice-source.txt', 'cases', 'prose'}
    if any(p.name not in allowed for p in inputs.iterdir()):
        raise ValueError('Preparation output contains unknown files; use a new directory')
    # An interrupted preparation may be restarted: all cases/prose are regenerated
    # deterministically, and the final manifest is only written after completion.
    raw = (inputs / 'pride-and-prejudice-source.txt').read_text(encoding='utf-8-sig')
    body = literary_body(raw)
    # Native Encoding.offsets materializes a large Python list on access.
    # Retain it once rather than copying it for every task.
    encoded = SimpleNamespace(offsets=tokenizer.native.encode(body, add_special_tokens=False).offsets)
    cases, packets, mapping, source_receipts, historical_counts = {}, {}, {}, [], {}
    for batch in ('100', '362'):
        folder = ROOT / ('data/solver-needs-shuffled-internals' + batch)
        plan = old.validate(folder)
        source_receipts.append({'batch': batch, 'manifest_sha256': old.code_hash(folder / 'manifest.json')})
        if batch == '100': config, tools = copy.deepcopy(plan['config']), plan['tools']
        else:
            assert plan['tools'] == tools
            for key in ('model', 'model_revision', 'temperature', 'top_p', 'top_k', 'max_model_len', 'max_tokens',
                        'internals_token_budget', 'complement_token_budget', 'max_quantifiers', 'max_instances_each'):
                assert plan['config'].get(key) == config.get(key), key
        for key in plan['ids']:
            if key in cases: raise ValueError('Duplicate task: ' + key)
            cases[key] = read_json(folder / 'cases' / (key + '.json'))
            mapping[key] = plan['mapping'][key]
        for path in (folder / 'packets').glob('*.json'):
            if path.stem in packets: raise ValueError('Duplicate packet ID')
            packets[path.stem] = read_json(path)
        # Reuse measured model input lengths only after exact message/rendered
        # prompt equality. This avoids retokenizing the same large SMT blocks.
        historical_zip = (ROOT / 'download_2026-11-30_17-58-54.zip' if batch == '100' else
                          Path.home() / 'Downloads/code_veri/download_2026-12-02_12-53-31.zip')
        if historical_zip.exists():
            saved = old.Source(historical_zip)
            try:
                if digest(saved.text('manifest.json').encode()) != plan['source_manifest_sha256']:
                    raise ValueError('Historical source receipt differs')
                for key in plan['ids']:
                    case = cases[key]
                    actual = messages(case, case['code'], case['verification'], EMPTY, [], case['initial_context'], packet=packets.get(key))
                    request = saved.json(f'with_internals/{key}/attempt_01/request.json')
                    if request['messages'] != actual: continue
                    response = saved.json(f'with_internals/{key}/attempt_01/response.json')
                    rendered = ''.join('<|im_start|>' + t['role'] + '\n' + t['content'] + '<|im_end|>\n' for t in actual) + '<|im_start|>assistant\n'
                    if response.get('rendered_prompt') == rendered:
                        historical_counts[key] = response['input_tokens']
            finally: saved.close()
    assert len(cases) == 462
    expected = read_json(ROOT / 'configs/solver-needs-tasks100.json')['ids'] + read_json(ROOT / 'configs/solver-needs-tasks-remaining362.json')['ids']
    assert set(expected) == set(cases)
    config.update(seed=seed, max_attempts=3, max_num_seqs=1, max_num_batched_tokens=2048)
    def prepare_one(key):
        case = cases[key]
        packet = packets.get(key)
        assert bool(packet) == case['recipient_initial_packet_available']
        prose, measurement = match_prose(case, packet, body, encoded, tokenizer, seed, historical_counts.get(key))
        measurement['correct_count_source'] = 'historical_response_exact_prompt_match' if key in historical_counts else 'tokenized_locally'
        for arm, kwargs in [('correct', {'packet': packet}), ('wrong', {'packet': packets[mapping[key]['donor_id']]}),
                            ('irrelevant', {'prose': prose})]:
            if arm == 'correct': count = measurement['target_prompt_tokens']
            elif arm == 'irrelevant': count = measurement['actual_prompt_tokens']
            else:
                prompt = messages(case, case['code'], case['verification'], EMPTY, [], case['initial_context'], **kwargs)
                previous_prompt = old.messages(case, kwargs['packet'], case['code'], case['verification'], EMPTY, [], case['initial_context'])
                count = mapping[key]['initial_prompt_tokens'] if prompt == previous_prompt else tokenizer.count(prompt, generation=True)
            if count + config['max_tokens'] > config['max_model_len']:
                raise ValueError('Initial context does not fit: ' + arm + '/' + key)
            measurement[arm + '_initial_prompt_tokens'] = count
        write_json(inputs / 'cases' / (key + '.json'), case)
        write_text(inputs / 'prose' / (key + '.txt'), prose)
        return key, measurement
    measurements = {}
    # Read-only tokenizer; independent files and deterministic per-ID RNG.
    with ThreadPoolExecutor(max_workers=4) as pool:
        for i, (key, measurement) in enumerate(pool.map(prepare_one, expected), 1):
            measurements[key] = measurement
            if i % 50 == 0: print('Prepared', i, '/462', flush=True)
    for key, packet in packets.items(): write_json(inputs / 'packets' / (key + '.json'), packet)
    write_json(inputs / 'length-matching.json', measurements)
    plan = {'ids': expected, 'config': config, 'tools': tools, 'mapping': mapping,
            'implementation': implementation(), 'source_receipts': source_receipts,
            'correct_initial_available': len(packets), 'generation_seed': seed,
            'historical_generation_seed': 20261018, 'donor_mapping_seed': 20261202,
            'prose_source': {'title': 'Pride and Prejudice', 'author': 'Jane Austen',
                'url': 'https://www.gutenberg.org/ebooks/1342', 'download_url': 'https://www.gutenberg.org/ebooks/1342.txt.utf-8',
                'scope': 'contiguous narrative excerpts; front matter and Gutenberg footer excluded',
                'raw_sha256': old.code_hash(inputs / 'pride-and-prejudice-source.txt')},
            'policies': {'correct': 'saved own initial packet; refreshed after failures as in historical correct run',
                         'wrong': 'same historical donor mapping; initial donor packet frozen across proposals',
                         'irrelevant': 'contiguous nontechnical literary prose; initial own correct prompt length matched within eight tokens; frozen across proposals'},
            'scope': '462 frozen Solver Needs failures; untuned Qwen2.5-Coder-14B; three proposals; new common seed; historical protocol replication, not a fully isolated content-only comparison.'}
    plan['files'] = {p.relative_to(inputs).as_posix(): old.code_hash(p) for p in inputs.rglob('*') if p.is_file()}
    write_json(inputs / 'manifest.json', plan)
    print('Prepared 462 tasks; own initial packets:', len(packets), flush=True)


def validate(inputs):
    plan = read_json(inputs / 'manifest.json')
    if plan['implementation'] != implementation(): raise ValueError('Code changed; use a new preparation/output')
    if len(plan['ids']) != 462 or len(set(plan['ids'])) != 462: raise ValueError('Expected 462 unique tasks')
    for name, expected in plan['files'].items():
        if old.code_hash(old.local_file(inputs, name)) != expected: raise ValueError('Input changed: ' + name)
    for key, assignment in plan['mapping'].items():
        donor = assignment['donor_id']
        recipient, other = [read_json(inputs / 'cases' / (k + '.json')) for k in (key, donor)]
        if key == donor or recipient['family'] == other['family'] or recipient['candidate_token_sha256'] == other['candidate_token_sha256']:
            raise ValueError('Invalid donor mapping: ' + key)
    return plan


def initial_feedback(inputs, key):
    path = inputs / 'packets' / (key + '.json')
    return read_json(path) if path.exists() else None


def refresh(folder, case, code, verification, action, history, tokenizer, config):
    def builder(c, v, a, context, payload, h, **kwargs):
        return messages(case, c, v, a, h, context,
                        packet={'base': payload, 'complement': kwargs.get('complement')})
    value = internals(folder, code, verification, action, history, tokenizer, config,
                      message_builder=builder, feedback_name='replication-feedback.json')
    return {'base': value['internals'], 'complement': value.get('complement')}, value['context']


def run(inputs, output, arm):
    from baseline.inference import LocalVLLM
    from solver_needs_study.download import source
    plan = validate(inputs)
    source()
    for name, env in [('verus', 'VERUS_BIN'), ('z3', 'Z3_BIN')]:
        if digest(Path(os.environ[env]).read_bytes()) != plan['tools'][name]['sha256']:
            raise ValueError('Native binary differs: ' + name)
    root = output / arm
    root.mkdir(parents=True, exist_ok=True)
    identity = {'input_manifest_sha256': old.code_hash(inputs / 'manifest.json'), 'arm': arm,
                'implementation': implementation(), 'seed': plan['generation_seed']}
    if (root / 'identity.json').exists():
        if read_json(root / 'identity.json') != identity: raise ValueError('Another study occupies this output')
    elif any(p.name != '.run.lock' for p in root.iterdir()): raise ValueError('Nonempty output lacks identity')
    write_json(root / 'identity.json', identity)
    pending = [key for key in plan['ids'] if not (root / key / 'task.json').exists()]
    if not pending: report(inputs, output, arm); return
    config = plan['config']
    engine = LocalVLLM(config)
    checker = StudyVerifier(os.environ['VERUS_BIN'], os.environ['Z3_BIN'], config['verification_timeout'])
    for task_index, key in enumerate(plan['ids'], 1):
        if key not in pending: continue
        case = read_json(inputs / 'cases' / (key + '.json'))
        donor = plan['mapping'][key]['donor_id']
        packet = initial_feedback(inputs, key if arm == 'correct' else donor) if arm != 'irrelevant' else None
        prose = (inputs / 'prose' / (key + '.txt')).read_text(encoding='utf-8') if arm == 'irrelevant' else None
        code, verification, context = case['code'], case['verification'], case['initial_context']
        action, history, attempts = dict(EMPTY), [], []
        for number in range(1, 4):
            folder = root / key / f'attempt_{number:02d}'
            if number > 1 and arm == 'correct':
                previous = root / key / f'attempt_{number-1:02d}'
                started = time.perf_counter()
                packet, context = refresh(previous, case, code, verification, action, history, engine.tokenizer, config)
                refresh_seconds = time.perf_counter() - started
            else:
                context = case['initial_context'] if number == 1 else source_context(code, verification)
                refresh_seconds = 0
            if (folder / 'result.json').exists():
                result = read_json(folder / 'result.json')
            else:
                prompt = messages(case, code, verification, action, history, context, packet=packet, prose=prose)
                count = len(engine.tokenizer.apply_chat_template(prompt, tokenize=True, add_generation_prompt=True))
                request = {'messages': prompt, 'seed': config['seed'] + number, 'input_tokens': count,
                           'arm': arm, 'donor_id': donor if arm == 'wrong' else None,
                           'candidate_sha256': digest(code.encode()), 'feedback_refresh_seconds': refresh_seconds,
                           'own_internals_exposed': arm == 'correct' and bool((packet or {}).get('base')),
                           'irrelevant_text_exposed': bool(prose)}
                if (folder / 'request.json').exists():
                    saved = read_json(folder / 'request.json')
                    # Wall time is not part of prompt identity on resume.
                    if any(saved[k] != request[k] for k in request if k != 'feedback_refresh_seconds'):
                        raise ValueError('Saved request differs: ' + str(folder))
                    request = saved
                else: write_json(folder / 'request.json', request)
                write_json(folder / 'exposure.json', {'packet': packet, 'prose_sha256': digest(prose.encode()) if prose else None})
                if count + config['max_tokens'] > config['max_model_len']:
                    result = {'attempt': number, 'success': False, 'error_type': 'context_budget',
                              'edit_error': None, 'unchanged': True, 'input_tokens': count}
                else:
                    if not (folder / 'response.json').exists():
                        write_json(folder / 'response.json', engine.generate(prompt, config, request['seed']))
                    response = read_json(folder / 'response.json')
                    edit_error = None
                    try:
                        proposed = parse_response(response['text'])
                        candidate = render(case['task'], proposed)
                        unchanged = tokens(candidate) == tokens(code) and proposed['nla'] == action['nla']
                        if unchanged: raise ValueError('No effective proof/solver-setting change')
                    except (ValueError, TypeError, KeyError) as error:
                        proposed, candidate, unchanged, edit_error = action, code, True, str(error)
                    write_json(folder / 'action.json', proposed)
                    write_text(folder / 'candidate.rs', candidate)
                    checked = checker.verify(folder / 'candidate.rs', nla=proposed['nla'], capture=arm == 'correct')
                    if checked['error_type'] == 'verifier_error': raise RuntimeError('Verifier infrastructure failed; resume after fixing')
                    write_json(folder / 'verification.json', checked)
                    result = {'attempt': number, 'success': checked['success'] and edit_error is None,
                              'error_type': checked['error_type'], 'edit_error': edit_error, 'unchanged': unchanged,
                              'nla_enabled': proposed['nla'], 'law': proposed['law'],
                              'feedback_refresh_seconds': request['feedback_refresh_seconds'],
                              'verification_seconds': checked['seconds'],
                              **{k: response[k] for k in ('input_tokens', 'output_tokens', 'inference_seconds', 'truncated')}}
                write_json(folder / 'result.json', result)
            attempts.append(result)
            if result['success'] or result['error_type'] == 'context_budget': break
            code = (folder / 'candidate.rs').read_text(encoding='utf-8')
            action, verification = read_json(folder / 'action.json'), read_json(folder / 'verification.json')
            history.append({'attempt': number, 'action': action, 'error_type': result['error_type'],
                            'edit_error': result['edit_error'], 'unchanged': result['unchanged']})
        write_json(root / key / 'task.json', {'id': key, 'success': any(a['success'] for a in attempts), 'attempts': attempts})
        print(arm, key, 'solved' if any(a['success'] for a in attempts) else 'failed', flush=True)
        if task_index % 10 == 0: report(inputs, output, arm)
    report(inputs, output, arm)


def report(inputs, output, arm=None):
    plan = read_json(inputs / 'manifest.json')
    cases = {key: read_json(inputs / 'cases' / (key + '.json')) for key in plan['ids']}
    summaries, solved = {}, {}
    for label in ((arm,) if arm else ARMS):
        root = output / label
        done = [read_json(root / key / 'task.json') for key in plan['ids'] if (root / key / 'task.json').exists()]
        attempts = [a for t in done for a in t['attempts']]
        solved[label] = {t['id'] for t in done if t['success']}
        summaries[label] = {'expected': 462, 'completed': len(done), 'solved': len(solved[label]),
            'through_proposal': {str(n): sum(any(a['success'] and a['attempt'] <= n for a in t['attempts']) for t in done) for n in (1, 2, 3)},
            'errors': dict(Counter(a.get('error_type') or 'null' for a in attempts)),
            'edit_errors': dict(Counter(a['edit_error'] for a in attempts if a.get('edit_error'))),
            'unchanged': sum(bool(a.get('unchanged')) for a in attempts), 'attempts': len(attempts),
            'nla_enabled_attempts': sum(bool(a.get('nla_enabled')) for a in attempts),
            'successes_with_nla': sum(a['success'] and bool(a.get('nla_enabled')) for a in attempts),
            'law_selected_attempts': sum(a.get('law') is not None for a in attempts),
            'by_category': {c: sum(cases[k]['paper_label'] == c for k in solved[label]) for c in sorted({t['paper_label'] for t in cases.values()})},
            'missing': [k for k in plan['ids'] if not (root / k / 'task.json').exists()],
            'solved_ids': sorted(solved[label])}
        summaries[label]['by_initial_correct_packet_availability'] = {
            str(flag): {'expected': sum(t['recipient_initial_packet_available'] == flag for t in cases.values()),
                        'solved': sum(cases[k]['recipient_initial_packet_available'] == flag for k in solved[label])}
            for flag in (True, False)}
        for key in ('input_tokens', 'output_tokens', 'inference_seconds', 'verification_seconds', 'feedback_refresh_seconds', 'truncated'):
            summaries[label][key] = sum(a.get(key, 0) for a in attempts)
    data = {'scope': plan['scope'], 'seed': plan['generation_seed'], 'policies': plan['policies'],
            'summaries': summaries, 'complete': all(t['completed'] == 462 for t in summaries.values()),
            'initial_availability': {'own_packet_available': plan['correct_initial_available'],
                                     'own_packet_unavailable': 462-plan['correct_initial_available']}}
    if (inputs / 'length-matching.json').exists():
        measured = read_json(inputs / 'length-matching.json')
        data['initial_length_matching'] = {'measured': len(measured),
            'max_absolute_prompt_token_difference': max(abs(v['difference_tokens']) for v in measured.values()),
            'mean_absolute_prompt_token_difference': sum(abs(v['difference_tokens']) for v in measured.values()) / len(measured)}
    if not arm:
        data['membership'] = {k: [a for a in ARMS if k in solved[a]] for k in plan['ids']}
    destination = output / arm if arm else output
    write_json(destination / 'comparison.json', data)
    lines = ['# Solver Needs: replicated feedback controls', '', plan['scope'], '',
             '| Arm | Completed | Through 1 | Through 2 | Through 3 |', '|---|---|---|---|---|']
    for name, s in summaries.items():
        lines.append(f"| {name} | {s['completed']}/462 | " + ' | '.join(str(s['through_proposal'][str(n)]) for n in (1, 2, 3)) + ' |')
    lines += ['', 'Three TOTAL proposals. Correct feedback refreshed; wrong/prose frozen. No new no-feedback control.',
              'Common new seed: ' + str(plan['generation_seed']), 'Complete: ' + str(data['complete'])]
    write_text(destination / 'comparison.md', '\n'.join(lines) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'check', 'run', 'report'])
    parser.add_argument('--inputs', type=Path, default=DEFAULT_INPUTS)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--arm', choices=ARMS)
    parser.add_argument('--seed', type=int, default=20261205)
    parser.add_argument('--tokenizer', type=Path, default=ROOT / '.cluster/aux-tokenizer/tokenizer.json')
    args = parser.parse_args()
    inputs, output = args.inputs.resolve(), args.output.resolve()
    if args.command == 'prepare':
        from auxiliary_sft.build import load_tokenizer
        prepare(inputs, load_tokenizer(args.tokenizer), args.seed)
    elif args.command == 'check':
        plan = validate(inputs)
        print('Inputs OK: 462 tasks; seed=' + str(plan['generation_seed']))
    elif args.command == 'report': report(inputs, output, args.arm)
    else:
        if not args.arm: parser.error('run requires --arm')
        import fcntl
        root = output / args.arm
        root.mkdir(parents=True, exist_ok=True)
        with (root / '.run.lock').open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            run(inputs, output, args.arm)


if __name__ == '__main__': main()
