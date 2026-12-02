"""Portable, CPU-only validation before a training job or model load."""
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''): h.update(chunk)
    return h.hexdigest()


def lf_sha(path):
    # Code text may be checked out with CRLF on Windows and LF on Linux.
    # Data files deliberately do NOT receive this relaxation.
    return hashlib.sha256(Path(path).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def relative_file(root, name):
    portable = PurePosixPath(str(name).replace('\\', '/'))
    if portable.is_absolute() or not portable.parts or any(p in ('.', '..') or ':' in p for p in portable.parts):
        raise ValueError('Expected a relative manifest path: ' + str(name))
    root = Path(root).resolve()
    path = root.joinpath(*portable.parts).resolve()
    if not path.is_relative_to(root):
        raise ValueError('Manifest path escapes its root: ' + str(name))
    return path


def validate(data, root=ROOT):
    data, root = Path(data).resolve(), Path(root).resolve()
    manifest_path = data / 'manifest.json'
    if not manifest_path.is_file():
        raise ValueError('Dataset manifest missing: ' + str(manifest_path))
    m = json.loads(manifest_path.read_text(encoding='utf-8'))
    if m.get('dataset_type') != 'safe-multiedit-plus-smt-aux-v1' or m.get('response_format') != 'safe-multiedit-v1':
        raise ValueError('Expected the mixed multi-edit/SMT auxiliary export')
    if m.get('generation', {}).get('limit_per_split'):
        raise ValueError('Pilot dataset: use the complete export for training')
    if set(m.get('files_sha256', {})) != {'train.jsonl', 'validation.jsonl'}:
        raise ValueError('Expected train.jsonl and validation.jsonl hashes')
    errors, code_text_equivalent = [], []
    for name, expected in m['files_sha256'].items():
        path = relative_file(data, name)
        if not path.is_file(): errors.append('Missing data file: ' + str(path))
        elif sha(path) != expected: errors.append('Data SHA256 mismatch: ' + name)
    canonical = {str(k).replace('\\', '/'): v for k, v in m.get('implementation_lf_sha256', {}).items()}
    seen = set()
    for name, expected in m.get('implementation', {}).items():
        key = str(name).replace('\\', '/')
        if key in seen: raise ValueError('Duplicate portable implementation path: ' + key)
        seen.add(key)
        path = relative_file(root, name)
        if not path.is_file(): errors.append('Missing implementation file: ' + str(path))
        elif sha(path) != expected:
            if key in canonical and lf_sha(path) == canonical[key]: code_text_equivalent.append(key)
            else: errors.append('Implementation SHA256 mismatch: ' + key)
    if not seen: errors.append('No implementation fingerprints in manifest')
    if errors:
        raise ValueError('Preflight failed before loading the model:\n- ' + '\n- '.join(errors) +
                         '\nCopy the matching code and updated manifest; do not recompute hashes blindly.')
    counts, family_sets, formula_sets, ids = {}, {}, {}, set()
    for split in ('train', 'validation'):
        counter, families, formulas = Counter(), set(), set()
        with (data / f'{split}.jsonl').open(encoding='utf-8') as stream:
            for line_number, line in enumerate(stream, 1):
                label = f'{split}:{line_number}'
                try:
                    row = json.loads(line)
                    if not isinstance(row['id'], str) or row['id'] in ids: raise ValueError('duplicate or invalid row ID')
                    ids.add(row['id'])
                    if not isinstance(row['family_id'], str) or not row['family_id']: raise ValueError('missing family ID')
                    families.add(row['family_id'])
                    turns = row['messages']
                    if [t['role'] for t in turns] != ['system', 'user', 'assistant']: raise ValueError('expected system/user/assistant')
                    if any(not isinstance(t['content'], str) or not t['content'].strip() for t in turns): raise ValueError('empty/non-text message')
                    target = json.loads(turns[-1]['content'])
                    if row['kind'].startswith('aux_'):
                        kind = row['kind'][4:]
                        n, p = row['token_counts']['full'], row['token_counts']['prompt']
                        formulas.add(row['provenance']['formula_sha256'])
                        if kind == 'instantiate':
                            if set(target) != {'instance_smt'} or not isinstance(target['instance_smt'], str) or not target['instance_smt'].strip():
                                raise ValueError('invalid instantiation target')
                        elif kind == 'match':
                            if set(target) != {'matching_possible', 'substitution'} or type(target['matching_possible']) is not bool or not isinstance(target['substitution'], dict):
                                raise ValueError('invalid matching target')
                            if any(not isinstance(k, str) or not isinstance(v, str) for k, v in target['substitution'].items()): raise ValueError('invalid substitution terms')
                            if not target['matching_possible'] and target['substitution']: raise ValueError('negative matching target has a substitution')
                        else: raise ValueError('unknown auxiliary task')
                    else:
                        kind = 'repair'
                        n, p = row['conversion']['training_tokens'], row['conversion']['prompt_tokens']
                        if not isinstance(target, dict) or set(target) != {'edits'} or not isinstance(target['edits'], list) or not target['edits']:
                            raise ValueError('invalid multi-edit target')
                        sites = []
                        for edit in target['edits']:
                            if set(edit) != {'site_id', 'replacement'} or any(not isinstance(edit[k], str) for k in edit): raise ValueError('invalid edit fields')
                            sites.append(edit['site_id'])
                        if len(sites) != len(set(sites)): raise ValueError('duplicate edit site ID')
                    if not isinstance(n, int) or not isinstance(p, int) or not 0 < p < n <= 32768 or p + 4096 > 32768 or n - p > 4096:
                        raise ValueError('recorded token length exceeds context/output budget')
                    counter[kind] += 1
                except (KeyError, TypeError, ValueError, AttributeError) as error:
                    raise ValueError(label + ': ' + str(error)) from error
        if not counter['repair']: raise ValueError('Empty repair split: ' + split)
        for kind in ('repair', 'instantiate', 'match'):
            if counter[kind] != m['counts'][split].get(kind, 0): raise ValueError('Manifest row count mismatch: ' + split + '/' + kind)
        counts[split], family_sets[split], formula_sets[split] = dict(counter), families, formulas
    if family_sets['train'] & family_sets['validation']: raise ValueError('Family leakage across splits')
    if formula_sets['train'] & formula_sets['validation']: raise ValueError('Auxiliary formula leakage across splits')
    return {'dataset': str(data), 'manifest_sha256': sha(manifest_path), 'counts': counts,
            'data_hashes_valid': True, 'implementation_hashes_valid': True,
            'code_files_equivalent_after_crlf_normalization': code_text_equivalent,
            'family_leakage': False, 'auxiliary_formula_leakage': False,
            'length_validation': 'saved token counts; trainer independently tokenizes all rows before loading weights',
            'gpu_or_z3_required': False}
