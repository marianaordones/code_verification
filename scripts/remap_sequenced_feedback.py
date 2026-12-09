"""Change only wrong donors of an existing frozen sequenced study."""
import argparse
from collections import Counter
import json
from pathlib import Path
import random
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'scripts'))
import sequenced_feedback_study as study


def remap(cases, donors, previous, same, seed, exclusions=()):
    rng, usage, result = random.Random(seed), Counter(), {}
    for key in sorted(cases):
        item = cases[key]
        forbidden = {previous[key]['donor_id'], *(m[key]['donor_id'] for m in exclusions)}
        pool = [d for d in donors if d != key and d not in forbidden
                and cases[d]['family'] != item['family']
                and cases[d]['candidate_token_sha256'] != item['candidate_token_sha256']
                and ((cases[d]['paper_label'] == item['paper_label']) == same)]
        if not pool: raise ValueError('No alternative eligible donor: ' + key)
        pool.sort(); rng.shuffle(pool)
        donor = min(pool, key=lambda d: usage[d]); usage[donor] += 1
        result[key] = {'donor_id': donor, 'recipient_category': item['paper_label'],
                       'donor_category': cases[donor]['paper_label']}
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, default=ROOT / 'data/solver-needs-sequenced-feedback462')
    p.add_argument('--output', type=Path, default=ROOT / 'data/solver-needs-sequenced-feedback462-donors2')
    p.add_argument('--donor-seed', type=int, default=20261210)
    p.add_argument('--exclude-inputs', type=Path, action='append', default=[],
                   help='Also exclude donors from this previous preparation; repeatable')
    args = p.parse_args()
    source, output = args.source.resolve(), args.output.resolve()
    if output == source or source in output.parents or output in source.parents:
        p.error('Use a separate output directory')
    if output.exists() and any(output.iterdir()): p.error('Output must be empty; do not overwrite preparations')
    plan = study.validate(source)
    excluded = []
    excluded_receipts = []
    for previous_folder in args.exclude_inputs:
        previous_folder = previous_folder.resolve()
        previous_plan = study.validate(previous_folder)
        if (previous_plan['ids'] != plan['ids'] or previous_plan['config'] != plan['config']
                or previous_plan['files'] != plan['files']):
            raise ValueError('Previous preparation uses different tasks/configuration')
        excluded.append(previous_plan['mapping'])
        excluded_receipts.append({'path': str(previous_folder),
                                 'manifest_sha256': study.base.old.code_hash(previous_folder / 'manifest.json')})
    cases = {k: study.read_json(source / 'cases' / (k + '.json')) for k in plan['ids']}
    donors = []
    for k in sorted(cases):
        seq = study.read_json(source / 'sequences' / (k + '.json'))
        if seq and seq[0]['proposal'] == 1 and study.usable(seq[0]['packet']) and seq[0]['packet'].get('complement'):
            donors.append(k)
    mappings = {arm: remap(cases, donors, plan['mapping'][arm], arm == 'wrong_same', args.donor_seed,
                           [m[arm] for m in excluded])
                for arm in ('wrong_same', 'wrong_different')}
    original_hash = study.base.old.code_hash(source / 'manifest.json')
    shutil.copytree(source, output, dirs_exist_ok=True)
    plan['mapping'] = mappings
    plan['donor_mapping_seed'] = args.donor_seed
    plan['remap_provenance'] = {'source_preparation': str(source), 'source_manifest_sha256': original_hash,
        'builder_sha256': study.base.old.code_hash(Path(__file__)), 'changed_donors': {a: 462 for a in mappings},
        'additional_excluded_preparations': excluded_receipts,
        'policy': 'Every recipient gets a different donor than source; generation seeds/config/prompts/candidates/trajectories unchanged.'}
    study.write_json(output / 'manifest.json', plan)
    study.validate(output)
    print('Prepared new donors for both wrong arms: 462/462 changed per arm.')
    print('Generation seed preserved:', plan['generation_seed'], '; donor seed:', args.donor_seed)
    for arm, assignments in mappings.items():
        print(arm, dict(Counter((v['recipient_category'], v['donor_category']) for v in assignments.values())))


if __name__ == '__main__': main()
