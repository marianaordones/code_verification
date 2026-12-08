"""Wrong-internals donors restricted by paper category; reuse the frozen evaluator."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def mapping(cases, donors, same, seed):
    rng, usage, result = random.Random(seed), Counter(), {}
    for key in sorted(cases):
        item = cases[key]
        pool = [d for d in donors if d != key and cases[d]['family'] != item['family']
                and cases[d]['candidate_token_sha256'] != item['candidate_token_sha256']
                and ((cases[d]['paper_label'] == item['paper_label']) == same)]
        if not pool:
            raise ValueError('No valid complete-packet donor for ' + key)
        pool.sort(); rng.shuffle(pool)
        donor = min(pool, key=lambda d: usage[d])
        usage[donor] += 1
        result[key] = {'donor_id': donor, 'recipient_category': item['paper_label'],
                       'donor_category': cases[donor]['paper_label']}
    return result


def prepare(source, output, seed):
    source, output = source.resolve(), output.resolve()
    if source == output or source in output.parents or output in source.parents:
        raise ValueError('Source and output must be separate')
    original = read(source / 'manifest.json')
    cases = {k: read(source / 'cases' / (k + '.json')) for k in original['ids']}
    if len(cases) != 462:
        raise ValueError('Expected 462 tasks')
    # Reuse saved data, but certify bytes against the original manifest.
    for name, expected in original['files'].items():
        path = Path(name.replace('\\', '/'))
        if path.is_absolute() or '..' in path.parts:
            raise ValueError('Unsafe source path')
        if sha(source / path) != expected:
            raise ValueError('Source changed: ' + name)
    donors = []
    for k in sorted(cases):
        p = source / 'packets' / (k + '.json')
        if p.exists():
            packet = read(p)
            if (packet.get('base') or {}).get('queries') and packet.get('complement'):
                donors.append(k)
    # Freeze both mappings before creating output. No paper labels enter prompts.
    maps = {arm: mapping(cases, donors, arm == 'same_category', seed)
            for arm in ('same_category', 'different_category')}
    from feedback_controls import study
    implementation = {**study.implementation(), 'scripts/category_wrong_controls.py': sha(Path(__file__))}
    for arm, assignments in maps.items():
        folder = output / arm
        if folder.exists() and any(folder.iterdir()):
            saved = read(folder / 'manifest.json')
            if saved.get('mapping') != assignments or saved.get('generation_seed') != seed or saved.get('implementation') != implementation or saved.get('source_manifest_sha256') != sha(source / 'manifest.json'):
                raise ValueError('Existing preparation differs: ' + str(folder))
            continue
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source / 'cases', folder / 'cases')
        shutil.copytree(source / 'packets', folder / 'packets')
        plan = {**original, 'mapping': assignments, 'generation_seed': seed,
                'implementation': implementation, 'donor_mapping_seed': seed,
                'source_manifest_sha256': sha(source / 'manifest.json'),
                'policies': {'wrong': arm + '; complete base24k and complement16k from one other-program donor; frozen for all three proposals'},
                'scope': arm + ': 462 tasks; wrong base24k+complement16k; three proposals; untuned model; labels hidden; no correct-task replay.',
                'category_policy': arm}
        plan['files'] = {p.relative_to(folder).as_posix(): sha(p) for p in folder.rglob('*') if p.is_file()}
        (folder / 'manifest.json').write_text(json.dumps(plan, indent=2), encoding='utf-8')
        print('Prepared', arm, 'tasks=462', 'complete donor packets=' + str(len(donors)))
        print('Category pairs:', dict(Counter((a['recipient_category'], a['donor_category']) for a in assignments.values())))


def evaluate(command, inputs, output):
    from feedback_controls import study
    original_implementation = study.implementation
    def implementation():
        return {**original_implementation(), 'scripts/category_wrong_controls.py': sha(Path(__file__))}
    study.implementation = implementation
    plan = study.validate(inputs)
    cases = {k: read(inputs / 'cases' / (k + '.json')) for k in plan['ids']}
    for key, item in plan['mapping'].items():
        donor = item['donor_id']
        if (cases[key]['paper_label'] == cases[donor]['paper_label']) != (plan['category_policy'] == 'same_category'):
            raise ValueError('Category policy violation: ' + key)
    if command == 'check':
        print('Validated', plan['category_policy'], '462 tasks'); return
    if command == 'report':
        study.report(inputs, output, 'wrong')
        path = output / 'wrong/comparison.md'
        text = path.read_text(encoding='utf-8').replace(
            'Three TOTAL proposals. Correct feedback refreshed; wrong/prose frozen. No new no-feedback control.',
            'Three TOTAL proposals. Wrong donor packet frozen. Category labels are not sent to the model. No correct/no-feedback control in this experiment.')
        path.write_text(text, encoding='utf-8')
        return
    import fcntl
    root = output / 'wrong'; root.mkdir(parents=True, exist_ok=True)
    with (root / '.run.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        study.run(inputs, output, 'wrong')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=['prepare', 'check', 'run', 'report'])
    p.add_argument('--source', type=Path, default=Path('data/solver-needs-feedback-controls462'))
    p.add_argument('--inputs', type=Path)
    p.add_argument('--output', type=Path, default=Path('data/solver-needs-category-wrong462'))
    p.add_argument('--seed', type=int, default=20261208)
    args = p.parse_args()
    if args.command == 'prepare': prepare(args.source, args.output, args.seed)
    elif args.inputs is None: p.error('--inputs required')
    else: evaluate(args.command, args.inputs.resolve(), args.output.resolve())


if __name__ == '__main__': main()
