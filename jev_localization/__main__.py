import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import time
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / 'data/jev-localization462'
ARMS = ('without_internals', 'with_internals')


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    # OneDrive/antivirus can briefly hold an existing destination open on Windows.
    for attempt in range(8):
        try:
            tmp.replace(path)
            break
        except PermissionError:
            if attempt == 7: raise
            time.sleep(.15 * (attempt + 1))


def sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def normalize(source):
    """Strip comments lexically, preserve strings, remove every empty line uniformly."""
    out, i = [], 0
    while i < len(source):
        if source.startswith('//', i):
            end = source.find('\n', i)
            i = len(source) if end < 0 else end
        elif source.startswith('/*', i):
            depth = 1
            i += 2
            out.append(' ')
            while depth and i < len(source):
                if source.startswith('/*', i): depth += 1; i += 2
                elif source.startswith('*/', i): depth -= 1; i += 2
                else:
                    if source[i] == '\n': out.append('\n')
                    i += 1
            if depth: raise ValueError('Unclosed comment')
        elif source[i] == '"' or (source[i] == 'r' and re.match(r'r#*"', source[i:])):
            raw = re.match(r'r(#+)?"', source[i:])
            start = i
            if raw:
                endmark = '"' + (raw.group(1) or '')
                end = source.find(endmark, i + raw.end())
                if end < 0: raise ValueError('Unclosed raw string')
                i = end + len(endmark)
            else:
                i += 1
                while i < len(source):
                    if source[i] == '\\': i += 2
                    elif source[i] == '"': i += 1; break
                    else: i += 1
            out.append(source[start:i])
        else:
            char = source[i]
            if char in ' \t':
                if not out or out[-1] != ' ': out.append(' ')
            else: out.append(char)
            i += 1
    # Comments can also introduce adjacent spaces; collapse them on the next pass.
    rendered = ''.join(out)
    return '\n'.join(line.strip() for line in rendered.splitlines() if line.strip()) + '\n'


def sanitize(value):
    """Drop paths, source hashes and source-location annotations from replay metadata."""
    if isinstance(value, dict):
        return {k: sanitize(v) for k, v in value.items()
                if not any(t in k.lower() for t in ('sha256', 'path', 'file', 'source_line', 'source_column'))}
    if isinstance(value, list): return [sanitize(x) for x in value]
    if isinstance(value, str):
        value = re.sub(r':(?:qid|skolemid)\s+(?:\|[^|]*\||[^\s()]+)', '', value)
        value = re.sub(r'(?:[A-Za-z]:[\\/]|/mnt/)[^\s"<>]*', '<path>', value)
        value = re.sub(r'(?:V|VB)-\d+', '<task>', value)
        return value
    return value


def prepare(source, destination):
    if (destination / 'manifest.json').exists(): raise ValueError('Destination already prepared')
    manifest = read(source / 'manifest.json')
    config = manifest['config']
    if (config['internals_token_budget'], config['complement_token_budget']) != (24576, 16384):
        raise ValueError('Expected base24k + complement16k')
    records, references = [], {}
    for key in manifest['ids']:
        case_path, packet_path = source / 'cases' / (key + '.json'), source / 'packets' / (key + '.json')
        case = read(case_path)
        if packet_path.exists():
            packet = read(packet_path)
        elif not case['recipient_initial_packet_available'] and case['original_internal_tokens'] == 0:
            packet = {'base': None, 'complement': None, 'provenance': {
                'donor_id': key, 'stage': 'saved_initial_attempt_01_before_model_response'}}
        else:
            raise ValueError('Missing expected packet: ' + key)
        if packet['provenance']['donor_id'] != key: raise ValueError('Wrong donor packet')
        if packet['provenance']['stage'] != 'saved_initial_attempt_01_before_model_response':
            raise ValueError('Not initial evidence')
        raw = re.sub(r'/\* REPAIR_SLOT_BEGIN \*/.*?/\* REPAIR_SLOT_END \*/', '', case['code'], flags=re.S)
        code = normalize(raw)
        expected = normalize(case['task']['prefix'] + case['task']['suffix'])
        if code != expected: raise ValueError('Candidate is not the initial removed-assertion program')
        # Reference is computed separately; candidate positions use only normalized code.
        prefix = normalize(case['task']['prefix']).rstrip('\n')
        inline = bool(case['task']['prefix'].rsplit('\n', 1)[-1].strip())
        before = max(1, len(prefix.splitlines()) + (0 if inline else 1))
        positions = {f'L{i}': f'Insertion anchored at displayed line {i}: before this line, or inside it for an inline assertion' for i in range(1, len(code.splitlines()) + 2)}
        failures = []
        old_lines = case['code'].splitlines()
        for f in case['initial_context']['failures']:
            old_line = f.get('line')
            mapped = len(normalize('\n'.join(old_lines[:old_line - 1])).splitlines()) + 1 if old_line else None
            failures.append({'message': f['message'], 'line': mapped,
                             'expression': normalize(f.get('expression_line', '')).strip()})
        state = {'program': '\n'.join(f'{i}: {s}' for i, s in enumerate(code.splitlines(), 1)),
                 'diagnostics': failures,
                 'position_convention': 'Lk anchors insertion before line k, or inside line k for an inline assertion. Last option is end of file. Some anchors are syntactically unsuitable; choose a valid proof location.'}
        payload = {'state': state, 'positions': positions,
                   'internals': sanitize({'base': packet['base'], 'complement': packet['complement']})}
        encoded = json.dumps(payload)
        if any(s in encoded for s in ('REPAIR_SLOT', 'proof hint absent', 'paper_label', 'nearby_source')):
            raise ValueError('Leaked metadata')
        write(destination / 'inputs' / (key + '.json'), payload)
        references[key] = {'position': f'L{before}', 'family': case['family'], 'paper_label': case['paper_label'],
                           'original_line': case['task']['line'], 'inline_anchor': inline}
        records.append({'id': key, 'sha256': sha(payload), 'positions': len(positions),
                        'has_base': bool((packet['base'] or {}).get('queries')),
                        'has_complement': bool(packet['complement']),
                        'source_case_sha256': hashlib.sha256(case_path.read_bytes()).hexdigest(),
                        'initially_verified': case['verification']['success'],
                        'source_packet_sha256': hashlib.sha256(packet_path.read_bytes()).hexdigest() if packet_path.exists() else None})
    if len(records) != 462 or len(references) != 462: raise ValueError('Expected 462 unique tasks')
    write(destination / 'references.json', references)
    write(destination / 'manifest.json', {'schema': 1, 'source': str(source), 'source_config': {
        k: config[k] for k in ('internals_token_budget', 'complement_token_budget', 'max_queries', 'max_quantifiers', 'max_instances_each')},
        'records': records, 'arms': ARMS, 'normalization': 'comments and blank lines removed uniformly; line boundary target',
        'selection': 'all line boundaries; no reference-based candidate selection',
        'limitations': ['Original insertion boundary only, not semantic repair validity.',
                       'Line-level reference anchors inline removals to their containing displayed line.',
                       'Historical replays retained; qid annotations stripped; no new verification.',
                       'Large files use hierarchical Choice; global probabilities are products along selected paths.']})
    print(json.dumps({'prepared': len(records), 'destination': str(destination),
                      'without_base': sum(not r['has_base'] for r in records),
                      'without_complement': sum(not r['has_complement'] for r in records)}, indent=2))


INSTRUCTION = ('A previously verified Verus program lost exactly one essential ghost assertion, possibly with its by-block. '
               'Identify the most likely ORIGINAL insertion position of that missing assertion. '
               'Use program semantics and conventional diagnostics. Do not generate a proof. '
               'Choose the insertion boundary from the supplied options. The removed assertion and its position are not supplied. '
               'Solver internals, if present, are bounded diagnostic replays, not proven source blame. '
               'Absence of an observed quantifier event is not proof of non-use.')


def request(state, criteria, model):
    return {'model': model, 'state': state, 'questions': {'location': {
        'type': 'choice', 'instructions': INSTRUCTION, 'criteria': criteria}}}


def call(body):
    key = os.environ.get('TYPESAFE_API_KEY')
    if not key: raise ValueError('Set TYPESAFE_API_KEY locally; do not place it in source code')
    req = urllib.request.Request('https://api.typesafe.ai/v1/systemone',
        data=json.dumps(body).encode(), headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json',
                                               'TypeSafe-Danger-Zone-Long-Context': 'true'})
    # Deliberately no automatic retry: uncertain network failures may already be billed.
    try:
        with urllib.request.urlopen(req, timeout=120) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        detail = error.read().decode('utf-8', errors='replace').replace(key, '[REDACTED]')
        raise RuntimeError(f'TypeSafe HTTP {error.code}: {detail or error.reason}') from None


def run(data, output, model, limit, execute):
    manifest = read(data / 'manifest.json')
    output.mkdir(parents=True, exist_ok=True)
    run_config = {'model': model, 'manifest_sha256': sha(manifest), 'instruction_sha256': sha(INSTRUCTION),
                  'hierarchy': 'at most 255 contiguous groups, refine top 3 groups', 'seed': 20261206}
    if (output / 'config.json').exists() and read(output / 'config.json') != run_config:
        raise ValueError('Output belongs to a different configuration')
    write(output / 'config.json', run_config)
    jobs = [(r, a) for r in manifest['records'][:limit] for a in ARMS]
    random.Random(20261206).shuffle(jobs)
    for record, arm in jobs:
        payload = read(data / 'inputs' / (record['id'] + '.json'))
        if sha(payload) != record['sha256']: raise ValueError('Prepared input changed')
        folder = output / arm / record['id']
        if (folder / 'prediction.json').exists(): continue
        state = dict(payload['state'])
        if arm == 'with_internals': state['solver_internals'] = payload['internals']
        positions = list(payload['positions'])
        width = math.ceil(len(positions) / 255)
        groups = [positions[i:i + width] for i in range(0, len(positions), width)]
        criteria = {g[0]: payload['positions'][g[0]] if len(g) == 1 else
                    f'Insertion before one of lines {g[0][1:]} through {g[-1][1:]} inclusive' for g in groups}
        body = request(state, criteria, model)
        write(folder / 'request.json', body)
        if not execute: continue
        response_path = folder / 'response.json'
        response = read(response_path) if response_path.exists() else call(body)
        write(response_path, response)
        probs = response['answers']['location']['probabilities']
        if set(probs) != set(criteria): raise ValueError('Unexpected response options')
        ranked = sorted(criteria, key=lambda x: (-probs[x], int(x[1:])))
        scores = {}
        if width == 1: scores = probs
        else:
            for coarse in ranked[:3]:
                group = next(g for g in groups if g[0] == coarse)
                if len(group) == 1:
                    scores[coarse] = probs[coarse]
                    continue
                fine = request(state, {x: payload['positions'][x] for x in group}, model)
                write(folder / f'fine-{coarse}-request.json', fine)
                path = folder / f'fine-{coarse}-response.json'
                ans = read(path) if path.exists() else call(fine)
                write(path, ans)
                p = ans['answers']['location']['probabilities']
                if set(p) != set(group): raise ValueError('Unexpected fine options')
                scores.update({x: probs[coarse] * p[x] for x in group})
        ranking = sorted(scores, key=lambda x: (-scores[x], int(x[1:])))
        write(folder / 'prediction.json', {'position': ranking[0], 'ranking': ranking,
            'probabilities': scores, 'resolved_model': response.get('model'), 'request_sha256': sha(body)})
        print(record['id'], arm, ranking[0], flush=True)
    print('Executed' if execute else 'Dry run only; requests saved, no API calls')


def evaluate(data, output):
    refs = read(data / 'references.json')
    summaries, pairs = {}, {}
    baseline, no_diagnostics = [], []
    for key, ref in refs.items():
        payload = read(data / 'inputs' / (key + '.json'))
        lines = [f['line'] for f in payload['state']['diagnostics'] if f.get('line')]
        if not lines:
            no_diagnostics.append(key)
            continue
        ranked = sorted(payload['positions'], key=lambda p: (min(abs(int(p[1:]) - n) for n in lines), int(p[1:])))
        baseline.append({f'top{k}': ref['position'] in ranked[:k] for k in (1, 3, 5)})
    summaries['diagnostic_proximity'] = {'n': len(baseline), 'unavailable': no_diagnostics,
        **{f'top{k}': sum(r[f'top{k}'] for r in baseline) for k in (1, 3, 5)}}
    for arm in ARMS:
        rows = {}
        for key, ref in refs.items():
            path = output / arm / key / 'prediction.json'
            if path.exists():
                p = read(path)
                rows[key] = {f'top{k}': ref['position'] in p['ranking'][:k] for k in (1, 3, 5)}
        pairs[arm] = rows
        has_packet = {r['id']: r['has_base'] or r['has_complement'] for r in read(data / 'manifest.json')['records']}
        summaries[arm] = {'completed': len(rows), **{f'top{k}': sum(r[f'top{k}'] for r in rows.values()) for k in (1, 3, 5)},
            'with_available_internals': {'n': sum(has_packet[k] for k in rows),
                'top1': sum(r['top1'] for k, r in rows.items() if has_packet[k])}}
    shared = pairs[ARMS[0]].keys() & pairs[ARMS[1]].keys()
    summaries['paired'] = {'n': len(shared), 'with_only_top1': sum(pairs[ARMS[1]][k]['top1'] and not pairs[ARMS[0]][k]['top1'] for k in shared),
                           'without_only_top1': sum(pairs[ARMS[0]][k]['top1'] and not pairs[ARMS[1]][k]['top1'] for k in shared)}
    write(output / 'summary.json', summaries)
    print(json.dumps(summaries, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['prepare', 'run', 'evaluate'])
    parser.add_argument('--source', type=Path, default=ROOT / 'data/solver-needs-feedback-controls462')
    parser.add_argument('--data', type=Path, default=DEFAULT)
    parser.add_argument('--output', type=Path, default=ROOT / 'results/jev-localization462')
    parser.add_argument('--model', default='jev-latest')
    parser.add_argument('--limit', type=int, default=462)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    if not 1 <= args.limit <= 462: parser.error('limit must be 1..462')
    if args.command == 'prepare': prepare(args.source, args.data)
    elif args.command == 'run': run(args.data, args.output, args.model, args.limit, args.execute)
    else: evaluate(args.data, args.output)


if __name__ == '__main__': main()
