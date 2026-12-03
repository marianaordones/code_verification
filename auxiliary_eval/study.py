"""Evaluate auxiliary-SFT adapters on frozen failures; no auxiliary target generation."""
import argparse
import json
from pathlib import Path, PurePosixPath
from baseline.integrity import tokens
from baseline.storage import read_json, write_json, write_text
from localized_sft import evaluate as plain
from localized_sft.convert import sha
from localized_sft.editor import FORMAT, regions, EditError, _object
from sft_local_eval.__main__ import frozen_source
from sft_eval.__main__ import CONFIG, tool_hashes
from sft_eval.inference import adapter_identity
from localized_sft.prompt import ROOT
from solver_needs_study.data import upstream
from nla_multiedit import evaluate as extended
from nla_multiedit import actions


def implementation():
    files = [*Path(__file__).parent.glob('*.py'), ROOT / 'nla_multiedit/evaluate.py', ROOT / 'nla_multiedit/actions.py']
    return {**plain.implementation(), **{p.relative_to(ROOT).as_posix(): sha(p) for p in files}}


def check_training_contract(training):
    # Auxiliary-export implementation hashes include data builders, not the runtime editor contract.
    contract = training.get('source_contract_implementation', training.get('implementation', {}))
    if not contract: raise ValueError('Training data lack an editor implementation contract')
    for name, expected in contract.items():
        relative = PurePosixPath(name.replace('\\', '/'))
        if relative.is_absolute() or '..' in relative.parts or any(':' in p for p in relative.parts):
            raise ValueError('Unsafe training contract path: ' + name)
        path = ROOT.joinpath(*relative.parts)
        from baseline.storage import digest
        normalized = digest(path.read_bytes().replace(b'\r\n', b'\n'))
        if sha(path) == expected or normalized == expected: continue
        canonical = training.get('source_contract_implementation_lf_sha256', {}).get(name)
        if canonical:
            from baseline.storage import digest
            if digest(path.read_bytes().replace(b'\r\n', b'\n')) == canonical: continue
        raise ValueError('Training/editor contract drift: ' + name)


def validate(root):
    plan = read_json(root / 'manifest.json')
    if plan['implementation'] != implementation() or plan['tools'] != tool_hashes():
        raise ValueError('Code/prompts/tools changed; use another output directory')
    if plan['adapter_identity'] != adapter_identity(plan['adapter']): raise ValueError('Adapter changed')
    for name, expected in plan['frozen_files'].items():
        if sha(root / name) != expected: raise ValueError('Frozen source changed: ' + name)
    return plan


ORIGINAL_APPLY = actions.apply_action
ORIGINAL_MESSAGES = actions.messages
OPTIONAL_GUIDE = actions.GUIDE.replace(
    'return exactly one JSON object with exactly three fields:',
    'you may return your trained edits-only JSON {"edits": [...]} or explicitly select settings with:')
OPTIONAL_GUIDE += '\nIf nla/law are omitted together, preserve current_settings. Do not emit auxiliary matching/instantiation exercises; repair the program.'


def apply_action(code, text, offered, current, catalogue):
    cleaned = text.strip()
    if cleaned.startswith('```'):
        lines = cleaned.splitlines()
        if len(lines) >= 3 and lines[0] in ('```', '```json') and lines[-1] == '```':
            cleaned = '\n'.join(lines[1:-1])
    try:
        value = json.loads(cleaned, object_pairs_hook=_object)
    except (ValueError, TypeError):
        return ORIGINAL_APPLY(code, text, offered, current, catalogue)
    if isinstance(value, dict) and set(value) == {'edits'}:
        value.update(current)
        text = json.dumps(value, ensure_ascii=False)
    return ORIGINAL_APPLY(code, text, offered, current, catalogue)


def extended_messages(*args, **kwargs):
    result = ORIGINAL_MESSAGES(*args, **kwargs)
    result[0]['content'] = result[0]['content'].replace(actions.GUIDE, OPTIONAL_GUIDE)
    return result


def prepare(args):
    root, source = args.output.resolve(), args.source.resolve()
    if root == source or root in source.parents or source in root.parents:
        raise ValueError('Use separate study directories')
    if (root / 'manifest.json').exists():
        saved = validate(root)
        if saved['source'] != str(source) or saved['adapter'] != str(args.adapter.resolve()):
            raise ValueError('Preparation arguments changed')
        return
    if root.exists() and any(p.name != '.lock' for p in root.iterdir()):
        raise ValueError('Incomplete output directory; preserve it and choose a new directory')
    previous = read_json(source / 'manifest.json')
    for name, expected in previous.get('files', previous.get('frozen_files', {})).items():
        if sha(source / name) != expected:
            raise ValueError('Source input differs from its saved manifest: ' + name)
    identity = adapter_identity(args.adapter)
    training = identity['provenance']['dataset_manifest']
    if training.get('response_format') != FORMAT:
        raise ValueError('Adapter was not trained with this multi-edit format')
    check_training_contract(training)
    if tool_hashes() != previous['tools']:
        raise ValueError('Use the same verifier/tool versions as the frozen source')
    plan = {'benchmark': args.benchmark, 'adapter': str(args.adapter.resolve()),
        'adapter_identity': identity, 'source': str(source), 'source_manifest_sha256': sha(source / 'manifest.json'),
        'implementation': implementation(), 'tools': tool_hashes(), 'config': dict(CONFIG), 'tasks': [],
        'response_format': FORMAT, 'proposals': 3,
        'scope': 'REPAIR ONLY: three multi-edit proposals on frozen failures from a previous model. '
                 'Prior successes/rejections excluded, not credited to this adapter. '
                 'Auxiliary-SFT adapter; edits-only actions remain supported. Solver Needs also permits explicit NLA/catalogue settings.'}
    if previous['benchmark'] != args.benchmark:
        raise ValueError('Source benchmark mismatch')
    for item in previous['tasks']:
        key = item['id']
        source_folder = source / 'inputs' / key
        if 'status' in item:  # Previously prepared localized study.
            status = item['status']
        elif args.benchmark == 'verusbench':
            source_folder = source / 'shared' / key / 'proposal_01'
            result = read_json(source_folder / 'result.json')
            status = 'initial_success' if result['success'] else 'eligible' if result['accepted'] else 'initial_rejected'
        else:
            status = 'initial_success' if read_json(source_folder / 'verification.json')['success'] else 'eligible'
        dest = root / 'inputs' / key
        frozen_source(source_folder, dest)
        code = (dest / 'candidate.rs').read_text(encoding='utf-8')
        original_path = source / 'inputs' / key / ('original.rs' if 'status' in item else 'candidate.rs')
        original = original_path.read_text(encoding='utf-8')
        write_text(dest / 'original.rs', original)
        # Old editor limitations are retried under the new editor, without restoring rejected programs.
        if status == 'editor_unavailable':
            status = 'eligible'
        if (dest / 'verification.json').exists() and read_json(dest / 'verification.json')['success']:
            status = 'initial_success'
        if status == 'eligible':
            if not (dest / 'verification.json').exists():
                raise ValueError('Eligible source lacks verification evidence: ' + key)
            try:
                offered = regions(code)
                status = 'eligible' if offered else 'editor_unavailable'
                write_json(dest / 'editor-audit.json', {'status': status, 'sites': offered})
            except ValueError as error:
                status = 'editor_unparseable'
                write_json(dest / 'editor-audit.json', {'status': status, 'reason': str(error)})
        plan['tasks'].append({'id': key, 'category': item['category'], 'status': status, 'seed_index': len(plan['tasks'])})
        print('Prepared', key, status, flush=True)
    expected = 462 if args.benchmark == 'solver-needs' else 150
    if len(plan['tasks']) != expected or len({t['id'] for t in plan['tasks']}) != expected:
        raise ValueError('Expected all selected benchmark tasks: ' + str(expected))
    if args.benchmark == 'solver-needs':
        _, laws = upstream()
        write_json(root / 'catalogue.json', laws.LAWS)
    plan['frozen_files'] = {str(p.relative_to(root)): sha(p) for p in (root / 'inputs').rglob('*') if p.is_file()}
    if args.benchmark == 'solver-needs':
        plan['frozen_files']['catalogue.json'] = sha(root / 'catalogue.json')
    write_json(root / 'manifest.json', plan)


def run(root):
    plan = validate(root)
    # Reuse the existing verified loops; bind this experiment's identity and optional action schema.
    if plan['benchmark'] == 'solver-needs':
        bindings = {'validate': validate, 'extended_messages': extended_messages,
                    'apply_action': apply_action, 'report': plain.report}
        module = extended
    else:
        bindings, module = {'validate': validate}, plain
    previous = {name: getattr(module, name) for name in bindings}
    try:
        for name, value in bindings.items(): setattr(module, name, value)
        module.run(root)
    finally:
        for name, value in previous.items(): setattr(module, name, value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'run', 'report'])
    parser.add_argument('--benchmark', choices=['solver-needs', 'verusbench'])
    parser.add_argument('--source', type=Path)
    parser.add_argument('--adapter', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = args.output.resolve()
    if args.command == 'report': plain.report(root); return
    if args.command == 'prepare' and any(x is None for x in (args.source, args.adapter, args.benchmark)):
        parser.error('prepare requires --source, --adapter, --benchmark')
    import fcntl
    root.mkdir(parents=True, exist_ok=True)
    with (root / '.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.command == 'prepare': prepare(args)
        else: run(root)


if __name__ == '__main__': main()
