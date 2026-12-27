"""Copy frozen ladder inputs for new seeds; no new collection or inference."""
import argparse
import copy
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from baseline.storage import digest, read_json, write_json
from feedback_ladder.study import validate


def extend(source, output, seeds):
    source, output = Path(source).resolve(), Path(output).resolve()
    if source == output or source.is_relative_to(output) or output.is_relative_to(source):
        raise ValueError('Use separate, non-nested source and output directories')
    if not seeds or len(set(seeds)) != len(seeds) or any(not 0 <= s <= 2**32-4 for s in seeds):
        raise ValueError('New seeds must be unique valid integers')
    original = source / 'inputs'
    plan = validate(original)  # Includes current implementation and every input hash.
    if set(seeds) & set(plan['seeds']):
        raise ValueError('A seed was already prepared in the source; choose new seeds')
    target = output / 'inputs'
    identity = {'source_manifest_sha256': digest((original/'manifest.json').read_bytes()),
                'source': str(source), 'seeds': seeds}
    marker = output / 'seed-extension.json'
    if marker.exists():
        if read_json(marker) != identity:
            raise ValueError('Output belongs to another extension')
    elif output.exists() and any(output.iterdir()):
        raise ValueError('Output is not empty; use a new directory')
    write_json(marker, identity)
    if (target/'manifest.json').exists():
        saved = validate(target)
        if saved['seeds'] != seeds or saved.get('extended_from') != identity:
            raise ValueError('Existing output manifest differs')
        print('Reusing completed seed extension', flush=True)
        return
    for name in plan['files']:
        src, dst = original/name, target/name
        dst.parent.mkdir(parents=True, exist_ok=True)
        temporary = dst.with_name(dst.name+'.copying')
        shutil.copyfile(src, temporary)
        temporary.replace(dst)
    # Only bookkeeping changes. Cases, system prompt, packages and audits stay byte-identical.
    for name in ('preparation-identity.json', 'preparation-summary.json'):
        path = target/name
        if path.exists():
            value = read_json(path); value['seeds'] = seeds; write_json(path, value)
    updated = copy.deepcopy(plan)
    updated.update(seeds=seeds, extended_from=identity)
    updated['files'] = {name: digest((target/name).read_bytes()) for name in plan['files']}
    # Check the source again before committing a complete target manifest.
    validate(original)
    if digest((original/'manifest.json').read_bytes()) != identity['source_manifest_sha256']:
        raise ValueError('Source manifest changed during copying')
    write_json(target/'manifest.json', updated)
    validate(target)
    print(f'Copied {len(plan["ids"])} frozen cases for seeds {seeds}; no tokenization, replay or inference.', flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--seeds', type=int, nargs='+', required=True)
    a = p.parse_args()
    extend(a.source, a.output, a.seeds)


if __name__ == '__main__': main()
