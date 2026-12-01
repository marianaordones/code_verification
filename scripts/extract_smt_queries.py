"""Lossless command extraction from saved SMT-LIB; no solver or LLM required."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from diagnostics.z3_probe import commands, head, snapshots


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def extract(text, source, output, report=None, report_file=None):
    output.mkdir(parents=True, exist_ok=True)
    (output / 'original.smt2').write_text(text, encoding='utf-8')
    catalogue, records = {}, []
    checks = list(snapshots(text))
    if not checks:
        raise ValueError(f'No check command found: {source}')
    entries = (report or {}).get('queries', [])
    matches = [q for q in entries if q.get('file') == report_file]
    # A per-query file must have exactly one check to attach its report outcome.
    for index, (prefix, check) in enumerate(checks):
        context = list(commands(prefix))
        refs = []
        for command in context:
            key = 'cmd-' + hashlib.sha256(command.encode()).hexdigest()
            catalogue[key] = {'kind': head(command), 'smt': command}
            refs.append(key)
        result = matches[0].get('result') if len(checks) == len(matches) == 1 else None
        reconstructed = '\n'.join([*context, check]) + '\n'
        # Check exact command sequence, including push/pop, declarations and options.
        assert list(commands(reconstructed)) == [*context, check]
        name = f'query-{index:04}'
        (output / f'{name}.smt2').write_text(reconstructed, encoding='utf-8')
        last_push = max((i for i, c in enumerate(context) if head(c) == 'push'), default=-1)
        local = context[last_push + 1:] if last_push >= 0 else []
        record = {'id': name, 'source': source, 'source_sha256': hashlib.sha256(text.encode()).hexdigest(),
                  'context_command_refs': refs, 'check_command': check,
                  'result': result, 'result_origin': 'saved_report' if result else 'unavailable',
                  'saved_report_entry': matches[0] if result else None,
                  'context_command_count': len(context),
                  'assert_command_count': sum(head(c) == 'assert' for c in context),
                  'scope_note': 'Ordered context history, including push/pop; not a flattened active assertion set.',
                  'interpretation_note': 'No automatic classification into hypotheses and negated goals; no formulas removed.'}
        records.append(record)
        display = [f'# {name}', '', f'Source: `{source}`', '', f'Saved result: **{result or "unavailable"}**', '',
                   f'Context: {len(context)} commands. Full query: [{name}.smt2]({name}.smt2).', '',
                   '## Commands after the last push', '',
                   'Exact excerpt for inspection; requires the preceding context. It is not a standalone query or a normalized explanation.', '',
                   '```smt2', '\n'.join(local) if local else '; No push found: inspect the full query.', check, '```', '']
        (output / f'{name}.md').write_text('\n'.join(display), encoding='utf-8')
    dump(output / 'commands.json', catalogue)
    dump(output / 'queries.json', records)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='*', type=Path)
    parser.add_argument('--zip', type=Path)
    parser.add_argument('--member', action='append', default=[])
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not args.files and not args.member:
        parser.error('Provide SMT2 files or --zip with --member')
    inputs = []
    for path in args.files:
        report_path = path.parent / 'report.json'
        report = json.loads(report_path.read_text(encoding='utf-8')) if report_path.exists() else None
        inputs.append((path.read_text(encoding='utf-8'), str(path), report, path.name))
    if args.member:
        if not args.zip:
            parser.error('--member requires --zip')
        with zipfile.ZipFile(args.zip) as archive:
            for member in args.member:
                report_name = member.rsplit('/', 1)[0] + '/report.json'
                report = json.loads(archive.read(report_name)) if report_name in archive.namelist() else None
                inputs.append((archive.read(member).decode('utf-8'), member, report, member.rsplit('/', 1)[-1]))
    for number, (text, source, report, filename) in enumerate(inputs):
        folder = args.output / f'input-{number:02}'
        records = extract(text, source, folder, report, filename)
        print(f'{folder}: {len(records)} queries; results={[r["result"] for r in records]}')


if __name__ == '__main__':
    main()
