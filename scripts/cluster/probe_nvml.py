"""Read-only NVML loader diagnostics; no packages, driver changes or model loads."""
import argparse
import ctypes
import glob
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


def command(args, env=None, timeout=12):
    try:
        value = subprocess.run(args, env=env, capture_output=True, text=True,
                               errors='replace', timeout=timeout)
        return {'command': args, 'exit': value.returncode, 'stdout': value.stdout, 'stderr': value.stderr}
    except (OSError, subprocess.TimeoutExpired) as error:
        return {'command': args, 'exit': None, 'error': str(error)}


def clean_environment(env):
    return {k: v for k, v in env.items() if k not in ('LD_LIBRARY_PATH', 'LD_PRELOAD', 'LD_AUDIT')}


def library_probe(name):
    result = {'requested_library': name}
    try:
        lib = ctypes.CDLL(name)
        maps = Path('/proc/self/maps')
        result['loaded_library_paths'] = sorted({line.split()[-1] for line in maps.read_text().splitlines()
                                                if 'libnvidia-ml.so' in line}) if maps.exists() else []
        init = getattr(lib, 'nvmlInit_v2', None) or lib.nvmlInit
        init.restype = ctypes.c_int
        code = init()
        result['init_returncode'] = code
        lib.nvmlErrorString.argtypes = [ctypes.c_int]
        lib.nvmlErrorString.restype = ctypes.c_char_p
        result['init_message'] = lib.nvmlErrorString(code).decode(errors='replace')
        if code == 0:
            buffer = ctypes.create_string_buffer(128)
            lib.nvmlSystemGetDriverVersion.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            result['driver_query_returncode'] = lib.nvmlSystemGetDriverVersion(buffer, len(buffer))
            result['reported_driver_version'] = buffer.value.decode(errors='replace')
            lib.nvmlShutdown()
    except (OSError, AttributeError) as error:
        result['error'] = str(error)
    return result


def child_probe(library, env):
    value = command([sys.executable, str(Path(__file__).resolve()), '--library-probe', library], env)
    try: value['probe'] = json.loads(value.get('stdout', ''))
    except ValueError: pass
    return value


def candidates(env, ldconfig_text):
    paths = {line.split('=>', 1)[1].strip() for line in ldconfig_text.splitlines()
             if 'libnvidia-ml.so' in line and '=>' in line}
    directories = ['/usr/lib/x86_64-linux-gnu', '/lib/x86_64-linux-gnu', '/usr/lib64',
                   '/usr/local/nvidia/lib64', '/opt/anaconda3/lib']
    directories += [d for d in env.get('LD_LIBRARY_PATH', '').split(':') if d]
    if env.get('CONDA_PREFIX'): directories.append(env['CONDA_PREFIX'] + '/lib')
    directories += glob.glob('/usr/lib/nvidia-*')
    for directory in directories:
        paths.update(glob.glob(str(Path(directory) / 'libnvidia-ml.so*')))
    # Stubs are for linking, not a usable driver implementation. Never test them.
    resolved = set()
    for name in paths:
        try:
            path = Path(name).resolve()
            if path.is_file() and 'stubs' not in path.parts: resolved.add(str(path))
        except OSError:
            continue
    return sorted(resolved)[:16]


def inspect(output, scan=False):
    env = dict(os.environ)
    kernel_path = Path('/proc/driver/nvidia/version')
    try: kernel = kernel_path.read_text() if kernel_path.exists() else 'not available'
    except OSError as error: kernel = str(error)
    versions = re.findall(r'\b\d{3}\.\d{2,3}(?:\.\d{1,3})?\b', kernel)
    ldconfig = shutil.which('ldconfig') or ('/sbin/ldconfig' if Path('/sbin/ldconfig').exists() else None)
    cache = command([ldconfig, '-p']) if ldconfig else {'stdout': '', 'error': 'ldconfig unavailable'}
    result = {'hostname': os.uname().nodename, 'job_id': env.get('SLURM_JOB_ID'),
              'python': sys.executable, 'kernel_driver_text': kernel,
              'kernel_version_candidates': versions,
              'environment': {k: env.get(k) for k in ('PATH', 'LD_LIBRARY_PATH', 'LD_PRELOAD', 'LD_AUDIT', 'CONDA_PREFIX', 'CUDA_VISIBLE_DEVICES')},
              'nvml_ldconfig_entries': [line for line in cache.get('stdout', '').splitlines() if 'libnvidia-ml' in line],
              'modes': {}, 'candidate_probes': []}
    normal_binary = shutil.which('nvidia-smi')
    system_binary = '/usr/bin/nvidia-smi' if Path('/usr/bin/nvidia-smi').exists() else normal_binary
    for mode, selected_env in [('inherited', env), ('without_ld_overrides', clean_environment(env))]:
        result['modes'][mode] = {
            'normal_binary': command([normal_binary], selected_env) if normal_binary else {'error': 'nvidia-smi not found'},
            'system_binary': command([system_binary], selected_env) if system_binary else {'error': 'system nvidia-smi not found'},
            'nvml': child_probe('libnvidia-ml.so.1', selected_env)}
        if scan and system_binary:
            debug_env = {**selected_env, 'LD_DEBUG': 'libs'}
            loader = command([system_binary], debug_env)
            result['modes'][mode]['system_binary_nvml_loader_lines'] = [
                line for line in loader.get('stderr', '').splitlines() if 'libnvidia-ml' in line]
    if scan:
        for path in candidates(env, cache.get('stdout', '')):
            result['candidate_probes'].append(child_probe(path, clean_environment(env)))
    result['working_candidate_paths'] = [v['probe']['requested_library'] for v in result['candidate_probes']
                                         if v.get('probe', {}).get('init_returncode') == 0]
    result['scope'] = 'NVML-only diagnostics; successful NVML does not replace CUDA/vLLM preflight'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print('NVML report:', output, flush=True)
    print('Kernel versions:', versions, flush=True)
    for mode, info in result['modes'].items():
        p = info['nvml'].get('probe', {})
        print(mode, 'nvidia-smi exit=', info['system_binary'].get('exit'),
              'NVML=', p.get('init_returncode'), p.get('init_message'),
              'loaded=', p.get('loaded_library_paths'), flush=True)
    print('Working exact-library candidates:', result['working_candidate_paths'], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library-probe')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--scan', action='store_true')
    args = parser.parse_args()
    if args.library_probe: print(json.dumps(library_probe(args.library_probe))); return
    if not args.output: parser.error('--output required')
    inspect(args.output, args.scan)


if __name__ == '__main__': main()
