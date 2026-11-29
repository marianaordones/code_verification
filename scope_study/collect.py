"""Separate instrumented replays. Never attribute Scope events to original Verus search."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from baseline.storage import read_json, write_json, digest
from baseline.verifier import execute
from diagnostics.z3_internals import api_env
from .packets import blocks


def native_worker(query, output):
    # Runs only in a bounded subprocess with the isolated z3-solver environment.
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (4 * 1024**3, 4 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024**2, 64 * 1024**2))
    import z3
    from diagnostics.z3_advanced_pilot import query_prefix
    output.mkdir(parents=True, exist_ok=True)
    z3.set_param('proof', True)
    z3.set_param('trace', True)
    z3.set_param('trace_file_name', str((output / 'trace.log').resolve()))
    ctx = z3.Context(proof=True)
    solver = z3.Solver(ctx=ctx)
    solver.from_string(query_prefix(query))
    solver.set(timeout=5000)
    started = time.perf_counter()
    outcome = str(solver.check())
    elapsed = time.perf_counter() - started
    z3.set_param('trace', False)
    write_json(output / 'replay.json', {'result': outcome, 'seconds': elapsed,
        'reason_unknown': solver.reason_unknown() if outcome == 'unknown' else None,
        'query_sha256': digest(query.read_bytes()), 'proof_enabled': True,
        'z3_version': z3.get_version_string(), 'timeout_ms': 5000})


def collect(folder, tokenizer, config):
    output = folder / 'scope'
    output.mkdir(parents=True, exist_ok=True)
    if (output / 'packet.json').exists():
        return read_json(output / 'packet.json')
    index = read_json(folder / 'solver/report.json')
    exports, statuses = [], []
    exporter = os.environ.get('SMT_SCOPE_EXPORTER')
    if not exporter or not Path(exporter).is_file():
        raise RuntimeError('SMT_SCOPE_EXPORTER missing; run the supplied setup job')
    for query in [q for q in index['queries'] if q['result'] in ('sat', 'unknown')][:3]:
        root = output / query['id']
        source = (folder / 'solver' / query['file']).resolve()
        if not source.is_relative_to((folder / 'solver').resolve()):
            raise ValueError('Unsafe query path')
        root.mkdir(parents=True, exist_ok=True)
        status = {'query': query['id'], 'original_result': query['result'],
            'query_sha256': digest(source.read_bytes()), 'scope': 'separate proof-enabled diagnostic replay'}
        if not (root / 'replay-process.json').exists():
            call = execute([sys.executable, '-m', 'scope_study', 'native-worker',
                '--query', str(source), '--output', str(root.resolve())], 20, env=api_env())
            write_json(root / 'replay-process.json', call)
        call = read_json(root / 'replay-process.json')
        if call['returncode'] != 0 or call['timed_out'] or not (root / 'replay.json').exists():
            status['status'] = 'replay_failed_or_resource_limit'
        else:
            replay = read_json(root / 'replay.json')
            status['replay'] = replay
            if replay['result'] != query['result']:
                status['status'] = 'discordant_result_withheld'
            else:
                if not (root / 'export-process.json').exists():
                    write_json(root / 'export-process.json', execute([exporter, str(root / 'trace.log'),
                        str(root / 'export.json')], 90))
                parsed = read_json(root / 'export-process.json')
                if parsed['returncode'] != 0 or parsed['timed_out'] or not (root / 'export.json').exists():
                    status['status'] = 'parser_failed_or_timeout'
                else:
                    data = read_json(root / 'export.json')
                    status.update(status='available', parser_errors=data['parser_errors'])
                    exports.append({'query': status, 'data': data})
        statuses.append(status)
    result = blocks(exports, tokenizer, config)
    result['availability']['collection'] = statuses
    write_json(output / 'packet.json', result)
    return result
