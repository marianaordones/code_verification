#!/usr/bin/env python3
"""Check real initial packets locally; no LLM, Verus or Z3 execution."""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from feedback_diagnostics.source import Source
from feedback_diagnostics.tokenizer import Tokenizer
from feedback_diagnostics import study
from feedback_diagnostics.selection import build
from baseline.storage import write_json


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference',type=Path,default=ROOT/'download_2026-12-23_17-10-26.zip')
    p.add_argument('--old-source',type=Path,default=ROOT/'data/solver-needs-feedback-controls462')
    p.add_argument('--tokenizer',type=Path,default=ROOT/'.cluster/aux-tokenizer/tokenizer.json')
    p.add_argument('--output',type=Path,default=ROOT/'analysis/feedback-diagnostics-smoke/report.json')
    p.add_argument('--ids',nargs='+',default=['V-245','V-135','V-411'])
    a=p.parse_args();t=Tokenizer(a.tokenizer);rows=[]
    with Source(a.reference) as ref,Source(a.old_source,legacy=True) as old:
        cfg=ref.manifest['config']
        for key in a.ids:
            started=time.perf_counter();case=ref.read('cases/'+key+'.json')
            case['old_system']=old.read('cases/'+key+'.json')['system']
            packet=old.read('packets/'+key+'.json') if old.exists('packets/'+key+'.json') else None
            ev=ref.read('initial/'+key+'/scope-evidence.json');ctx=case['initial_context']
            def prompt(payload,arm):return study.messages(case,case['code'],case['verification'],study.EMPTY,[],ctx,payload,arm)
            fits=lambda payload:study.count(t,prompt(payload,study.ARMS[3]))+cfg['max_tokens']<=cfg['max_model_len']
            d,audit=build(ref,'initial/'+key,ctx,ev,fits,cfg)
            assert prompt(packet,study.ARMS[1])[1]==prompt(packet,study.ARMS[2])[1]
            lengths={}
            for arm in study.ARMS:
                payload=None if arm==study.ARMS[0] else d if arm==study.ARMS[3] else packet
                text=prompt(payload,arm);n=study.count(t,text)
                assert n==study.scope.count(t,text)
                assert n+cfg['max_tokens']<=cfg['max_model_len']
                lengths[arm]=n
            assert audit['origins']['representation']<=2 and audit['origins']['other_background']<=2
            rows.append({'id':key,'initial_tokens':lengths,'D_selection':audit,'seconds':time.perf_counter()-started})
            write_json(a.output,{'passed':True,'cases':rows})
            print('Checked',key,lengths,flush=True)


if __name__=='__main__':main()
