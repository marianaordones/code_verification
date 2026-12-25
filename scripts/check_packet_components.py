"""Offline sample check using the real frozen packets and pinned tokenizer."""
import argparse
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from baseline.storage import digest, write_json
from feedback_diagnostics.source import Source
from feedback_diagnostics.tokenizer import Tokenizer
from solver_needs_study.actions import EMPTY
from packet_components.assets import Assets
from packet_components.transforms import ARMS, variants
from packet_components.study import messages
from packet_components.budget import fit_packet


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference',type=Path,required=True)
    p.add_argument('--old-source',type=Path,default=ROOT/'data/solver-needs-feedback-controls462')
    p.add_argument('--tokenizer',type=Path,default=ROOT/'.cluster/aux-tokenizer/tokenizer.json')
    p.add_argument('--ids',nargs='+',default=['V-135','V-411','V-381'])
    p.add_argument('--context',type=int,default=65536)
    p.add_argument('--output',type=Path,default=ROOT/'analysis/packet-components-smoke.json')
    args=p.parse_args();tokenizer=Tokenizer(args.tokenizer);rows=[]
    with Source(args.reference) as reference,Source(args.old_source,legacy=True) as old:
        if reference.manifest['source_manifest_sha256']!=digest(old.manifest_bytes):raise ValueError('Wrong historical source')
        for key in args.ids:
            started=time.perf_counter();case=reference.read('cases/'+key+'.json');historical=old.read('cases/'+key+'.json')
            if case['code']!=historical['code']:raise ValueError('Candidate mismatch')
            case['system']=case['system'].replace('FOUR total proposals','THREE total proposals')+'\n\n'+(ROOT/'packet_components/prompt.txt').read_text(encoding='utf-8')
            packet=old.read('packets/'+key+'.json') if old.exists('packets/'+key+'.json') else None
            assets=Assets(reference,key,'initial/'+key,tokenizer)
            packets,audits=variants(packet,assets,case['initial_context'],tokenizer)
            lengths={};budgets={}
            for arm in ARMS:
                _,_,budget=fit_packet(packets[arm],lambda p:messages(case,case['code'],case['verification'],EMPTY,[],case['initial_context'],p,arm),
                    tokenizer,{'max_model_len':args.context,'max_tokens':4096})
                lengths[arm]=budget['input_tokens_after'];budgets[arm]=budget
            # Additive arms must retain all original selected formulas and samples.
            for arm in ('query_fragment','inline_counts','scope_metrics'):
                for before,after in zip((packet or {}).get('base',{}).get('queries',[]),(packets[arm] or {}).get('base',{}).get('queries',[])):
                    assert [q['quantifier_smt'] for q in before['quantifiers']]==[q['quantifier_smt'] for q in after['quantifiers']]
                    assert [q['instances'] for q in before['quantifiers']]==[q['instances'] for q in after['quantifiers']]
            row={'id':key,'tokens':lengths,'audits':audits,'context_budgets':budgets,'seconds':time.perf_counter()-started};rows.append(row)
            print(json.dumps(row,ensure_ascii=False),flush=True)
    write_json(args.output,{'scope':'Offline saved-input sample; no solver, model inference or GPU','cases':rows})


if __name__=='__main__':main()
