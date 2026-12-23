"""Linear-size structural fingerprint; let sharing is never expanded into JSON."""
from functools import lru_cache
import hashlib
import json
import re
from scope_ablation.formulas import parse


def node_hash(tag,*parts):
    return hashlib.sha256(json.dumps([tag,*parts],separators=(',',':')).encode()).hexdigest()


@lru_cache(maxsize=4096)
def canonical(text):
    def visit(node,env,level):
        if isinstance(node,str):
            if re.fullmatch(r'-[0-9]+',node):return visit(['-',node[1:]],env,level)
            return env[node] if node in env else node_hash('atom',node)
        if not node:return node_hash('list')
        if node[0]=='!' and len(node)>=2:
            attrs=[];i=2
            while i+1<len(node):
                if node[i] in (':pattern',':no-pattern',':weight'):
                    attrs.append([node[i],visit(node[i+1],env,level)])
                i+=2
            body=visit(node[1],env,level)
            return node_hash('annotated',body,attrs) if attrs else body
        if node[0]=='let' and len(node)==3:
            values={name:visit(value,env,level) for name,value in node[1]}
            return visit(node[2],{**env,**values},level)
        if node[0] in ('forall','exists','lambda') and len(node)>=3:
            bindings={b[0]:node_hash('bound',level,i) for i,b in enumerate(node[1])}
            return node_hash('quantifier',node[0],[visit(b[1:],env,level) for b in node[1]],
                             visit(node[2],{**env,**bindings},level+1))
        return node_hash('list',*[visit(x,env,level) for x in node])
    return visit(parse(text),{},0)


def key(text):
    try:return canonical(text)
    except (ValueError,TypeError,RecursionError):return None
