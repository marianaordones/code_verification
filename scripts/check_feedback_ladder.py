"""Offline three-case packet/tokenizer check; no model, solver or replay."""
import argparse
import copy
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from baseline.storage import write_json,write_text
from feedback_controls.study import packet_block
from feedback_diagnostics.source import Source
from feedback_diagnostics.tokenizer import Tokenizer
from packet_components.assets import Assets
from solver_needs_study.actions import EMPTY
from feedback_ladder.packets import ARMS,build,derive
from feedback_ladder.budget import fit_packet
from feedback_ladder.study import messages


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference',type=Path,required=True)
    p.add_argument('--tokenizer',type=Path,default=ROOT/'.cluster/aux-tokenizer/tokenizer.json')
    p.add_argument('--ids',nargs='+',default=['V-135','V-411','V-381'])
    p.add_argument('--output',type=Path,default=ROOT/'analysis/feedback-ladder-smoke')
    args=p.parse_args();tokenizer=Tokenizer(args.tokenizer);rows=[]
    config={'max_model_len':65536,'max_tokens':4096,'max_queries':3,'base_token_budget':24576,
        'complement_token_budget':16384,'max_unobserved_quantifiers':20,'behaviour_policy':'annotate'}
    with Source(args.reference) as source:
        for key in args.ids:
            started=time.perf_counter();case=source.read('cases/'+key+'.json')
            case['system']=(ROOT/'feedback_ladder/prompts/system.txt').read_text(encoding='utf-8')
            assets=Assets(source,key,'initial/'+key,tokenizer)
            full,audit=build(source,'initial/'+key,case['initial_context'],assets,tokenizer,config)
            lengths={};contexts={}
            for arm in ARMS:
                packet=derive(full,arm)
                _,prompt,budget=fit_packet(packet,lambda v:messages(case,case['code'],case['verification'],EMPTY,[],case['initial_context'],v,arm),tokenizer,config)
                assert budget['serviceable'] or budget['input_tokens_after']>65536-4096
                contexts[arm]=budget;lengths[arm]=budget['input_tokens_after']
                write_json(args.output/key/(arm+'.json'),packet)
                write_text(args.output/key/(arm+'.llm.txt'),packet_block(packet))
            if full:
                assert derive(full,'A3')['base']==derive(full,'A4')['base']
                five=copy.deepcopy(derive(full,'A5'));five['base'].pop('query_fragments')
                assert five==derive(full,'A4')
            row={'id':key,'seconds':time.perf_counter()-started,'tokens':lengths,'collection':audit,'context':contexts};rows.append(row)
            print(json.dumps({k:v for k,v in row.items() if k!='context'},ensure_ascii=False),flush=True)
    write_json(args.output/'report.json',{'scope':'Offline real saved inputs; no inference, GPU or solver','cases':rows})


if __name__=='__main__':main()
