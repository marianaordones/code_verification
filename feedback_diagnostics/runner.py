"""Same slot/catalogue/NLA runner as the completed scope ablation, with new feedback hooks."""
from pathlib import Path
import os
import time
from baseline.storage import read_json, write_json, write_text, digest
from baseline.integrity import tokens
from solver_needs_study.actions import EMPTY, parse_response, render
from solver_needs_study.verify import StudyVerifier
from repair_study.relevance import source_context
from scope_ablation import study as scope

def run(args):
    from .study import validate, initial_packet, refreshed, messages, report
    from baseline.inference import LocalVLLM
    from solver_needs_study.download import source
    inputs=args.output/'inputs'; plan=validate(inputs); source()
    if scope.tools()!=plan['tools']: raise ValueError('Native tools differ from preparation')
    root=args.output/args.arm; root.mkdir(parents=True,exist_ok=True)
    identity={'manifest_sha256':digest((inputs/'manifest.json').read_bytes()),'arm':args.arm}
    if (root/'identity.json').exists() and read_json(root/'identity.json')!=identity:
        raise ValueError('Output identity changed')
    write_json(root/'identity.json',identity)
    pending=[k for k in plan['ids'] if not (root/k/'task.json').exists()]
    if not pending: report(args); return
    config=plan['config']; engine=LocalVLLM(config)
    checker=StudyVerifier(os.environ['VERUS_BIN'],os.environ['Z3_BIN'],config['verification_timeout'])
    for key in pending:
        case=read_json(inputs/'cases'/f'{key}.json')
        code=case['code']; verification=case['verification']; action=dict(EMPTY); history=[]; attempts=[]
        for n in range(1,4):
            folder=root/key/f'attempt_{n:02d}'
            if (folder/'result.json').exists(): result=read_json(folder/'result.json')
            else:
                started=time.perf_counter()
                context=case['initial_context'] if n==1 else source_context(code,verification)
                if n==1:
                    packet=initial_packet(inputs,key,args.arm)
                    audit=read_json(inputs/'prepared'/f'{key}.json').get('D_selection',{}) if args.arm.startswith('D_') else {'policy':'frozen old initial packet' if packet else 'no initial internals'}
                else:
                    packet,audit=refreshed(root/key/f'attempt_{n-1:02d}',case,code,verification,action,history,context,engine.tokenizer,plan,args.arm)
                prompt=messages(case,code,verification,action,history,context,packet,args.arm)
                request={'messages':prompt,'seed':config['seed']+n,'input_tokens':scope.count(engine.tokenizer,prompt),
                         'arm':args.arm,'candidate_sha256':digest(code.encode())}
                if request['input_tokens']+config['max_tokens']>config['max_model_len']:
                    raise ValueError('Context invariant violated; candidate was not truncated')
                if (folder/'request.json').exists() and read_json(folder/'request.json')!=request:
                    raise ValueError('Saved request differs: '+str(folder))
                write_json(folder/'request.json',request)
                write_json(folder/'exposure.json',{'packet':packet,'selection':audit})
                refresh=time.perf_counter()-started
                if not (folder/'response.json').exists():
                    write_json(folder/'response.json',engine.generate(prompt,config,request['seed']))
                response=read_json(folder/'response.json'); rejection=None; proposed=action; candidate=code
                try:
                    proposed=parse_response(response['text']); candidate=render(case['task'],proposed)
                    if tokens(candidate)==tokens(code) and proposed['nla']==action['nla']:
                        raise ValueError('No effective proof/solver-setting change')
                except (ValueError,TypeError,KeyError) as error:
                    rejection=str(error); proposed=action; candidate=code
                write_text(folder/'candidate.rs',candidate); write_json(folder/'action.json',proposed)
                # Even rejected/no-op proposals use the same verifier as the
                # historical protocol; no special success shortcut is applied.
                checked=checker.verify(folder/'candidate.rs',nla=proposed['nla'],capture=True)
                if checked['error_type']=='verifier_error': raise RuntimeError('Verifier infrastructure error')
                write_json(folder/'verification.json',checked)
                result={'attempt':n,'success':bool(checked['success'] and rejection is None),
                    'error_type':checked['error_type'],'edit_error':rejection,
                    'unchanged':tokens(candidate)==tokens(code) and proposed['nla']==action['nla'],
                    'nla_enabled':proposed['nla'],'law':proposed['law'],'feedback_seconds':refresh,
                    'verification_seconds':checked['seconds'],
                    **{k:response[k] for k in ('input_tokens','output_tokens','inference_seconds','truncated')}}
                write_json(folder/'result.json',result)
            attempts.append(result)
            if result['success']: break
            code=(folder/'candidate.rs').read_text(encoding='utf-8')
            action=read_json(folder/'action.json'); verification=read_json(folder/'verification.json')
            history.append({'attempt':n,'action':action,'error_type':result['error_type'],
                            'edit_error':result['edit_error'],'unchanged':result['unchanged']})
        write_json(root/key/'task.json',{'id':key,'success':any(a['success'] for a in attempts),'attempts':attempts})
        print(args.arm,key,'solved' if any(a['success'] for a in attempts) else 'failed',flush=True)
        report(args)

