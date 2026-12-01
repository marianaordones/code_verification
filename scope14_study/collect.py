"""Collect fresh evidence only for new failed repair candidates."""
import os
from pathlib import Path
import sys
from baseline.storage import digest,read_json,write_json
from baseline.verifier import execute
from diagnostics.z3_internals import api_env
from .selection import blocks


def collect(folder,tok,config):
    output=folder/'scope';output.mkdir(parents=True,exist_ok=True)
    if (output/'packet.json').exists():return read_json(output/'packet.json')
    exporter=os.environ['SMT_SCOPE_EXPORTER']
    queries=read_json(folder/'solver/report.json')['queries']
    exports=[];statuses=[]
    for query in [q for q in queries if q['result'] in ('sat','unknown')][:config['max_queries']]:
        root=output/query['id'];root.mkdir(parents=True,exist_ok=True)
        source=(folder/'solver'/query['file']).resolve()
        if not source.is_relative_to((folder/'solver').resolve()):raise ValueError('Unsafe query path')
        status={'query':query['id'],'original_result':query['result'],'query_sha256':digest(source.read_bytes()),
            'scope':'separate proof-enabled diagnostic replay'}
        if not (root/'replay-process.json').exists():
            write_json(root/'replay-process.json',execute([sys.executable,'-m','scope_study','native-worker',
                '--query',str(source),'--output',str(root.resolve())],20,env=api_env()))
        call=read_json(root/'replay-process.json')
        if call['returncode']!=0 or call['timed_out'] or not (root/'replay.json').exists():
            status['status']='replay_failed_or_resource_limit'
        else:
            replay=read_json(root/'replay.json');status['replay']=replay
            if replay['result']!=query['result']:status['status']='discordant_result_withheld'
            else:
                if not (root/'export-process.json').exists():
                    write_json(root/'export-process.json',execute([exporter,str(root/'trace.log'),str(root/'export.json')],90))
                parsed=read_json(root/'export-process.json')
                if parsed['returncode']!=0 or parsed['timed_out'] or not (root/'export.json').exists():
                    status['status']='parser_failed_or_timeout'
                else:
                    data=read_json(root/'export.json');status.update(status='available',parser_errors=data['parser_errors'])
                    exports.append({'query':status,'data':data})
        statuses.append(status)
    result=blocks(exports,tok,config);result['availability']['collection']=statuses
    write_json(output/'packet.json',result)
    return result
