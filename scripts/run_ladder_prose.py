"""Natural prose length control on frozen A3 trajectories; no diagnostic replay."""
import argparse
import copy
import random
import shutil
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from baseline.storage import read_json, write_json, digest
from feedback_controls.study import literary_body, messages as legacy_messages
from feedback_ladder import study, runner
from feedback_ladder.budget import fit_packet
from scope_ablation.study import count
from scripts.run_ladder_controls import SEEDS, select, validate as validate_controls

ARM = 'prose_A3'


def signature():
    return digest(Path(__file__).read_bytes().replace(b'\r\n', b'\n'))


def validate(inputs):
    plan = study.validate(inputs)
    if plan['prose_origin']['code'] != signature():
        raise ValueError('Prose implementation changed; use a new output')
    return plan


def prepare(args):
    source = args.source.resolve() / 'inputs'
    out = args.output.resolve()
    if out == source.parent or out.is_relative_to(source.parent) or source.parent.is_relative_to(out):
        raise ValueError('Use a separate prose output directory')
    plan = validate_controls(source)
    body = literary_body(args.book.read_text(encoding='utf-8-sig'))
    origin = {'code': signature(), 'source_manifest_sha256': digest((source/'manifest.json').read_bytes()),
              'book_sha256': digest(args.book.read_bytes()), 'source': str(source),
              'title': 'Pride and Prejudice', 'author': 'Jane Austen'}
    marker = out/'preparation.json'
    if marker.exists():
        if read_json(marker) != origin:
            raise ValueError('Preparation inputs changed')
    elif out.exists() and any(out.iterdir()):
        raise ValueError('Use an empty output directory')
    write_json(marker, origin)
    if (out/'inputs/manifest.json').exists():
        validate(out/'inputs')
        return
    dst = out/'inputs'
    for name in plan['files']:
        target = dst/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source/name, target)
    (dst/'prose.txt').write_text(body, encoding='utf-8')
    plan = copy.deepcopy(plan)
    plan.update(arms=[ARM], prose_origin=origin,
        scope='Natural prose control; own historical A3 packet determines full prompt length per proposal; latest-prior fallback; no target internals exposed; same evaluator and instructions.')
    plan['files'] = {p.relative_to(dst).as_posix(): digest(p.read_bytes()) for p in dst.rglob('*')
                     if p.is_file() and p.name != 'manifest.json'}
    write_json(dst/'manifest.json', plan)
    validate(dst)
    print('Prepared prose control for three seeds; no inference or replay.', flush=True)


class ProseMatcher:
    """Tokenize corpus once; bounded full-prompt checks, no giant punctuation strings."""
    def __init__(self, body, tokenizer):
        self.tokenizer = tokenizer
        self.ids = tokenizer.encode(body, add_special_tokens=False)

    def match(self, build, target, limit, key):
        base = count(self.tokenizer, build(None))
        wanted = max(0, min(target, limit) - base)
        if not wanted:
            return None, build(None), {'corpus_token_start': None, 'matching_checks': 0}
        reserve = wanted + 1024
        if len(self.ids) <= reserve:
            raise ValueError('Book is too short for a contiguous excerpt')
        start = random.Random(key).randrange(len(self.ids)-reserve)
        n = max(1, wanted-12)
        best = (abs(base-target), None, build(None), 0)
        for checks in range(1, 13):
            text = self.tokenizer.decode(self.ids[start:start+n], skip_special_tokens=True)
            packet = {'_prose': text}
            prompt = build(packet)
            actual = count(self.tokenizer, prompt)
            if actual <= limit and abs(actual-target) < best[0]:
                best = (abs(actual-target), packet, prompt, n)
            if actual <= limit and abs(actual-target) <= 2:
                break
            next_n = max(1, min(reserve, n + min(target, limit)-actual))
            if next_n == n:
                break
            n = next_n
        return best[1], best[2], {'corpus_token_start': start, 'corpus_token_length': best[3],
                                  'matching_checks': checks}


def execute(args):
    validate(args.output/'inputs')
    state = {}
    original_messages = study.messages
    body = (args.output/'inputs/prose.txt').read_text(encoding='utf-8')
    matcher = None

    def packet(key, n):
        seq = read_json(args.output/'inputs/sequences'/str(args.seed)/f'{key}.json')['A3']
        selected = select(seq, n)
        state['key'] = f'{args.seed}:{key}:{n}'
        audit = {'length_reference_id': key, 'source_proposal': selected['proposal'] if selected else None,
                 'requested_proposal': n, 'repeated_previous': bool(selected and selected['proposal'] < n),
                 'reference_package': 'A3', 'target_internals_exposed': False}
        write_json(args.output/f'seed-{args.seed}'/ARM/key/f'attempt_{n:02d}/prose-selection.json', audit)
        state['audit'] = audit
        return {'_reference': selected['packet'] if selected else None}

    def initial(inputs, key, arm):
        return packet(key, 1)

    def refresh(folder, *unused):
        result = packet(folder.parent.name, int(folder.name.split('_')[-1])+1)
        return result, dict(state['audit'])

    def messages(case, code, verification, action, history, context, p, arm):
        if p and '_prose' in p:
            return legacy_messages(case, code, verification, action, history, context, prose=p['_prose'])
        if p and '_reference' in p:
            p = p['_reference']
        return original_messages(case, code, verification, action, history, context, p, arm)

    def fit(p, build, tokenizer, config):
        nonlocal matcher
        if not p or '_reference' not in p:
            return fit_packet(p, build, tokenizer, config)
        _, _, audit = fit_packet(p['_reference'], build, tokenizer, config)
        target = audit['input_tokens_after']
        if matcher is None:
            matcher = ProseMatcher(body, tokenizer)
        prose, prompt, details = matcher.match(build, target, audit['input_token_limit'], state['key'])
        actual = count(tokenizer, prompt)
        audit.update(details, input_tokens_after=actual, prose_target_tokens=target,
                     prose_delta_tokens=actual-target, length_match_within_8_tokens=abs(actual-target)<=8,
                     after={k: 0 for k in audit['after']}, serviceable=actual<=audit['input_token_limit'])
        return prose, prompt, audit

    import fcntl
    root = args.output/f'seed-{args.seed}'/ARM
    root.mkdir(parents=True, exist_ok=True)
    with (root/'.run.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
        with patch.object(study, 'initial_packet', initial), patch.object(study, 'refreshed', refresh), \
             patch.object(study, 'messages', messages), patch.object(runner, 'fit_packet', fit):
            runner.run(args)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'run', 'report'])
    parser.add_argument('--source', type=Path, default=Path('results/solver-needs-ladder-controls462'))
    parser.add_argument('--book', type=Path, default=Path('data/solver-needs-feedback-controls462/pride-and-prejudice-source.txt'))
    parser.add_argument('--output', type=Path, default=Path('results/solver-needs-ladder-prose462'))
    parser.add_argument('--seed', type=int, choices=SEEDS)
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.arm = ARM if args.command == 'run' else None
    if args.command == 'prepare':
        prepare(args)
    elif args.command == 'run':
        if args.seed is None:
            parser.error('run requires --seed')
        execute(args)
    else:
        with patch.object(study, 'ARMS', (ARM,)):
            study.report(args)


if __name__ == '__main__':
    main()
