"""Associate old packets with saved query inputs using exact SHA-256, never IDs alone."""
import copy
import json
from pathlib import Path

from baseline.storage import digest
from scope_ablation.selection import fragment


class Assets:
    def __init__(self,reader,task,prefix,tokenizer,extra_solver=None):
        self.reader=reader;self.task=task;self.prefix=prefix.rstrip('/');self.tokenizer=tokenizer
        self.root=self.prefix+'/' if self.prefix else ''
        self.extra_solver=Path(extra_solver) if extra_solver else None
        evidence_name=next((self.root+n for n in ('diagnostic-scope-evidence.json','scope-evidence.json') if reader.exists(self.root+n)),None)
        self.evidence=reader.read(evidence_name) if evidence_name else {'queries':[],'groups':[],'problem_behaviours':[]}
        self.index={}
        manifest=getattr(reader,'manifest',{})
        for name,sha in manifest.get('files',{}).items():
            if name.startswith(self.root+'solver/query-') and name.endswith('.smt2'):
                self.index.setdefault(sha,name)
        if not self.index and reader.exists(self.root+'solver/report.json'):
            for q in reader.read(self.root+'solver/report.json')['queries']:
                name=self.root+'solver/'+q['file']
                if reader.exists(name):self.index[digest(reader.raw(name))]=name
        self.cache={}

    def get(self,query):
        sha=query['query_sha256']
        if sha in self.cache:return self.cache[sha]
        name=self.index.get(sha);text=None;reference_id=None;provenance=None
        if name:
            raw=self.reader.raw(name)
            if digest(raw)!=sha:raise ValueError('Query hash mismatch: '+name)
            text=raw.decode('utf-8');reference_id=Path(name).stem;provenance='saved_reference_query'
        elif self.extra_solver:
            candidate=self.extra_solver/(query['id']+'.smt2')
            if candidate.is_file() and digest(candidate.read_bytes())==sha:
                text=candidate.read_text(encoding='utf-8');provenance='saved_historical_query'
        row=next((q for q in self.evidence['queries'] if q['id']==reference_id),None)
        report=None
        api=self.root+'scope-collection/'+str(reference_id)+'/api/report.json'
        if reference_id and self.reader.exists(api):report=self.reader.read(api)
        value={'query_sha256':sha,'reference_query_id':reference_id,'query_source':provenance,
            'fragment':fragment(text,self.tokenizer,4096) if text else None,
            'scope_statistics':copy.deepcopy(row.get('scope_aggregate')) if row else None,
            'groups':[copy.deepcopy(q) for q in self.evidence['groups'] if q['query_id']==reference_id],
            'api_report':report}
        self.cache[sha]=value
        return value
