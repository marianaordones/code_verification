"""CPU-only, deterministic export: unchanged multi-edit repairs + verified SMT exercises."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import random
import re
import urllib.request

from .examples import formula, make_example
from .logic import Unsupported

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'Qwen/Qwen2.5-Coder-14B-Instruct'
REVISION = 'aedcc2d42b622764e023cf882b6652e646b95671'


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''): h.update(chunk)
    return h.hexdigest()


class Tokenizer:
    """Exact no-tools Qwen2.5 chat serialization; checked against source token counts."""
    def __init__(self, path):
        from tokenizers import Tokenizer as Native
        self.native = Native.from_file(str(path))
    def count(self, turns, generation=False):
        if any(t['role'] not in ('system', 'user', 'assistant') for t in turns):
            raise ValueError('Only plain system/user/assistant messages are supported')
        text = ''.join('<|im_start|>' + t['role'] + '\n' + t['content'] + '<|im_end|>\n' for t in turns)
        if generation: text += '<|im_start|>assistant\n'
        return len(self.native.encode(text, add_special_tokens=False).ids)


def load_tokenizer(path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        url = f'https://huggingface.co/{MODEL}/resolve/{REVISION}/tokenizer.json'
        print('Downloading pinned tokenizer only (no model weights):', url, flush=True)
        temporary = path.with_suffix('.download')
        with urllib.request.urlopen(url, timeout=120) as response, temporary.open('wb') as output:
            while chunk := response.read(1024 * 1024): output.write(chunk)
        temporary.replace(path)
    return Tokenizer(path)


def payload_quantifiers(row):
    user = row['messages'][1]['content']
    match = re.search(r'<solver_internals>\s*(.*?)\s*</solver_internals>', user, re.S)
    if not match: return []
    payload = json.loads(match[1])
    candidates = {}
    rank = {'user_candidate': 0, 'candidate_definition': 1, 'operation_related_library': 2,
            'other_background': 3, 'generic_representation': 4}
    for query in payload.get('queries', []):
        for q in query.get('quantifiers', []):
            text = q.get('quantifier_smt')
            if text:
                candidates.setdefault(text, (rank.get(q.get('selection_category'), 3), query['id']))
    return [(text, query) for text, (_, query) in sorted(candidates.items(), key=lambda x: (x[1][0], x[0]))]


def build(args, tokenizer, z3):
    source, output = args.source.resolve(), args.output.resolve()
    if source == output or source in output.parents or output in source.parents:
        raise ValueError('Source and output must be separate directories')
    if output.exists() and any(output.iterdir()):
        raise ValueError('Output must be empty; keep previous results and use another output')
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('response_format') != 'safe-multiedit-v1' or manifest.get('package') != '50x3':
        raise ValueError('Expected the already-filtered 50x3 multi-edit export')
    contract_files = ['localized_sft/editor.py', 'localized_sft/prompt.py', 'prompts/safe-multiedit.txt',
                      'prompts/safe-internals.txt', 'repair_study/regions.py', 'repair_study/regions_v2.py',
                      'baseline/integrity.py', 'solver_needs_study/actions.py']
    # Reuse the frozen dataset, do not re-convert it with today's region selector.
    # Historical code drift is evidence to report, not permission to rewrite targets.
    contract_drift = [name for name in contract_files if sha(ROOT / name) != manifest['implementation'][name]]
    for split in ('train', 'validation'):
        if sha(source / f'{split}.jsonl') != manifest['files_sha256'][f'{split}.jsonl']:
            raise ValueError('Source file differs from its saved manifest: ' + split)
    output.mkdir(parents=True, exist_ok=True)
    counts, lengths, families, skipped = {}, {}, {}, Counter()
    cache, train_formula_keys, seen_examples = {}, set(), set()
    semantic_caps, generation_attempts = Counter(), Counter()
    examples_preview = []
    formula_audit = []
    all_ids = set()
    # Reserve a few usable validation formulas before creating any training
    # auxiliaries. Their parent repairs keep their original family split.
    viable_validation = {}
    with (source / 'validation.jsonl').open(encoding='utf-8') as stream:
        for index, line in enumerate(stream):
            if args.limit and index >= args.limit: break
            parent = json.loads(line)
            for raw, _ in payload_quantifiers(parent):
                if raw not in cache:
                    try: cache[raw] = formula(raw, z3)
                    except (ValueError, z3.Z3Exception, IndexError, TypeError, RecursionError) as error:
                        cache[raw] = str(error)
                        formula_audit.append({'formula_sha256': hashlib.sha256(raw.encode()).hexdigest(), 'status': 'unsupported', 'reason': str(error)})
                info = cache[raw]
                if isinstance(info, str) or info['key'] in viable_validation: continue
                try:
                    probes = [make_example(info, parent, 0, kind, z3) for kind in ('instantiate', 'match')]
                    if all(tokenizer.count(item['messages']) <= args.aux_max_tokens for item in probes):
                        viable_validation[info['key']] = True
                except (ValueError, z3.Z3Exception, IndexError, TypeError, RecursionError): pass
    early_training = set()
    with (source / 'train.jsonl').open(encoding='utf-8') as stream:
        for index, line in enumerate(stream):
            if index >= min(args.limit or 20, 20): break
            for raw, _ in payload_quantifiers(json.loads(line)):
                if raw not in cache:
                    try: cache[raw] = formula(raw, z3)
                    except (ValueError, z3.Z3Exception, IndexError, TypeError, RecursionError) as error:
                        cache[raw] = str(error)
                        formula_audit.append({'formula_sha256': hashlib.sha256(raw.encode()).hexdigest(), 'status': 'unsupported', 'reason': str(error)})
                if not isinstance(cache[raw], str): early_training.add(cache[raw]['key'])
    # Prefer held-out formulas outside the initial training pool, avoiding a tiny
    # pilot losing every usable training formula to the validation reservation.
    ordered = sorted(viable_validation, key=lambda key: (key in early_training,
                     hashlib.sha256((str(args.seed) + key).encode()).hexdigest()))
    holdout_count = min(len(ordered), max(2, math.ceil(len(ordered) * .1)))
    heldout_formulas = set(ordered[:holdout_count])
    print('Reserved validation auxiliary formulas:', len(heldout_formulas), flush=True)
    for split in ('train', 'validation'):
        stats, token_counts, split_families = Counter(), Counter(), set()
        with (source / f'{split}.jsonl').open(encoding='utf-8') as incoming, \
             (output / f'{split}.jsonl').open('w', encoding='utf-8') as outgoing, \
             (output / f'{split}-auxiliary.jsonl').open('w', encoding='utf-8') as aux_out:
            for line_index, line in enumerate(incoming):
                if args.limit and line_index >= args.limit: break
                row = json.loads(line)
                if row['id'] in all_ids: raise ValueError('Duplicate source ID: ' + row['id'])
                all_ids.add(row['id'])
                split_families.add(row['family_id'])
                full, prompt = row['conversion']['training_tokens'], row['conversion']['prompt_tokens']
                # Source bytes and original measurements are frozen. Calibrate the
                # formatter, then reuse those counts instead of tokenizing ~40M
                # unchanged repair tokens twice. New auxiliaries are always measured.
                if line_index < 8 or getattr(args, 'recheck_repair_tokens', False):
                    if full != tokenizer.count(row['messages']) or prompt != tokenizer.count(row['messages'][:-1], generation=True):
                        raise ValueError('Tokenizer/chat serialization disagrees with source token measurements: ' + row['id'])
                if full > 32768 or prompt + 4096 > 32768 or full - prompt > 4096:
                    raise ValueError('Previously converted repair no longer fits: ' + row['id'])
                outgoing.write(line if line.endswith('\n') else line + '\n')
                stats['repair'] += 1; token_counts['repair'] += full
                produced = Counter()
                candidates = payload_quantifiers(row)
                if not candidates: stats['repair_without_quantifiers'] += 1
                # Reproducible order among formulas without always selecting the same generic axiom.
                rng = random.Random(int(hashlib.sha256((str(args.seed) + row['family_id']).encode()).hexdigest()[:16], 16))
                rng.shuffle(candidates)
                candidates.sort(key=lambda pair: 0 if 'user_candidate' in pair[0] or 'candidate!' in pair[0] else 1)
                for raw, query_id in candidates:
                    if all(produced[k] >= args.per_repair for k in ('instantiate', 'match')): break
                    if raw not in cache:
                        try:
                            cache[raw] = formula(raw, z3)
                        except (ValueError, z3.Z3Exception, IndexError, TypeError, RecursionError) as error:
                            cache[raw] = str(error)
                            formula_audit.append({'formula_sha256': hashlib.sha256(raw.encode()).hexdigest(), 'status': 'unsupported', 'reason': str(error)})
                    info = cache[raw]
                    if isinstance(info, str):
                        skipped['unsupported_formula_occurrence'] += 1
                        continue
                    if split == 'train' and info['key'] in heldout_formulas:
                        skipped['reserved_auxiliary_validation_formula'] += 1
                        continue
                    # Avoid teaching the same auxiliary formula in train and auxiliary validation.
                    if split == 'validation' and info['key'] in train_formula_keys:
                        skipped['validation_formula_already_used_in_train_auxiliaries'] += 1
                        continue
                    for kind in ('instantiate', 'match'):
                        if produced[kind] >= args.per_repair: continue
                        cap_key = (split, info['key'], kind)
                        if semantic_caps[cap_key] >= args.per_formula or generation_attempts[cap_key] >= args.per_formula * 4:
                            skipped['per_formula_cap'] += 1
                            continue
                        index = generation_attempts[cap_key]
                        generation_attempts[cap_key] += 1
                        try:
                            item = make_example(info, row, index, kind, z3)
                            item['provenance'].update(source_query_id=query_id,
                                saved_quantifier_sha256=hashlib.sha256(raw.encode()).hexdigest())
                            n = tokenizer.count(item['messages'])
                            p = tokenizer.count(item['messages'][:-1], generation=True)
                            if n > args.aux_max_tokens or n - p > 4096 or p + 4096 > 32768:
                                raise Unsupported('auxiliary token cap')
                        except (ValueError, z3.Z3Exception, IndexError, TypeError, RecursionError) as error:
                            skipped[kind + ': ' + str(error)[:180]] += 1
                            continue
                        duplicate_key = hashlib.sha256(json.dumps(item['messages'], sort_keys=True).encode()).hexdigest()
                        if duplicate_key in seen_examples:
                            skipped['duplicate_auxiliary'] += 1
                            continue
                        seen_examples.add(duplicate_key)
                        semantic_caps[cap_key] += 1
                        produced[kind] += 1
                        if split == 'train': train_formula_keys.add(info['key'])
                        item['token_counts'] = {'full': n, 'prompt': p, 'assistant': n - p}
                        encoded = json.dumps(item, ensure_ascii=False) + '\n'
                        outgoing.write(encoded); aux_out.write(encoded)
                        stats[kind] += 1; token_counts[kind] += n
                        if kind == 'match': stats['matching_' + item['provenance']['matching_mode']] += 1
                        if len(examples_preview) < 10 and (kind != 'match' or len(examples_preview) < 8):
                            examples_preview.append(item)
                if (line_index + 1) % 100 == 0:
                    print(split, line_index + 1, dict(stats), flush=True)
        families[split], counts[split], lengths[split] = split_families, dict(stats), dict(token_counts)
    if families['train'] & families['validation']:
        raise ValueError('Source family leakage across splits')
    for split in counts:
        if not counts[split].get('repair'): raise ValueError('Empty repair split')
    warnings = []
    if contract_drift:
        warnings.append('Current code differs from the historical conversion for: ' + ', '.join(contract_drift) + '. Repair messages/targets remain frozen; no re-conversion or new Verus validation was performed.')
    if counts['train'].get('instantiate', 0) == 0 or counts['train'].get('match', 0) == 0:
        raise ValueError('No training examples for one auxiliary task; inspect the source/formula parser')
    if not counts['validation'].get('instantiate') or not counts['validation'].get('match'):
        warnings.append('Auxiliary validation is empty for at least one task after formula-overlap exclusions; repair validation remains unchanged.')
    for split, sizes in lengths.items():
        ratio = sizes['repair'] / sum(sizes.values())
        if ratio < .7: warnings.append(f'{split}: repair accounts for only {ratio:.1%} of full sequence tokens; consider fewer auxiliaries.')
    implementation = {path.relative_to(ROOT).as_posix(): sha(path) for path in [*Path(__file__).parent.glob('*.py'), ROOT / 'scripts/train_safe_sft.py', ROOT / 'scripts/train_safe_auxiliary.py', *(ROOT / name for name in contract_files)]}
    result = {**manifest, 'dataset_type': 'safe-multiedit-plus-smt-aux-v1',
              'response_format': 'safe-multiedit-v1', 'training_tasks': ['repair', 'instantiate', 'match'],
              'initialization': 'base Qwen2.5-Coder-14B-Instruct; no previous adapter',
              'source_export': str(source), 'source_manifest_sha256': sha(source / 'manifest.json'),
              'source_files_sha256': manifest['files_sha256'], 'source_counts': manifest['counts'],
              'source_contract_implementation': {name: manifest['implementation'][name] for name in contract_files},
              'current_vs_source_contract_drift': contract_drift,
              'counts': counts, 'full_sequence_tokens_by_task': lengths, 'warnings': warnings,
              'generation': {'seed': args.seed, 'per_repair_per_task': args.per_repair,
                             'per_formula_per_task_cap': args.per_formula, 'aux_max_tokens': args.aux_max_tokens,
                             'limit_per_split': args.limit, 'z3_version': z3.get_full_version(),
                             'synthetic_scope': 'constructed typed terms/substitutions, real saved formulas and triggers',
                             'verus_executed': False, 'solver_check_executed': False,
                             'signature_note': 'constructed monomorphic signature; unresolved type variables become explicit abstract sorts, not guessed concrete source types'},
              'tokenizer': {'model': MODEL, 'revision': REVISION, 'tokenizer_json_sha256': sha(args.tokenizer),
                            'serialization': 'plain Qwen2.5 im_start/im_end',
                            'repair_counts': 'inherited from hash-verified source, first 8 rows per split recalibrated' if not getattr(args, 'recheck_repair_tokens', False) else 'all repair rows retokenized',
                            'auxiliary_counts': 'all new rows tokenized'},
              'implementation': implementation,
              'implementation_lf_sha256': {name: hashlib.sha256((ROOT / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest() for name in implementation},
              'reference_validation': 'Repair validation inherited unchanged; auxiliary typing/substitution/matching checked by code and Z3 parsing. No new Verus or solver check().',
              'files_sha256': {f'{s}.jsonl': sha(output / f'{s}.jsonl') for s in counts},
              'auxiliary_files_sha256': {f'{s}-auxiliary.jsonl': sha(output / f'{s}-auxiliary.jsonl') for s in counts},
              'skipped': dict(skipped), 'families_preserved': True,
              'auxiliary_validation_formula_disjoint_from_training_auxiliaries': True}
    result['reserved_auxiliary_validation_formulas'] = sorted(heldout_formulas)
    (output / 'manifest.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    (output / 'formula-audit.jsonl').write_text(''.join(json.dumps(x) + '\n' for x in formula_audit), encoding='utf-8')
    (output / 'examples.json').write_text(json.dumps(examples_preview, indent=2), encoding='utf-8')
    report = ['# SAFE multi-edit + SMT auxiliary tasks', '',
              '| Split | Unchanged repairs | Instantiation | Matching |', '|---|---|---|---|']
    for split, c in counts.items():
        report.append(f'| {split} | {c.get("repair", 0)} | {c.get("instantiate", 0)} | {c.get("match", 0)} |')
    report += ['', 'Full sequence tokens by task: ' + json.dumps(lengths), '',
               'Warnings: ' + json.dumps(warnings), '',
               'Repairs retain original messages and inherited validation. No Verus run.',
               'Auxiliary substitutions, terms and equalities are constructed; they are not observed search events.',
               'Only the supported typed first-order fragment is exported. Unsupported/oversized cases are counted in manifest.json.',
               'Matching labels concern the explicit finite ground universe, not Z3 scheduling or all possible instantiations.']
    for item in examples_preview[:4]:
        report += ['', '## ' + item['kind'] + ' — ' + item['id'], '',
                   '```json', item['messages'][1]['content'], '```', '',
                   'Target:', '```json', item['messages'][2]['content'], '```']
    (output / 'report.md').write_text('\n'.join(report) + '\n', encoding='utf-8')
    print(json.dumps({'output': str(output), 'counts': counts, 'tokens': lengths, 'warnings': warnings}, indent=2), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, default=ROOT / 'data/sft-local-multiedit-v1')
    p.add_argument('--output', type=Path, default=ROOT / 'data/sft-multiedit-aux-v2')
    p.add_argument('--tokenizer', type=Path, default=ROOT / '.cluster/aux-tokenizer/tokenizer.json')
    p.add_argument('--per-repair', type=int, default=2, help='Upper bound per auxiliary task per repair')
    p.add_argument('--per-formula', type=int, default=24, help='Upper bound per auxiliary task per formula per split')
    p.add_argument('--aux-max-tokens', type=int, default=2048)
    p.add_argument('--seed', type=int, default=20261201)
    p.add_argument('--limit', type=int, help='Pilot only: maximum repair rows per split')
    p.add_argument('--recheck-repair-tokens', action='store_true', help='Retokenize every unchanged repair instead of reusing frozen counts (slower)')
    args = p.parse_args()
    if min(args.per_repair, args.per_formula, args.aux_max_tokens) < 1 or (args.limit is not None and args.limit < 1):
        p.error('Limits must be positive')
    import z3
    if z3.get_version() != (4, 12, 5, 0):
        raise ValueError('Use z3-solver==4.12.5.0 in the Python running this builder')
    build(args, load_tokenizer(args.tokenizer), z3)


if __name__ == '__main__': main()
