"""Capture evidence once, reuse it across the first prompt of all feedback arms."""
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from baseline.storage import digest, read_json, write_json, write_text
from baseline.internals import STATISTICS
from diagnostics.z3_internals import api_env
from repair_study.relevance import rank, qids
from .formulas import canonical
from scope_ablation.selection import fragment, INSTANCE_FIELDS


def process(command, timeout, env=None, cwd=None, cap=False):
    def limits():
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (3*1024**3, 3*1024**3))
        resource.setrlimit(resource.RLIMIT_FSIZE, (128*1024**2, 128*1024**2))
    started = time.perf_counter()
    try:
        p = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, timeout=timeout, env=env, cwd=cwd,
            preexec_fn=limits if cap and os.name=='posix' else None)
        return {'command':command, 'returncode':p.returncode,'stdout':p.stdout[-16000:],
                'stderr':p.stderr[-16000:],'timed_out':False,'seconds':time.perf_counter()-started}
    except subprocess.TimeoutExpired:
        return {'command':command,'returncode':None,'timed_out':True,'seconds':time.perf_counter()-started}


def key(formula):
    try: return canonical(formula)
    except (ValueError, RecursionError, TypeError): return None


def collect(folder, context, tokenizer, config):
    cache = folder/'diagnostic-scope-evidence.json'
    if cache.exists(): return read_json(cache)
    started = time.perf_counter()
    value = {'scope': 'diagnostic replays, not original Verus search; metrics from trace replay; '
              'instances and input inventory from callback replay; both outcome-concordant',
             'queries':[], 'problem_behaviours':[], 'groups':[], 'unobserved':[], 'audit':{'queries':[]}}
    report_path = folder/'solver/report.json'
    if not report_path.exists():
        value['audit']['unavailable_reason']='no_capture_report'
        write_json(cache,value); return value
    report = read_json(report_path)
    value['audit']['capture_errors'] = report.get('capture_errors', [])
    failed = [q for q in report['queries'] if q['result'] in ('sat','unknown')][:config['max_queries']]
    write_json(folder/'source-context.json', context)
    for query in failed:
        dest = folder/'scope-collection'/query['id']; dest.mkdir(parents=True,exist_ok=True)
        source = (folder/'solver'/query['file']).resolve()
        api = dest/'api'
        if not (api/'process.json').exists():
            cmd = [sys.executable,'-m','scope_ablation.worker','--query',str(source),
                '--output',str(api.resolve()),'--context',str((folder/'source-context.json').resolve())]
            write_json(api/'process.json',process(cmd,25,env=api_env(),cap=True))
        api_call=read_json(api/'process.json')
        audit={'id':query['id'],'api_process':api_call}
        value['audit']['queries'].append(audit)
        if api_call['returncode'] != 0 or api_call['timed_out'] or not (api/'report.json').exists(): continue
        api_report=read_json(api/'report.json')
        if api_report.get('result') != query['result']:
            audit['omission']='callback_replay_disagrees'; continue
        trace_metrics = dest/'metrics.json'
        if not (dest/'trace-process.json').exists():
            with tempfile.TemporaryDirectory(prefix='scope-feedback-',dir=os.environ.get('NATIVE_WORKSPACE')) as work:
                work=Path(work); trace=work/'trace.log'; local=work/'query.smt2'
                shutil.copyfile(source,local)
                call=process([os.environ['Z3_BIN'],'timeout=5000','proof=true','trace=true',
                    'trace-file-name='+str(trace),str(local)],12,cwd=work,cap=True)
                write_json(dest/'trace-process.json',call)
                result=next((s for s in call.get('stdout','').splitlines() if s in ('sat','unsat','unknown')),None)
                if call['returncode']==0 and not call['timed_out'] and result==query['result'] and trace.exists():
                    exported=process([os.environ['SMT_SCOPE_METRICS_EXPORTER'],str(trace),str(trace_metrics.resolve())],30,cap=True)
                    exported['trace_bytes']=trace.stat().st_size
                    write_json(dest/'export-process.json',exported)
        trace_call=read_json(dest/'trace-process.json'); audit['trace_process']=trace_call
        if not trace_metrics.exists(): audit['omission']='trace_or_export_unavailable'; continue
        export_call=read_json(dest/'export-process.json'); audit['export_process']=export_call
        if export_call['returncode']!=0 or export_call['timed_out']:
            audit['omission']='export_failed'; continue
        # The parser sometimes recovers from trace errors. Do not silently use
        # an incomplete reconstruction as complete metrics.
        if 'Error parsing line' in export_call.get('stderr',''):
            audit['omission']='scope_parser_recovered_errors'; continue
        scope=read_json(trace_metrics)
        rows=[q for q in scope['quantifiers'] if q['metrics']['observed_instantiation_events']>0
              and not q.get('formula_rendering_byte_truncated')]
        scope_index=defaultdict(list)
        for q in rows:
            fingerprint=key(q['quantifier_smt'])
            if fingerprint: scope_index[fingerprint].append(q)
        events=defaultdict(list)
        for line in (api/'instantiations.jsonl').read_text(encoding='utf-8').splitlines():
            e=json.loads(line)
            if e not in events[e['quantifier_smt']]: events[e['quantifier_smt']].append(e)
        api_index=defaultdict(list)
        for formula in events:
            fingerprint=key(formula)
            if fingerprint: api_index[fingerprint].append(formula)
        prefix=query['id']+'/'
        behaviour_map=defaultdict(list)
        for number,b in enumerate(scope['problem_behaviours']):
            item={**b,'id':prefix+'B'+str(number+1),
                  'quantifier_ids':[prefix+x for x in b['quantifier_ids']]}
            value['problem_behaviours'].append(item)
            for ident in b['quantifier_ids']:
                behaviour_map[ident].append({'key':item['id'],'kind':b['kind'],'suspicious':b['suspicious']})
        matched, ambiguous = 0, 0
        for q in rows:
            fingerprint=key(q['quantifier_smt'])
            candidates=api_index.get(fingerprint,[])
            unambiguous=len(candidates)==1 and len(scope_index.get(fingerprint,[]))==1
            formula=candidates[0] if unambiguous else q['quantifier_smt']
            saved=events[formula] if unambiguous else []
            matched += bool(saved); ambiguous += len(candidates)>0 and not unambiguous
            score,category=rank(formula,context)
            patterns=[p['multiplicativity'] for p in q['multiplicativity_by_pattern'] if p['unique_matching_inputs']>0]
            reasons=[]
            for b in behaviour_map[q['id']]:
                reason='detected_'+b['kind'].replace(' ','_')
                if reason not in reasons: reasons.append(reason)
            if score<=2: reasons.append(category)
            row={'id':prefix+q['id'],'query_id':query['id'],'qid':q.get('qid'),
                'origin':category,'selection_reasons':reasons,'quantifier_smt':formula,
                'metrics':{'observed_instantiation_events':q['metrics']['observed_instantiation_events'],
                           'average_cost':q['metrics']['average_cost'],
                           'multiplicativity':max(patterns) if patterns else None},
                '_rank':score,'_behaviours':behaviour_map[q['id']],
                '_instances':[{k:e[k] for k in INSTANCE_FIELDS} for e in saved]}
            value['groups'].append(row)
        audit.update(trace_active_formulas=len(rows),matched_callback_formulas=matched,
            ambiguous_matches=ambiguous,callback_formulas=len(events),
            callback_errors=api_report['callback_errors'],storage_omissions=api_report['storage_omissions'])
        # Mark top-ranked reasons without changing the explicit round-robin policy.
        for field in ('observed_instantiation_events','average_cost','multiplicativity'):
            ranking=sorted((g for g in value['groups'] if g['query_id']==query['id'] and g['metrics'].get(field) is not None and g['metrics'][field]>0),
                           key=lambda g:(-g['metrics'][field],g['id']))
            for g in ranking[:50]:
                g['selection_reasons'].append('high_'+('instantiation_count' if field=='observed_instantiation_events' else field))
        canonical_stats={k.replace('-',' ').replace('_',' '):v for k,v in api_report.get('statistics',{}).items()}
        value['queries'].append({'id':query['id'],'original_result':query['result'],
            'callback_replay_result':api_report['result'],'trace_replay_result':query['result'],
            'reason_unknown':api_report.get('reason_unknown'),
            'statistics':{k:canonical_stats.get(k) for k in STATISTICS},
            'scope_aggregate':scope['aggregate'], 'query_fragment':fragment(source.read_text(encoding='utf-8'),tokenizer,config['query_fragment_tokens'])})
        inv=read_json(api/'input-quantifiers.json')
        frequency=Counter(q['qid'] for q in inv['quantifiers'] if q['qid'])
        roots={m['formula_sha256']:m for m in inv['matching']}
        if not inv['ast_node_limit_hit'] and not inv['quantifiers_not_saved'] and not api_report['callback_errors']:
            for q in inv['quantifiers']:
                sha=q['formula_sha256']; qid=q['qid']
                if not qid or frequency[qid]!=1 or not q['quantifier_smt']: continue
                if api_report['instantiations_by_exact_formula'].get(sha,0) or api_report['instantiations_by_outer_qid'].get(qid,0): continue
                score,category=rank(q['quantifier_smt'],context)
                if score>2: continue
                item={**q,'query_id':query['id'],'selection_category':category,
                    'observed_exact_formula_events':0,'observed_unique_qid_events':0,
                    'observation_status':'no_event_observed',
                    'input_term_examples':[{**t,'examples_smt':t['examples_smt'][:2]} for t in roots[sha]['terms_by_same_root_symbol']]}
                item.pop('explicit_patterns_smt',None)
                value['unobserved'].append(item)
    value['unobserved'].sort(key=lambda q:(rank(q['quantifier_smt'],context)[0],q['query_id'],q['formula_sha256']))
    # Preserve the existing complement's limit of two operation-related library formulas.
    unobserved=[]; library=0
    for q in value['unobserved']:
        if q['selection_category']=='operation_related_library':
            if library>=2: continue
            library+=1
        unobserved.append(q)
    value['unobserved']=unobserved
    value['audit']['seconds']=time.perf_counter()-started
    write_json(cache,value)
    return value
