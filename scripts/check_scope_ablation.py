#!/usr/bin/env python3
"""Native Linux/WSL integration check. No LLM inference or Verus execution."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from baseline.storage import write_json, write_text
from scope_ablation.collect import collect, process


class Tokenizer:
    def encode(self,text,**kwargs): return list(text.encode())
    def decode(self,ids): return bytes(ids).decode(errors='replace')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--z3',required=True)
    p.add_argument('--exporter',required=True)
    p.add_argument('--output',type=Path,default=ROOT/'analysis/scope-ablation-integration')
    p.add_argument('--query',type=Path)
    a=p.parse_args()
    os.environ['Z3_BIN']=a.z3; os.environ['SMT_SCOPE_METRICS_EXPORTER']=a.exporter
    folder=a.output; query=folder/'solver/query-0000.smt2'
    text='''(set-option :auto_config false)
(set-option :smt.mbqi false)
(set-option :smt.qi.max_instances 20)
(declare-fun P (Int) Bool)
(declare-fun f (Int) Int)
(assert (forall ((x Int)) (! (=> (P x) (P (f x))) :pattern ((P x)) :qid user_candidate_chain)))
(assert (P 0))
(check-sat)
'''
    write_text(query,a.query.read_text(encoding='utf-8') if a.query else text)
    baseline=process([a.z3,str(query.resolve())],10)
    result=next((s for s in baseline.get('stdout','').splitlines() if s in ('sat','unknown','unsat')),None)
    assert result in ('sat','unknown'),baseline
    write_json(folder/'solver/report.json',{'queries':[{'id':'query-0000','file':'query-0000.smt2','result':result}],'capture_errors':[]})
    value=collect(folder,{'operation_families':[]},Tokenizer(),{'max_queries':3,'query_fragment_tokens':4096})
    assert value['queries'],value['audit']
    assert value['groups'],value['audit']
    assert any(g['_instances'] for g in value['groups']),value['audit']
    assert all(g['metrics']['observed_instantiation_events']>0 for g in value['groups'])
    summary={'queries':len(value['queries']),'groups':len(value['groups']),
             'groups_with_instances':sum(bool(q['_instances']) for q in value['groups']),
             'behaviours':len(value['problem_behaviours']),'audit':value['audit']}
    write_json(folder/'integration-check.json',summary)
    print(json.dumps(summary,indent=2))


if __name__=='__main__': main()
