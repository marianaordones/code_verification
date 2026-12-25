"""Clone frozen inputs; oversized internals are fitted at inference time."""
import copy
from pathlib import Path
import shutil

from baseline.storage import digest, read_json, write_json
from .transforms import ARMS


def adapt(args):
    from .study import implementation, validate
    source=args.reuse_inputs.resolve()
    source_inputs=source/'inputs'
    destination=args.output.resolve();target=destination/'inputs'
    if source==destination or destination.is_relative_to(source) or source.is_relative_to(destination):
        raise ValueError('Source and destination must be separate study directories')
    plan=validate(source_inputs,code=False)
    current=implementation()
    changed=[name for name,sha in plan['implementation'].items() if current.get(name)!=sha]
    # This migration changes only the CLI/memory configuration. Never silently
    # approve drift in the editor, prompts, packet construction or verifier.
    approved={'packet_components/study.py','packet_components/runner.py','packet_components/adapt.py'}
    if any(name not in approved for name in changed):
        raise ValueError('Unrelated implementation drift; cannot certify reuse: '+', '.join(changed))
    for arm in ARMS:
        if any((source/arm).glob('*/attempt_*/request.json')):
            raise ValueError('Source already contains model requests. This migration is for the failed-before-inference study; preserve completed runs separately.')
    config=copy.deepcopy(plan['config'])
    if args.context>config['max_model_len']:
        raise ValueError('Memory adaptation cannot extend the original context')
    if not .80<=args.gpu_memory_utilization<=.97:
        raise ValueError('Use GPU utilization 0.80–0.97')
    rows=[read_json(source_inputs/'prepared'/f'{key}.json') for key in plan['ids']]
    over=[]
    headroom=plan.get('initial_history_headroom',4096)
    for row in rows:
        for arm,n in row['initial_input_tokens'].items():
            required=n+config['max_tokens']+headroom
            if required>args.context:over.append({'id':row['id'],'arm':arm,'required':required})
    receipt={'source':str(source),'source_manifest_sha256':digest((source_inputs/'manifest.json').read_bytes()),
        'context':args.context,'gpu_memory_utilization':args.gpu_memory_utilization,
        'original_rope_scaling_preserved':config.get('rope_scaling'),
        'old_feedback_fitting_context_preserved':plan['old_config']['max_model_len'],
        'initial_packets_unchanged':True,'prompts_may_be_trimmed':True,
        'potential_overflow_with_initial_history_headroom':over,'approved_runtime_drift':changed}
    marker=destination/'memory-adaptation.json'
    if marker.exists():
        if read_json(marker)!=receipt:raise ValueError('Existing adaptation differs; choose another output')
        if (target/'manifest.json').exists() and read_json(target/'manifest.json').get('memory_adaptation')==receipt:
            validate(target);print('Reusing complete memory adaptation',flush=True);return
    elif destination.exists() and any(destination.iterdir()):
        raise ValueError('Destination is not empty; choose a new output')
    destination.mkdir(parents=True,exist_ok=True);write_json(marker,receipt)
    # Only immutable inputs are copied. Failed engine identities and result files
    # are intentionally excluded. Packets/cases retain their byte-for-byte hashes.
    shutil.copytree(source_inputs,target,dirs_exist_ok=True)
    config.update(max_model_len=args.context,gpu_memory_utilization=args.gpu_memory_utilization,
                  max_num_seqs=1,context_overflow_policy='trim_internals_then_skip_unserviceable_task')
    new={**plan,'config':config,'implementation':current,'memory_adaptation':receipt}
    # Keep old_config's original fitting envelope so lowering engine capacity
    # cannot silently prune feedback during later repair proposals.
    identity=read_json(target/'preparation-identity.json')
    identity.update(config=config,implementation=current)
    write_json(target/'preparation-identity.json',identity)
    summary=read_json(target/'preparation-summary.json')
    summary['context']=args.context;summary['memory_adaptation']=receipt
    for arm,values in summary['arms'].items():
        values['minimum_remaining_after_output']=args.context-config['max_tokens']-values['max_input_tokens']
    write_json(target/'preparation-summary.json',summary)
    for name,sha in plan['files'].items():
        if name.startswith(('cases/','packets/','prepared/')) and digest((target/name).read_bytes())!=sha:
            raise ValueError('Input bytes changed during copy: '+name)
    new['files']={p.relative_to(target).as_posix():digest(p.read_bytes()) for p in target.rglob('*') if p.is_file() and p.name!='manifest.json'}
    write_json(target/'manifest.json',new)
    validate(target)
    print(f'Reused {len(plan["ids"])} tasks; saved packets unchanged, runtime internals trimming enabled. Context={args.context}; output={config["max_tokens"]}; GPU utilization={args.gpu_memory_utilization}. YaRN unchanged. Potential headroom overflows: {len(over)}.',flush=True)
