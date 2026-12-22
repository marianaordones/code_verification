"""Conservative structural crosswalk: no qid-only or algebraic matching."""
import hashlib
import json
import re

TOKEN = re.compile(r';[^\n]*|\s+|\(|\)|\|[^|]*\||"(?:[^"]|"")*"|[^\s();]+')


def parse(text):
    stack, root = [], []
    current = root
    for m in TOKEN.finditer(text):
        token = m.group()
        if token.isspace() or token.startswith(';'):
            continue
        if token == '(':
            child = []; current.append(child); stack.append(current); current = child
        elif token == ')':
            if not stack:
                raise ValueError('Unbalanced formula')
            current = stack.pop()
        else:
            current.append(token[1:-1] if token.startswith('|') else token)
    if stack or len(root) != 1:
        raise ValueError('Incomplete formula')
    return root[0]


def canonical(text):
    def visit(node, env, level):
        if isinstance(node, str):
            if re.fullmatch(r'-[0-9]+',node):
                return ['-',node[1:]]  # Scope prints -1; Z3Py prints (- 1).
            return env.get(node, node)
        if not node:
            return []
        if node[0] == '!' and len(node) >= 2:
            attrs = []
            i = 2
            while i + 1 < len(node):
                if node[i] in (':pattern', ':no-pattern', ':weight'):
                    attrs.append([node[i], visit(node[i+1], env, level)])
                i += 2
            body = visit(node[1], env, level)
            return ['annotated', body, attrs] if attrs else body
        if node[0] == 'let' and len(node) == 3:
            values = {name: visit(value, env, level) for name, value in node[1]}
            return visit(node[2], {**env, **values}, level)
        if node[0] in ('forall', 'exists', 'lambda') and len(node) >= 3:
            extra = {binding[0]: ['bound', level, i] for i, binding in enumerate(node[1])}
            return [node[0], [visit(b[1:], env, level) for b in node[1]],
                    visit(node[2], {**env, **extra}, level + 1)]
        return [visit(x, env, level) for x in node]
    value = visit(parse(text), {}, 0)
    return hashlib.sha256(json.dumps(value, separators=(',', ':')).encode()).hexdigest()
