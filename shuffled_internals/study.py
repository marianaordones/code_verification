import argparse
from collections import Counter
import copy
import json
import os
from pathlib import Path, PurePosixPath
import random
import re
import zipfile

from baseline.prompts import ROOT
from baseline.storage import digest, read_json, write_json, write_text
from baseline.integrity import tokens
from repair_study.relevance import source_context
from solver_needs_study.actions import EMPTY, parse_response, render
from solver_needs_study.verify import StudyVerifier

ARM = 'wrong_internals'
SELECTION = ROOT / 'configs/solver-needs-tasks100.json'


def code_hash(path):
    return digest(path.read_bytes().replace(b'\r\n', b'\n'))


def implementation():
    paths = [*Path(__file__).parent.glob('*.py'), ROOT / 'baseline/inference.py',
             ROOT / 'baseline/integrity.py', ROOT / 'baseline/verifier.py', ROOT / 'baseline/storage.py',
             ROOT / 'repair_study/relevance.py', ROOT / 'solver_needs_study/actions.py',
             ROOT / 'solver_needs_study/data.py', ROOT / 'solver_needs_study/download.py',
             ROOT / 'solver_needs_study/verify.py']
    return {p.relative_to(ROOT).as_posix(): code_hash(p) for p in paths}


def local_file(root, name):
    p = PurePosixPath(str(name).replace('\\', '/'))
    if p.is_absolute() or '..' in p.parts or any(':' in x for x in p.parts):
        raise ValueError('Unsafe manifest path: ' + str(name))
    result = root.joinpath(*p.parts).resolve()
    if not result.is_relative_to(root.resolve()): raise ValueError('Manifest path escapes root')
    return result


class Source:
    def __init__(self, path):
        self.path = Path(path)
        self.archive = zipfile.ZipFile(path) if self.path.is_file() else None
        if self.archive:
            candidates = [n for n in self.archive.namelist() if n.endswith('/study/manifest.json')]
            if len(candidates) != 1: raise ValueError('Expected one complement study in ZIP')
            self.prefix = candidates[0][:-len('manifest.json')]
            self.manifest = self.json('manifest.json')
        else:
            self.prefix = ''
            self.manifest = read_json(self.path / 'manifest.json')

    def text(self, relative):
        if self.archive: return self.archive.read(self.prefix + relative).decode('utf-8')
        return local_file(self.path, relative).read_text(encoding='utf-8')

    def json(self, relative): return json.loads(self.text(relative))

    def close(self):
        if self.archive: self.archive.close()


def tag(text, name):
    matches = re.findall(r'<' + name + r'>\s*(.*?)\s*</' + name + '>', text, re.S)
    if len(matches) != 1: raise ValueError('Expected one saved tag: ' + name)
    return matches[0]


def strip_internals(user):
    for name in ('solver_internals', 'complementary_internals', 'advanced_internals'):
        user = re.sub(r'<' + name + r'>.*?</' + name + r'>\s*', '', user, flags=re.S)
    return user


def replace_tag(text, name, value):
    pattern = r'<' + name + r'>.*?</' + name + r'>'
    text, count = re.subn(pattern, lambda _: '<' + name + '>\n' + value + '\n</' + name + '>', text, flags=re.S)
    if count != 1: raise ValueError('Missing/duplicate conventional prompt tag: ' + name)
    return text


def messages(case, packet, code, verification, action, history, context):
    user = case['conventional_template']
    for key, value in [('current_program', code), ('current_action', json.dumps(action, ensure_ascii=False)),
                       ('verus_diagnostics', verification['stdout'] + '\n' + verification['stderr']),
                       ('source_failure_context', json.dumps(context, ensure_ascii=False, indent=2)),
                       ('attempt_history', json.dumps(history, ensure_ascii=False))]:
        user = replace_tag(user, key, value)
    blocks = '<solver_internals>\n' + json.dumps(packet['base'], ensure_ascii=False, indent=2) + '\n</solver_internals>\n'
    blocks += '<complementary_internals>\n' + json.dumps(packet['complement'], ensure_ascii=False, indent=2) + '\n</complementary_internals>\n'
    ending = 'Return only the four-field JSON action.'
    if user.count(ending) != 1: raise ValueError('Historical prompt ending changed')
    user = user.replace(ending, blocks + ending)
    return [{'role': 'system', 'content': case['system']}, {'role': 'user', 'content': user}]


def choose_donors(cases, packets, tokenizer, config, seed):
    rng = random.Random(seed)
    order = list(cases)
    rng.shuffle(order)
    usage, mapping = Counter(), {}
    for target in order:
        recipient = cases[target]
        candidates = [key for key in packets if key != target and
                      cases[key]['family'] != recipient['family'] and
                      cases[key]['candidate_token_sha256'] != recipient['candidate_token_sha256']]
        rng.shuffle(candidates)
        candidates.sort(key=lambda key: (usage[key], abs(packets[key]['source_tokens'] - recipient['original_internal_tokens'])))
        for donor in candidates:
            request = messages(recipient, packets[donor], recipient['code'], recipient['verification'],
                               EMPTY, [], recipient['initial_context'])
            count = tokenizer.count(request, generation=True)
            if count + config['max_tokens'] + 2048 <= config['max_model_len']:
                mapping[target] = {'donor_id': donor, 'initial_prompt_tokens': count,
                                   'recipient_original_internal_tokens': recipient['original_internal_tokens'],
                                   'donor_internal_tokens': packets[donor]['source_tokens']}
                usage[donor] += 1
                break
        else:
            raise ValueError('No unrelated complete packet fits initial context for ' + target)
    return mapping, dict(usage)


def prepare(source_path, destination, tokenizer, seed=20261202):
    if destination.exists() and any(destination.iterdir()):
        raise ValueError('Use an empty preparation output; preserve completed prepared inputs')
    source = Source(source_path)
    try:
        m = source.manifest
        config = copy.deepcopy(m['config'])
        required = {'internals_token_budget': 24576, 'complement_token_budget': 16384,
                    'max_quantifiers': 50, 'max_instances_each': 3, 'max_model_len': 61440}
        if any(config.get(k) != v for k, v in required.items()):
            raise ValueError('Expected the historical base24k/50x3 + complement16k/60k study')
        if config.get('model') != 'Qwen/Qwen2.5-Coder-14B-Instruct' or config.get('mode') != 'instruct':
            raise ValueError('Expected the untuned Qwen2.5-Coder-14B-Instruct source study')
        ids = read_json(SELECTION)['ids']
        if len(ids) != 100 or set(ids) != {c['id'] for c in m['cases']}:
            raise ValueError('Source must contain exactly the same frozen first 100 IDs')
        config.update(max_attempts=3, max_num_seqs=1, max_num_batched_tokens=2048)
        cases, packets = {}, {}
        for row in m['cases']:
            key = row['id']
            if not re.fullmatch(r'(?:V|VB)-\d+', key): raise ValueError('Unexpected ID')
            folder = f'with_internals/{key}/attempt_01/'
            request, exposure = source.json(folder + 'request.json'), source.json(folder + 'exposure.json')
            if request['seed'] != config['seed'] + 1: raise ValueError('Unexpected historical generation seed')
            code = source.text('inputs/' + key + '/candidate.rs')
            spec = source.json('inputs/' + key + '/task.json')
            spec.pop('reference', None)
            verification = source.json('inputs/' + key + '/verification.json')
            if digest(code.encode()) != request['candidate_sha256'] or tag(request['messages'][1]['content'], 'current_program') != code.strip():
                raise ValueError('Initial saved request/candidate mismatch: ' + key)
            if render(spec, EMPTY) != code or verification['success']:
                raise ValueError('Expected the original frozen failed empty-slot candidate: ' + key)
            initial_action = json.loads(tag(request['messages'][1]['content'], 'current_action'))
            if initial_action != EMPTY: raise ValueError('Expected an initial empty action')
            base, extra = exposure.get('payload'), exposure.get('complement')
            available = bool(base and base.get('queries') and extra)
            sizes = exposure.get('token_counts', {})
            size = sum(int(sizes.get(k, 0)) for k in ('internals', 'complement'))
            cases[key] = {'id': key, 'family': row['source_path'], 'paper_label': row['paper_label'],
                'code': code, 'task': spec, 'verification': verification,
                'system': request['messages'][0]['content'],
                'conventional_template': strip_internals(request['messages'][1]['content']),
                'initial_context': json.loads(tag(request['messages'][1]['content'], 'source_failure_context')),
                'candidate_token_sha256': digest(json.dumps(tokens(code)).encode()),
                'original_internal_tokens': size, 'recipient_initial_packet_available': available}
            if available:
                packets[key] = {'base': base, 'complement': extra, 'source_tokens': size,
                                'provenance': {'donor_id': key, 'stage': 'saved_initial_attempt_01_before_model_response',
                                               'source_request_sha256': digest(source.text(folder + 'request.json').encode())}}
        mapping, usage = choose_donors(cases, packets, tokenizer, config, seed)
        destination.mkdir(parents=True, exist_ok=True)
        for key, case in cases.items():
            # No correct-task internal block is stored in the recipient case.
            assert '<solver_internals>' not in case['conventional_template'] and '<complementary_internals>' not in case['conventional_template']
            write_json(destination / 'cases' / (key + '.json'), case)
        for key in set(item['donor_id'] for item in mapping.values()):
            write_json(destination / 'packets' / (key + '.json'), packets[key])
        write_json(destination / 'donor-map.json', mapping)
        plan = {'config': config, 'ids': ids, 'mapping_seed': seed, 'mapping': mapping, 'donor_usage': usage,
                'tools': m.get('tool_hashes', m.get('tools')), 'implementation': implementation(),
                'preparation_only_implementation': {'auxiliary_sft/build.py': code_hash(ROOT / 'auxiliary_sft/build.py')},
                'source_manifest_sha256': digest(source.text('manifest.json').encode()),
                'historical_enriched_first100_solved': 33,
                'available_initial_donors': len(packets),
                'scope': 'Single wrong-internals arm: both base24k and complement16k from the SAME other-source-program donor; '
                         'frozen initial donor packet reused across three proposals. Correct program/diagnostics remain. '
                         'No correct-task SMT capture or diagnostic replay during this study. Historical comparison only.',
                'historical_prompt_mentions_four': any('FOUR total proposals' in c['system'] for c in cases.values())}
        plan['frozen_text_hash_policy'] = 'CRLF normalized to LF; no other content changes accepted'
        plan['files'] = {p.relative_to(destination).as_posix(): code_hash(p) for p in destination.rglob('*') if p.is_file()}
        write_json(destination / 'manifest.json', plan)
        print('Prepared', len(cases), 'recipients;', len(packets), 'available donors; usage', dict(Counter(usage.values())), flush=True)
    finally:
        source.close()


def validate(inputs):
    plan = read_json(inputs / 'manifest.json')
    if plan['implementation'] != implementation(): raise ValueError('Code changed; prepare a new input directory')
    for name, sha in plan['files'].items():
        if code_hash(local_file(inputs, name)) != sha: raise ValueError('Frozen input changed: ' + name)
    if read_json(inputs / 'donor-map.json') != plan['mapping']: raise ValueError('Donor map receipt differs from manifest')
    for target, item in plan['mapping'].items():
        recipient = read_json(inputs / 'cases' / (target + '.json'))
        donor = read_json(inputs / 'cases' / (item['donor_id'] + '.json'))
        if target == item['donor_id'] or recipient['family'] == donor['family'] or recipient['candidate_token_sha256'] == donor['candidate_token_sha256']:
            raise ValueError('Invalid same-task/family donor mapping')
    return plan


def run(inputs, output):
    from baseline.inference import LocalVLLM
    from solver_needs_study.download import source
    plan = validate(inputs)
    source()
    for name, env in [('verus', 'VERUS_BIN'), ('z3', 'Z3_BIN')]:
        if digest(Path(os.environ[env]).read_bytes()) != plan['tools'][name]['sha256']:
            raise ValueError('Native binary differs from historical run: ' + name)
    identity = {'input_manifest_sha256': digest((inputs / 'manifest.json').read_bytes()), 'implementation': implementation()}
    if (output / 'identity.json').exists() and read_json(output / 'identity.json') != identity:
        raise ValueError('Another experiment occupies this output')
    if output.exists() and any(p.name != '.run.lock' for p in output.iterdir()) and not (output / 'identity.json').exists():
        raise ValueError('Nonempty output without experiment identity')
    write_json(output / 'identity.json', identity)
    pending = [key for key in plan['ids'] if not (output / ARM / key / 'task.json').exists()]
    if not pending: report(inputs, output); return
    config = plan['config']
    model = LocalVLLM(config)
    checker = StudyVerifier(os.environ['VERUS_BIN'], os.environ['Z3_BIN'], config['verification_timeout'])
    for key in plan['ids']:
        if key not in pending: continue
        case = read_json(inputs / 'cases' / (key + '.json'))
        donor = plan['mapping'][key]['donor_id']
        packet = read_json(inputs / 'packets' / (donor + '.json'))
        code, verification = case['code'], case['verification']
        action, history, attempts = dict(EMPTY), [], []
        for n in range(1, 4):
            folder = output / ARM / key / f'attempt_{n:02d}'
            if (folder / 'result.json').exists():
                result = read_json(folder / 'result.json')
            else:
                context = case['initial_context'] if n == 1 else source_context(code, verification)
                prompt = messages(case, packet, code, verification, action, history, context)
                count = len(model.tokenizer.apply_chat_template(prompt, tokenize=True, add_generation_prompt=True))
                request = {'messages': prompt, 'seed': config['seed'] + n, 'input_tokens': count,
                           'donor_id': donor, 'candidate_sha256': digest(code.encode()),
                           'donor_packet_sha256': digest((inputs / 'packets' / (donor + '.json')).read_bytes()),
                           'correct_task_internals_exposed': False, 'frozen_donor_packet': True}
                if (folder / 'request.json').exists() and read_json(folder / 'request.json') != request:
                    raise ValueError('Saved request changed')
                write_json(folder / 'request.json', request)
                if count + config['max_tokens'] > config['max_model_len']:
                    result = {'attempt': n, 'success': False, 'error_type': 'context_budget', 'edit_error': None,
                              'unchanged': True, 'donor_id': donor, 'input_tokens': count}
                else:
                    if not (folder / 'response.json').exists(): write_json(folder / 'response.json', model.generate(prompt, config, request['seed']))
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
                    # Match historical re-verification of rejected/unchanged candidates,
                    # but NEVER capture or replay the correct task's SMT queries.
                    checked = checker.verify(folder / 'candidate.rs', nla=proposed['nla'], capture=False)
                    if checked['error_type'] == 'verifier_error': raise RuntimeError('Verifier infrastructure error; resume after fixing tools')
                    write_json(folder / 'verification.json', checked)
                    result = {'attempt': n, 'success': checked['success'] and edit_error is None,
                              'error_type': checked['error_type'], 'edit_error': edit_error, 'unchanged': unchanged,
                              'donor_id': donor, 'nla_enabled': proposed['nla'], 'law': proposed['law'],
                              'verification_seconds': checked['seconds'],
                              **{k: response[k] for k in ('input_tokens', 'output_tokens', 'inference_seconds', 'truncated')}}
                write_json(folder / 'result.json', result)
            attempts.append(result)
            if result['success'] or result['error_type'] == 'context_budget': break
            code = (folder / 'candidate.rs').read_text(encoding='utf-8')
            action, verification = read_json(folder / 'action.json'), read_json(folder / 'verification.json')
            history.append({'attempt': n, 'action': action, 'error_type': result['error_type'],
                            'edit_error': result['edit_error'], 'unchanged': result['unchanged']})
        write_json(output / ARM / key / 'task.json', {'id': key, 'donor_id': donor,
                   'success': any(a['success'] for a in attempts), 'attempts': attempts})
        print(ARM, key, 'donor=' + donor, 'solved' if any(a['success'] for a in attempts) else 'failed', flush=True)
        report(inputs, output)


def report(inputs, output):
    plan = read_json(inputs / 'manifest.json')
    done = [read_json(output / ARM / key / 'task.json') for key in plan['ids'] if (output / ARM / key / 'task.json').exists()]
    attempts = [a for row in done for a in row['attempts']]
    cases = {key: read_json(inputs / 'cases' / (key + '.json')) for key in plan['ids']}
    solved = {row['id'] for row in done if row['success']}
    expected = len(plan['ids'])
    result = {'scope': plan['scope'], 'expected': expected, 'completed': len(done), 'complete': len(done) == expected,
        'solved': len(solved), 'through_proposal': {str(n): sum(any(a['success'] and a['attempt'] <= n for a in row['attempts']) for row in done) for n in (1, 2, 3)},
        'errors': dict(Counter(a.get('error_type') or 'null' for a in attempts)),
        'edit_errors': dict(Counter(a['edit_error'] for a in attempts if a.get('edit_error'))),
        'unchanged': sum(bool(a.get('unchanged')) for a in attempts), 'attempts': len(attempts),
        'by_category': {label: {'expected': sum(c['paper_label'] == label for c in cases.values()),
                             'solved': sum(cases[key]['paper_label'] == label for key in solved)}
                        for label in sorted({c['paper_label'] for c in cases.values()})},
        'by_initial_correct_packet_availability': {str(flag): {'expected': sum(c['recipient_initial_packet_available'] == flag for c in cases.values()),
                                                             'solved': sum(cases[key]['recipient_initial_packet_available'] == flag for key in solved)} for flag in (True, False)},
        'missing': [key for key in plan['ids'] if key not in {r['id'] for r in done}],
        'historical_enriched_first100_solved': 33, 'historical_comparison_not_a_new_paired_control': True}
    for key in ('input_tokens', 'output_tokens', 'inference_seconds', 'verification_seconds', 'truncated'):
        result[key] = sum(a.get(key, 0) for a in attempts)
    write_json(output / 'comparison.json', result)
    lines = ['# Solver Needs: unrelated base24k + complement16k', '', plan['scope'], '',
             '| Arm | Completed | Through 1 | Through 2 | Through 3 |', '|---|---|---|---|---|',
             f'| {ARM} | {len(done)}/{expected} | ' + ' | '.join(str(result['through_proposal'][str(n)]) for n in (1, 2, 3)) + ' |', '',
             'Complete: ' + str(result['complete']), 'Historical correct-internals result: 33/100; no new correct arm executed.',
             'Donor mapping is in the prepared donor-map.json. Correct-task internals are never exposed.']
    write_text(output / 'comparison.md', '\n'.join(lines) + '\n')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=['prepare', 'check', 'run', 'report'])
    p.add_argument('--source', type=Path, default=ROOT / 'download_2026-11-30_17-58-54.zip')
    p.add_argument('--inputs', type=Path, default=ROOT / 'data/solver-needs-shuffled-internals100')
    p.add_argument('--output', type=Path, default=ROOT / 'results/solver-needs-qwen14b-wrong-internals100')
    p.add_argument('--tokenizer', type=Path, default=ROOT / '.cluster/aux-tokenizer/tokenizer.json')
    p.add_argument('--mapping-seed', type=int, default=20261202)
    args = p.parse_args()
    if args.command == 'prepare':
        from auxiliary_sft.build import load_tokenizer
        prepare(args.source, args.inputs.resolve(), load_tokenizer(args.tokenizer), args.mapping_seed)
    elif args.command == 'check':
        m = validate(args.inputs.resolve())
        print('Inputs OK:', len(m['ids']), 'recipients;', m['available_initial_donors'], 'initial donor packets')
    elif args.command == 'report': report(args.inputs.resolve(), args.output.resolve())
    else:
        import fcntl
        args.output.mkdir(parents=True, exist_ok=True)
        with (args.output / '.run.lock').open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            # Lock file is not an experiment artifact when checking empty output.
            run(args.inputs.resolve(), args.output.resolve())


if __name__ == '__main__': main()
