"""Frozen resistant VerusBench candidates, C versus G, two new repairs each."""
import argparse
from collections import Counter
import copy
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import sys
import time

from baseline.benchmark import load_tasks
from baseline.integrity import IntegrityValidator, tokens as source_tokens
from baseline.obligation import ObligationVerifier
from baseline.prompts import ROOT
from baseline.provenance import file_hashes, tool_identity
from baseline.storage import digest, read_json, write_json, write_text
from baseline.verifier import execute
from diagnostics.z3_internals import identity as z3_identity
from scripts.claude_bounded import BoundedClaude
from scripts.resume_sonnet46_new25 import validate_quota_failure, archive
from solver_needs_study.__main__ import load_tokenizer
from solver_needs_study.claude_code import preflight
from scope_study.packets import dump
from verusbench_study.__main__ import tools, identity, run_lock, extract_source
from .evidence import build, tokens

CONFIG = ROOT / 'configs/verusbench-claude-scope.json'
PROMPT = ROOT / 'prompts/verusbench-claude-scope/system.txt'
DEFAULT = ROOT / 'results/verusbench-claude-scope-resistant30-v1'
OVERVIEW = Path(os.environ.get('CLAUDE_SCOPE_OVERVIEW', str(ROOT / 'results/verusbench-sonnet46-150-overview/overview.json')))
ARMS = ('C', 'G')


def configuration():
    cfg = read_json(CONFIG)
    if (cfg['model'], cfg['effort'], cfg['repair_proposals']) != ('claude-sonnet-4-6', 'low', 2):
        raise ValueError('Expected Sonnet 4.6 Low and two new repair proposals')
    return cfg


def implementation():
    paths = [CONFIG, PROMPT, ROOT / 'prompts/v4/system.txt', *sorted(Path(__file__).parent.glob('*.py')),
             ROOT / 'scripts/run_claude_scope.sh', ROOT / 'scripts/setup_claude_scope.sh',
             ROOT / 'scripts/claude_bounded.py',
             *sorted((ROOT / 'tools/claude_smt_scope_export').rglob('*.rs')),
             ROOT / 'tools/claude_smt_scope_export/Cargo.toml', ROOT / 'scope_study/collect.py',
             ROOT / 'scope_study/packets.py', ROOT / 'scope_study/__main__.py',
             *sorted((ROOT / 'baseline').glob('*.py')),
             *sorted((ROOT / 'diagnostics').glob('*.py')),
             *sorted((ROOT / 'repair_study').glob('*.py')),
             *sorted((ROOT / 'solver_needs_study').glob('*.py')),
             ROOT / 'verusbench_study/__main__.py', ROOT / 'verusbench_sonnet46/__main__.py',
             ROOT / 'scripts/resume_sonnet46_new25.py', ROOT / 'solver_needs_study/claude_code.py']
    return file_hashes(paths)


def exporter_path():
    path = Path(os.environ.get('SMT_SCOPE_EXPORTER', ''))
    if not path.is_file():
        raise ValueError('Run bash scripts/setup_claude_scope.sh first')
    metadata = path.with_name('build.json')
    if not metadata.exists() or read_json(metadata)['scope_commit'] != configuration()['scope_commit']:
        raise ValueError('Missing/wrong Scope build provenance')
    expected = read_json(metadata)
    actual_sources = file_hashes([ROOT / 'tools/claude_smt_scope_export/Cargo.toml', ROOT / 'tools/claude_smt_scope_export/src/main.rs'])
    if expected['sources'] != actual_sources or expected['binary_sha256'] != digest(path.read_bytes()):
        raise ValueError('Exporter source/binary changed; rebuild in its own cache')
    return path.resolve()


def native_tools():
    runtime = tools()
    exporter = exporter_path()
    runtime['scope_exporter'] = {'path': str(exporter), 'sha256': digest(exporter.read_bytes())}
    return runtime


def local_runtime():
    return {'python': sys.version, 'cli': preflight(),
            'packages': {p: importlib.metadata.version(p) for p in ('transformers', 'tokenizers', 'z3-solver')}}


def selection(overview):
    previous = read_json(overview)
    if not previous.get('complete'):
        raise ValueError('Previous 150-ID overview must be complete')
    rows = previous['rows']
    if len(rows) != 150 or len({r['id'] for r in rows}) != 150:
        raise ValueError('Expected exactly 150 distinct previous IDs')
    states = Counter((r['with_internals'], r['without_internals']) for r in rows)
    if states[('success', 'success')] != 119 or states[('failed', 'failed')] != 23 or states[('success', 'failed')] != 5 or states[('failed', 'success')] != 2:
        raise ValueError('Previous results differ from the approved 124/121 snapshot')
    inventory = {t['id']: t for t in load_tasks(ROOT / 'data/manifest.json')}
    chosen = []
    for row in rows:
        if 'failed' not in (row['with_internals'], row['without_internals']):
            continue
        source = Path(row['source']).resolve()
        common = source / 'shared' / row['id'] / 'attempt_01'
        check, guard = read_json(common / 'verification.json'), read_json(common / 'integrity.json')
        queries = read_json(common / 'solver/report.json')['queries']
        suitable = guard['valid'] and check['error_type'] == 'verification' and any(q['result'] in ('sat', 'unknown') for q in queries)
        origin = common if suitable else source / 'inputs' / row['id']
        candidate = origin / ('candidate.rs' if suitable else 'original.rs')
        original = source / 'inputs' / row['id'] / 'original.rs'
        checked, integrity = read_json(origin / 'verification.json'), read_json(origin / 'integrity.json')
        report = read_json(origin / 'solver/report.json')
        if checked['success'] or not integrity['valid'] or checked['error_type'] != 'verification':
            raise ValueError('Approved frozen candidate unsuitable: ' + row['id'])
        if not any(q['result'] in ('sat', 'unknown') for q in report['queries']):
            raise ValueError('No saved SAT/UNKNOWN query: ' + row['id'])
        if digest(original.read_bytes()) != inventory[row['id']]['sha256']:
            raise ValueError('Original source hash changed: ' + row['id'])
        chosen.append({'id': row['id'], 'origin': str(origin), 'candidate_file': candidate.name,
            'original': str(original), 'origin_kind': 'shared_first' if suitable else 'saved_original_fallback',
            'candidate_sha256': digest(candidate.read_bytes()), 'original_sha256': digest(original.read_bytes()),
            'verification_sha256': digest((origin / 'verification.json').read_bytes()),
            'integrity_sha256': digest((origin / 'integrity.json').read_bytes()),
            'solver_report_sha256': digest((origin / 'solver/report.json').read_bytes()),
            'previous_with': row['with_internals'], 'previous_without': row['without_internals']})
    if len(chosen) != 30 or sum(c['origin_kind'] == 'saved_original_fallback' for c in chosen) != 8:
        raise ValueError('Expected approved 22 shared candidates plus eight original fallbacks')
    return chosen


def copy_solver(origin, destination, config):
    source_report = origin / 'solver/report.json'
    report = read_json(source_report)
    selected = [q for q in report['queries'] if q['result'] in ('sat', 'unknown')][:config['max_queries']]
    (destination / 'solver').mkdir(parents=True, exist_ok=True)
    for query in selected:
        source = (origin / 'solver' / query['file']).resolve()
        if not source.is_relative_to((origin / 'solver').resolve()) or Path(query['file']).name != query['file']:
            raise ValueError('Unexpected captured query path')
        shutil.copy2(source, destination / 'solver' / query['file'])
    write_json(destination / 'solver/original-report.json', report)
    write_json(destination / 'solver/report.json', {**report, 'queries': selected,
        'original_query_count': len(report['queries']), 'selection': 'first up to three saved SAT/UNKNOWN queries',
        'source_report_sha256': digest(source_report.read_bytes())})


def copy_input(case, destination, config):
    origin = Path(case['origin'])
    files = {'original.rs': (Path(case['original']), case['original_sha256']),
             'candidate.rs': (origin / case['candidate_file'], case['candidate_sha256']),
             'verification.json': (origin / 'verification.json', case['verification_sha256']),
             'integrity.json': (origin / 'integrity.json', case['integrity_sha256'])}
    for name, (source, sha) in files.items():
        if digest(source.read_bytes()) != sha:
            raise ValueError('Source artifact changed: ' + str(source))
        if (destination / name).exists() and (destination / name).read_bytes() != source.read_bytes():
            raise ValueError('Frozen copy changed: ' + name)
        destination.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination / name)
    source_report = origin / 'solver/report.json'
    if digest(source_report.read_bytes()) != case['solver_report_sha256']:
        raise ValueError('Source solver report changed')
    copy_solver(origin, destination, config)
    write_json(destination / 'origin.json', case)


def messages(original, candidate, verification, integrity, evidence, history, arm):
    user = ('Repair the current candidate while preserving original_program.\n<original_program>\n' + original +
            '\n</original_program>\n<current_candidate>\n' + candidate + '\n</current_candidate>\n' +
            '<verus_diagnostics>\n' + verification['stdout'] + '\n' + verification['stderr'] +
            '\n</verus_diagnostics>\n<integrity_diagnostics>\n' + dump(integrity) +
            '\n</integrity_diagnostics>\n<rejected_proposals>\n' + dump(history) +
            '\n</rejected_proposals>\n<common_internals>\n' + dump(evidence['common']) + '\n</common_internals>\n')
    if arm == 'G':
        scope = {'X': evidence['scope']['X'], 'Y': evidence['scope']['Y'],
                 'omissions': evidence['scope']['omissions'],
                 'availability': [{'query_id': s['query_id'], 'status': s['status'], 'inventory': s.get('inventory')} for s in evidence['scope_collection']]}
        user += '<scope_internals>\n' + dump(scope) + '\n</scope_internals>\n'
    user += 'Return the complete annotated Rust/Verus source only.'
    system = (ROOT / 'prompts/v4/system.txt').read_text(encoding='utf-8') + '\n' + PROMPT.read_text(encoding='utf-8')
    return [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]


def fit_evidence(folder, original, candidate, checked, integrity, evidence, history, tok, cfg):
    value = copy.deepcopy(evidence)
    omitted = Counter(evidence.get('fit_omissions', {}))
    while True:
        prompt = messages(original, candidate, checked, integrity, value, history, 'G')
        count = len(tok.apply_chat_template(prompt, tokenize=True, add_generation_prompt=True))
        extra = {'X': value['scope']['X'], 'Y': value['scope']['Y'],
                 'omissions': value['scope']['omissions'],
                 'availability': [{'query_id': s['query_id'], 'status': s['status'], 'inventory': s.get('inventory')} for s in value['scope_collection']]}
        if count + cfg['max_tokens'] <= cfg['max_model_len'] and tokens(tok, extra) <= cfg['x_budget'] + cfg['y_budget']:
            break
        keys = [k for k in ('X', 'Y') if value['scope'][k]]
        if not keys:
            raise ValueError('Common prompt/metadata exceeds context or Scope budget; no shared-content truncation')
        key = max(keys, key=lambda k: tokens(tok, value['scope'][k]))
        value['scope'][key].pop()
        omitted[key] += 1
    value['fit_omissions'] = dict(omitted)
    value['actual_tokens'] = {arm: len(tok.apply_chat_template(
        messages(original, candidate, checked, integrity, value, history, arm), tokenize=True, add_generation_prompt=True)) for arm in ARMS}
    value['actual_tokens'].update(X=tokens(tok, value['scope']['X']), Y=tokens(tok, value['scope']['Y']))
    if digest(dump(value['common']).encode()) != evidence['common_sha256']:
        raise ValueError('Common block changed during fitting')
    write_json(folder / 'exposed-evidence.json', value)
    return value


def file_snapshot(root):
    # Freeze exposed packets and their complete raw collection artifacts.
    return {str(p.relative_to(root)): digest(p.read_bytes()) for p in (root / 'inputs').rglob('*') if p.is_file()}


def prepare(root, overview, only=None):
    cfg, native = configuration(), native_tools()
    prep = root / 'preparation.json'
    if prep.exists():
        plan = read_json(prep)
        if plan['implementation'] != implementation() or plan['config'] != cfg or plan['tools'] != identity(native):
            raise ValueError('Code/config/tools changed during preparation')
    else:
        plan = {'config': cfg, 'implementation': implementation(), 'tools': identity(native),
                'cases': selection(overview), 'source_overview': str(overview.resolve()),
                'source_overview_sha256': digest(overview.read_bytes())}
        write_json(prep, plan)
        write_json(root / 'selection.json', plan['cases'])
    if (root / 'manifest.json').exists():
        validate(root, native)
        print('Already prepared:', root)
        return
    tok = load_tokenizer({'provider': 'claude_code'})
    selected = [c for c in plan['cases'] if only is None or c['id'] == only]
    if not selected:
        raise ValueError('Requested ID is outside frozen selection')
    for case in selected:
        folder = root / 'inputs' / case['id']
        if (folder / 'ready.json').exists():
            continue
        started = time.monotonic()
        copy_input(case, folder, cfg)
        original = (folder / 'original.rs').read_text(encoding='utf-8')
        candidate = (folder / 'candidate.rs').read_text(encoding='utf-8')
        checked, integrity = read_json(folder / 'verification.json'), read_json(folder / 'integrity.json')
        evidence = build(folder, original, candidate, checked, tok, cfg, native['scope_exporter']['path'])
        exposed = fit_evidence(folder, original, candidate, checked, integrity, evidence, [], tok, cfg)
        write_json(folder / 'ready.json', {'origin_kind': case['origin_kind'], 'seconds': time.monotonic() - started,
            'X_bundles': len(exposed['scope']['X']), 'Y_bundles': len(exposed['scope']['Y']),
            'tokens': exposed['actual_tokens'], 'common_sha256': exposed['common_sha256']})
        print('PREPARED', case['id'], read_json(folder / 'ready.json'), flush=True)
    ready = [c for c in plan['cases'] if (root / 'inputs' / c['id'] / 'ready.json').exists()]
    coverage = {c['id']: read_json(root / 'inputs' / c['id'] / 'ready.json') for c in ready}
    write_json(root / 'coverage.json', coverage)
    if len(ready) == len(plan['cases']):
        write_json(root / 'manifest.json', {**plan, 'files': file_snapshot(root)})
        print('All 30 prepared. Inspect coverage.json before inference.', flush=True)
    else:
        print(f'Prepared {len(ready)}/30. Repeat prepare to complete local collection.')


def validate(root, native):
    manifest = read_json(root / 'manifest.json')
    if manifest['implementation'] != implementation() or manifest['config'] != configuration() or manifest['tools'] != identity(native):
        raise ValueError('Frozen implementation/config/native tools changed')
    for name, sha in manifest['files'].items():
        if digest((root / name).read_bytes()) != sha:
            raise ValueError('Frozen input/evidence changed: ' + name)
    return manifest


def run_arm(root, case, arm, cfg, inference, verifier, guard, exporter):
    output = root / arm / case['id']
    if (output / 'task.json').exists():
        return
    source = root / 'inputs' / case['id']
    original = (source / 'original.rs').read_text(encoding='utf-8')
    current = (source / 'candidate.rs').read_text(encoding='utf-8')
    checked, integrity = read_json(source / 'verification.json'), read_json(source / 'integrity.json')
    evidence = read_json(source / 'exposed-evidence.json')
    history, records = [], []
    for proposal in (2, 3):
        folder = output / f'attempt_{proposal:02}'
        if not (folder / 'result.json').exists():
            prompt = messages(original, current, checked, integrity, evidence, history, arm)
            prompt_tokens = len(inference.tokenizer.apply_chat_template(prompt, tokenize=True, add_generation_prompt=True))
            if prompt_tokens + cfg['max_tokens'] > cfg['max_model_len']:
                raise ValueError('Prompt exceeds context before inference')
            request = {'messages': prompt, 'config': cfg, 'candidate_sha256': digest(current.encode()),
                'initial_candidate_sha256': case['candidate_sha256'], 'common_sha256': evidence['common_sha256'],
                'proposal': proposal, 'repair_index': proposal - 1, 'arm': arm,
                'token_counts': {'prompt_qwen': prompt_tokens, **evidence['actual_tokens']},
                'origin': case['origin_kind']}
            if (folder / 'request.json').exists() and read_json(folder / 'request.json') != request:
                raise ValueError('Pending request changed')
            write_json(folder / 'request.json', request)
            write_json(folder / 'exposure.json', {'common': evidence['common'],
                'scope': {'X': evidence['scope']['X'], 'Y': evidence['scope']['Y']} if arm == 'G' else None,
                'scope_collection': evidence['scope_collection'] if arm == 'G' else 'withheld_by_design',
                'tokens': request['token_counts'], 'fit_omissions': evidence.get('fit_omissions', {})})
            if (folder / 'response.json').exists():
                response = read_json(folder / 'response.json')
            else:
                response = inference.generate_at(prompt, cfg, folder)
                write_json(folder / 'response.json', response)
            edit_error, proposed = None, current
            try:
                proposed, extraction = extract_source(response['text'])
                if not proposed or source_tokens(proposed) == source_tokens(current):
                    raise ValueError('Empty/unchanged proposal')
            except ValueError as error:
                proposed, edit_error = current, str(error)
            write_text(folder / 'candidate.rs', proposed)
            valid = guard.validate(source / 'original.rs', folder / 'candidate.rs')
            result = verifier.verify(folder / 'candidate.rs')
            write_json(folder / 'integrity.json', valid)
            write_json(folder / 'verification.json', result)
            if result['error_type'] == 'verifier_error':
                raise RuntimeError('Verifier infrastructure failure')
            if valid.get('status') == 'checker_error':
                from verusbench_sonnet46.__main__ import known_input_parse_error
                if known_input_parse_error(valid) and not result['success'] and result['error_type'] in ('syntax', 'compilation'):
                    write_json(folder / 'integrity-before-recovery.json', valid)
                    valid = {**valid, 'valid': False, 'status': 'unparseable',
                             'recovery': 'Known input parse error also rejected by Verus frontend'}
                    write_json(folder / 'integrity.json', valid)
                else:
                    raise RuntimeError('Unexpected integrity checker infrastructure failure')
            success = result['success'] and valid['valid'] and edit_error is None and not response.get('resource_exhausted')
            category = ('resource_stop' if response.get('resource_exhausted') else 'edit_error' if edit_error else
                        'integrity_rejected' if not valid['valid'] else 'success' if success else 'verus_failure')
            record = {'attempt': proposal, 'repair_index': proposal - 1, 'success': bool(success),
                'category': category, 'edit_error': edit_error, 'error_type': result['error_type'],
                'resource_stop_reason': response.get('resource_stop_reason'),
                'candidate_accepted_as_state': bool(valid['valid'] and not edit_error),
                'output_tokens': response.get('output_tokens'), 'input_tokens': response.get('input_tokens'),
                'seconds': response['inference_seconds'],
                'prompt_qwen_tokens': prompt_tokens,
                'common_sha256': evidence['common_sha256'],
                'raw_base_tokens': evidence.get('tokens', {}).get('raw_base'),
                'raw_complement_tokens': evidence.get('tokens', {}).get('raw_complement'),
                'Scope_X_bundles': len(evidence['scope']['X']) if arm == 'G' else 0,
                'Scope_Y_bundles': len(evidence['scope']['Y']) if arm == 'G' else 0}
            write_json(folder / 'result.json', record)
        record = read_json(folder / 'result.json')
        records.append(record)
        print(arm, case['id'], f'proposal {proposal}', record['category'], flush=True)
        if record['success']:
            break
        if record['candidate_accepted_as_state']:
            current = (folder / 'candidate.rs').read_text(encoding='utf-8')
            checked, integrity = read_json(folder / 'verification.json'), read_json(folder / 'integrity.json')
        history.append({'proposal': proposal, 'outcome': record,
            'rejected_source': (folder / 'candidate.rs').read_text(encoding='utf-8'),
            'verus_diagnostics': read_json(folder / 'verification.json'),
            'integrity_diagnostics': read_json(folder / 'integrity.json')})
        if proposal == 2:
            next_folder = folder / 'next-evidence'
            if (next_folder / 'exposed-evidence.json').exists():
                evidence = read_json(next_folder / 'exposed-evidence.json')
            else:
                next_folder.mkdir(parents=True, exist_ok=True)
                write_text(next_folder / 'candidate.rs', current)
                write_json(next_folder / 'verification.json', checked)
                if record['candidate_accepted_as_state']:
                    copy_solver(folder, next_folder, cfg)
                    evidence = build(next_folder, original, current, checked, inference.tokenizer, cfg, exporter)
                else:
                    write_json(next_folder / 'retained-state-reuse.json', {
                        'candidate_sha256': digest(current.encode()), 'common_sha256': evidence['common_sha256'],
                        'reason': 'Invalid/resource-limited proposal did not change retained candidate'})
                evidence = fit_evidence(next_folder, original, current, checked, integrity, evidence, history, inference.tokenizer, cfg)
    write_json(output / 'task.json', {'success': any(r['success'] for r in records), 'attempts': records})


def report(root):
    plan = read_json(root / 'preparation.json')
    rows, summaries = [], {}
    for case in plan['cases']:
        row = {'id': case['id'], 'origin_kind': case['origin_kind']}
        for arm in ARMS:
            path = root / arm / case['id'] / 'task.json'
            row[arm] = read_json(path) if path.exists() else None
        rows.append(row)
    for arm in ARMS:
        done = [r[arm] for r in rows if r[arm]]
        records = [read_json(p) for p in (root / arm).glob('*/attempt_*/result.json')]
        summaries[arm] = {'completed': len(done), 'through_proposal_2': sum(any(a['success'] and a['attempt'] == 2 for a in t['attempts']) for t in done),
            'through_proposal_3': sum(t['success'] for t in done),
            'outcomes': dict(Counter(r['category'] for r in records)),
            'resource_stops': dict(Counter(r['resource_stop_reason'] for r in records if r['category'] == 'resource_stop')),
            'reported_output_tokens': sum(r.get('output_tokens') or 0 for r in records),
            'calls_with_unknown_output_usage': sum(r.get('output_tokens') is None for r in records),
            'proposals_with_X': sum(bool(r.get('Scope_X_bundles')) for r in records),
            'proposals_with_Y': sum(bool(r.get('Scope_Y_bundles')) for r in records),
            'inference_seconds': sum(r['seconds'] for r in records)}
    paired = [r for r in rows if r['C'] and r['G']]
    common_checks = []
    for case in plan['cases']:
        paths = [root / arm / case['id'] / 'attempt_02/request.json' for arm in ARMS]
        if all(p.exists() for p in paths):
            a, b = [read_json(p) for p in paths]
            if any(a[k] != b[k] for k in ('candidate_sha256', 'initial_candidate_sha256', 'common_sha256')):
                raise ValueError('Initial arms diverged before first repair: ' + case['id'])
            common_checks.append(case['id'])
    data = {'selected': len(rows), 'complete': len(paired) == len(rows), 'summaries': summaries, 'rows': rows,
        'initial_collection_coverage': read_json(root / 'coverage.json') if (root / 'coverage.json').exists() else {},
        'initial_pair_checks': common_checks,
        'C_only': [r['id'] for r in paired if r['C']['success'] and not r['G']['success']],
        'G_only': [r['id'] for r in paired if r['G']['success'] and not r['C']['success']],
        'selection_bias': 'union of prior failures, not representative of all VerusBench'}
    write_json(root / 'comparison.json', data)
    lines = ['# Claude VerusBench resistant30: common versus common + SMT Scope', '',
        '| Arm | Completed | Through proposal 2 | Through proposal 3 |', '|---|---|---|---|']
    for arm, value in summaries.items():
        lines.append(f"| {arm} | {value['completed']}/30 | {value['through_proposal_2']} | {value['through_proposal_3']} |")
    lines += ['', 'C = base24k + complement16k. G = identical common package + Scope X16k/Y8k.',
              'Two NEW repair proposals per arm; numbered 2 and 3. No new initial generation.',
              f"Complete: {data['complete']}", f"C only: {data['C_only']}", f"G only: {data['G_only']}"]
    write_text(root / 'comparison.md', '\n'.join(lines) + '\n')
    print('\n'.join(lines))


def selftest(root):
    exporter = exporter_path()
    folder = root / 'native-selftest'
    folder.mkdir(parents=True, exist_ok=True)
    query = folder / 'query.smt2'
    write_text(query, '(declare-fun f (Int) Int)\n(assert (forall ((x Int)) (! (> (f x) 0) :pattern ((f x)) :qid scope_control)))\n(assert (< (f 0) 0))\n(check-sat)\n')
    worker = execute([sys.executable, '-m', 'claude_scope', 'worker-scope', '--query', str(query.resolve()), '--output', str(folder.resolve())], 20)
    write_json(folder / 'worker-process.json', worker)
    if worker['returncode'] or worker['timed_out']:
        raise RuntimeError('Native trace self-test failed')
    call = execute([str(exporter), str(folder / 'trace.log'), str(folder / 'export.json')], 90)
    write_json(folder / 'export-process.json', call)
    if call['returncode'] or call['timed_out']:
        raise RuntimeError('Real SMT Scope exporter self-test failed')
    data = read_json(folder / 'export.json')
    if not data['quantifiers'] or not data['instances']:
        raise RuntimeError('Native exporter returned no quantified evidence')
    print('Real SMT Scope trace/export self-test passed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'run', 'report', 'release-quota', 'selftest', 'worker-base', 'worker-scope', 'worker-export'))
    parser.add_argument('--study', type=Path, default=DEFAULT)
    parser.add_argument('--overview', type=Path, default=OVERVIEW)
    parser.add_argument('--task', help='Prepare/run one selected task')
    parser.add_argument('--max-tasks', type=int, help='Stop after this many incomplete paired tasks')
    parser.add_argument('--query', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--without-behaviours', action='store_true')
    args = parser.parse_args()
    if args.command.startswith('worker-'):
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (4 * 1024**3, 4 * 1024**3))
        resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024**2, 64 * 1024**2))
        if args.command == 'worker-export':
            exporter = exporter_path()
            command = [str(exporter), str(args.query), str(args.output)]
            if args.without_behaviours:
                command.append('--without-behaviours')
            os.execv(str(exporter), command)
        z3_identity()
        if args.command == 'worker-base':
            from repair_study.worker import worker
            context = read_json(args.output.parent.parent / 'source-context.json')
            sys.exit(worker(args.query, context, args.output, max_instances_per_group=5, collect_inventory=True))
        from scope_study.collect import native_worker
        native_worker(args.query, args.output)
        return
    root = args.study.resolve()
    if args.max_tasks is not None and args.max_tasks < 1:
        parser.error('--max-tasks must be positive')
    with run_lock(root):
        if args.command == 'selftest':
            selftest(root)
            return
        if args.command == 'prepare':
            prepare(root, args.overview, args.task)
            return
        if args.command == 'report':
            report(root)
            return
        native = native_tools()
        manifest = validate(root, native)
        if args.task and args.task not in {c['id'] for c in manifest['cases']}:
            raise ValueError('Task is outside frozen selection')
        cfg = manifest['config']
        runtime = local_runtime()
        if (root / 'runtime.json').exists() and read_json(root / 'runtime.json') != runtime:
            raise ValueError('CLI/Python/runtime changed since first inference')
        if args.command == 'release-quota':
            folders = []
            for arm in ARMS:
                for folder in (root / arm).glob('*/attempt_*'):
                    if (folder / 'claude-call.json').exists() and not (folder / 'response.json').exists() and not (folder / 'result.json').exists():
                        validate_quota_failure(folder)
                        folders.append(folder)
            for folder in folders:
                print('Archived quota rejection:', archive(root, folder))
            return
        coverage = read_json(root / 'coverage.json')
        if not any(c['X_bundles'] or c['Y_bundles'] for c in coverage.values()):
            raise ValueError('No Scope evidence on any initial input; inspect local collection before inference')
        write_json(root / 'runtime.json', runtime)
        inference = BoundedClaude(load_tokenizer({'provider': 'claude_code'}), {
            'version': 'claude-scope-v1', 'output_tokens_per_request': cfg['max_tokens'],
            'seconds_per_proposal': cfg['claude_timeout'], 'stop_on_automatic_user_message': True,
            'budget_exhaustion_consumes_proposal': True})
        verifier = ObligationVerifier(native['verus']['path'], native['z3']['path'], cfg['verification_timeout'])
        guard = IntegrityValidator(native['lynette']['path'])
        processed = 0
        try:
            for index, case in enumerate(manifest['cases']):
                if args.task and case['id'] != args.task:
                    continue
                if all((root / arm / case['id'] / 'task.json').exists() for arm in ARMS):
                    continue
                if args.max_tasks is not None and processed >= args.max_tasks:
                    break
                processed += 1
                for arm in ARMS if index % 2 == 0 else ARMS[::-1]:
                    run_arm(root, case, arm, cfg, inference, verifier, guard, native['scope_exporter']['path'])
                report(root)
        finally:
            report(root)


if __name__ == '__main__':
    main()
