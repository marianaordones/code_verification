"""Prepare/run the remaining 362 without changing the frozen first-100 runner."""
import argparse
from collections import Counter
import copy
import json
import re
from pathlib import Path
from baseline.prompts import ROOT
from baseline.storage import digest, read_json, write_json
from baseline.integrity import tokens
from solver_needs_study.actions import EMPTY, render
from shuffled_internals import study
from shuffled_internals.study import Source, tag, strip_internals, choose_donors, implementation, code_hash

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
        ids = read_json(ROOT / 'configs/solver-needs-tasks-remaining362.json')['ids']
        first = set(read_json(ROOT / 'configs/solver-needs-tasks100.json')['ids'])
        if len(ids) != 362 or len(set(ids)) != 362 or first.intersection(ids) or set(ids) != {c['id'] for c in m['cases']}:
            raise ValueError('Source must contain exactly the frozen remaining 362 IDs, disjoint from the first 100')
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
                'remaining_runner_sha256': code_hash(Path(__file__)),
                'source_manifest_sha256': digest(source.text('manifest.json').encode()),
                'historical_enriched_remaining362_solved': 98,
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
    plan = study.validate(inputs)
    expected = set(read_json(ROOT / 'configs/solver-needs-tasks-remaining362.json')['ids'])
    if len(plan['ids']) != 362 or set(plan['ids']) != expected:
        raise ValueError('Expected exactly the frozen remaining 362 IDs')
    if plan.get('remaining_runner_sha256') != code_hash(Path(__file__)):
        raise ValueError('Remaining runner changed; use a new preparation/output')
    return plan


def report(inputs, output):
    study.report(inputs, output)
    path = output / 'comparison.json'
    data = read_json(path)
    data.pop('historical_enriched_first100_solved', None)
    data['historical_enriched_remaining362_solved'] = 98
    write_json(path, data)
    md = output / 'comparison.md'
    text = md.read_text(encoding='utf-8').replace('33/100', '98/362')
    md.write_text(text, encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'check', 'run', 'report'])
    parser.add_argument('--source', type=Path, required=False)
    parser.add_argument('--inputs', type=Path, default=ROOT / 'data/solver-needs-shuffled-internals362')
    parser.add_argument('--output', type=Path, default=ROOT / 'results/solver-needs-qwen14b-wrong-internals362')
    parser.add_argument('--tokenizer', type=Path, default=ROOT / '.cluster/aux-tokenizer/tokenizer.json')
    parser.add_argument('--mapping-seed', type=int, default=20261202)
    args = parser.parse_args()
    if args.command == 'prepare':
        if args.source is None: parser.error('prepare requires --source (completed historical study or ZIP)')
        from auxiliary_sft.build import load_tokenizer
        prepare(args.source, args.inputs.resolve(), load_tokenizer(args.tokenizer), args.mapping_seed)
    elif args.command == 'check':
        plan = validate(args.inputs.resolve())
        expected = set(read_json(ROOT / 'configs/solver-needs-tasks-remaining362.json')['ids'])
        if len(plan['ids']) != 362 or set(plan['ids']) != expected:
            raise ValueError('Expected exactly the frozen remaining 362 IDs')
        print('Inputs OK:', len(plan['ids']), 'recipients;', plan['available_initial_donors'], 'donors')
    elif args.command == 'report': report(args.inputs.resolve(), args.output.resolve())
    else:
        import fcntl
        validate(args.inputs.resolve())
        args.output.mkdir(parents=True, exist_ok=True)
        with (args.output / '.run.lock').open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            try:
                study.run(args.inputs.resolve(), args.output.resolve())
            finally:
                if (args.output / 'comparison.json').exists(): report(args.inputs.resolve(), args.output.resolve())


if __name__ == '__main__': main()
