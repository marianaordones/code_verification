"""A deliberately bounded first-order SMT fragment, never a full Z3 trace parser."""
import re


class Unsupported(ValueError):
    pass


def parse(text):
    tokens = re.findall(r';[^\n]*|\|[^|]*\||"(?:[^"]|"")*"|[()]|[^\s();]+', text)
    tokens = [t for t in tokens if not t.startswith(';')]
    pos = 0
    def node(depth=0):
        nonlocal pos
        if depth > 100 or pos >= len(tokens):
            raise Unsupported('incomplete or too deeply nested SMT')
        t = tokens[pos]
        pos += 1
        if t == '(':
            result = []
            while pos < len(tokens) and tokens[pos] != ')':
                result.append(node(depth + 1))
            if pos == len(tokens):
                raise Unsupported('unclosed SMT list')
            pos += 1
            return result
        if t == ')':
            raise Unsupported('unexpected closing delimiter')
        return t
    result = node()
    if pos != len(tokens):
        raise Unsupported('expected one formula')
    return result


def smt(node):
    return '(' + ' '.join(map(smt, node)) + ')' if isinstance(node, (tuple, list)) else str(node)


def expand(node, env=None):
    env = {} if env is None else env
    if isinstance(node, str):
        return env.get(node, node)
    if node and node[0] in ('forall', 'exists', 'lambda'):
        raise Unsupported('nested binders')
    if node and node[0] == 'let':
        scope = dict(env)
        scope.update({name: expand(value, env) for name, value in node[1]})
        return expand(node[2], scope)
    if node and node[0] == '!':
        return expand(node[1], env)
    return [expand(n, env) for n in node]


def substitute(node, values):
    if isinstance(node, str):
        return values.get(node, node)
    return [substitute(n, values) if i else n for i, n in enumerate(node)]


def freeze(node):
    return tuple(freeze(n) for n in node) if isinstance(node, list) else node


def bounded_size(node, limit=2500):
    # let expansion is a DAG in Python; repeated occurrences still count toward
    # serialized size. Memoization prevents exponential traversal before rejecting.
    memo = {}
    def visit(value):
        if isinstance(value, str): return 1
        key = id(value)
        if key not in memo:
            total = 1
            for child in value:
                total += visit(child)
                if total > limit: raise Unsupported('expanded formula node limit')
            memo[key] = total
        return memo[key]
    return visit(node)


def quantifier(text):
    q = parse(text)
    if not isinstance(q, list) or len(q) != 3 or q[0] != 'forall':
        raise Unsupported('only universal first-order formulas supported')
    if len(q[1]) > 8 or not q[1]:
        raise Unsupported('binder count outside 1..8')
    names = [b[0] for b in q[1]]
    if len(set(names)) != len(names) or any(len(b) != 2 or not isinstance(b[1], str) or b[1] == 'Real' for b in q[1]):
        raise Unsupported('duplicate binders, Real or compound sorts')
    patterns = []
    annotated = q[2]
    if isinstance(annotated, list) and annotated[0] == '!':
        if (len(annotated) - 2) % 2:
            raise Unsupported('malformed quantifier annotations')
        for i in range(2, len(annotated), 2):
            if annotated[i] == ':pattern':
                patterns.append([expand(p) for p in annotated[i + 1]])
    body = expand(q[2])
    bounded_size(body)
    for group in patterns:
        bounded_size(group)
    return q[1], body, patterns


class Signature:
    """Infer a monomorphic exercise signature; unresolved types stay abstract."""
    def __init__(self, binders, body):
        self.parent, self.functions = {}, {}
        self.bound = dict(binders)
        self.infer(body, 'Bool')
        self.declarations = []
        sorts = set(self.bound.values())
        abstract = {}
        for name, signature in self.functions.items():
            resolved = [self.find(t) for t in signature]
            for t in resolved:
                if isinstance(t, int) and t not in abstract:
                    number = len(abstract)
                    while f'Aux$Type{number}' in sorts:
                        number += 1
                    abstract[t] = f'Aux$Type{number}'
                    sorts.add(abstract[t])
            resolved = [abstract.get(t, t) for t in resolved]
            self.functions[name] = resolved
            sorts.update(resolved)
        self.declarations += [f'(declare-sort {s} 0)' for s in sorted(sorts - {'Bool', 'Int'})]
        for name, signature in sorted(self.functions.items()):
            self.declarations.append(f'(declare-fun {name} ({" ".join(signature[:-1])}) {signature[-1]})')
        self.abstract_sort_count = len(abstract)

    def fresh(self):
        key = len(self.parent)
        self.parent[key] = key
        return key

    def find(self, value):
        if isinstance(value, int) and self.parent[value] != value:
            self.parent[value] = self.find(self.parent[value])
            return self.parent[value]
        return value

    def unify(self, a, b):
        a, b = self.find(a), self.find(b)
        if a == b:
            return
        if isinstance(a, int):
            self.parent[a] = b
        elif isinstance(b, int):
            self.parent[b] = a
        else:
            raise Unsupported('inconsistent monomorphic sorts')

    def infer(self, node, expected=None):
        if isinstance(node, str):
            if node in self.bound:
                result = self.bound[node]
            elif node in ('true', 'false'):
                result = 'Bool'
            elif re.fullmatch(r'[0-9]+', node):
                result = 'Int'
            elif node.startswith(('"', ':', '#')):
                raise Unsupported('unsupported literal')
            else:
                result = self.functions.setdefault(node, [self.fresh()])[-1]
                if len(self.functions[node]) != 1:
                    raise Unsupported('symbol used as both constant and function')
        else:
            if not node or not isinstance(node[0], str):
                raise Unsupported('compound operator')
            op, args = node[0], node[1:]
            if op in ('and', 'or', 'not', '=>', 'xor'):
                for arg in args: self.infer(arg, 'Bool')
                result = 'Bool'
            elif op in ('+', '-', '*', 'div', 'mod', 'abs'):
                for arg in args: self.infer(arg, 'Int')
                result = 'Int'
            elif op in ('<', '<=', '>', '>='):
                for arg in args: self.infer(arg, 'Int')
                result = 'Bool'
            elif op in ('=', 'distinct'):
                kind = self.fresh()
                for arg in args: self.infer(arg, kind)
                result = 'Bool'
            elif op == 'ite' and len(args) == 3:
                self.infer(args[0], 'Bool')
                result = self.fresh()
                for arg in args[1:]: self.infer(arg, result)
            else:
                if op in ('select', 'store', 'forall', 'exists', 'lambda', 'as', '_', '/', 'to_real', 'to_int', 'is_int'):
                    raise Unsupported('unsupported operator or theory')
                signature = self.functions.setdefault(op, [self.fresh() for _ in range(len(args) + 1)])
                if len(signature) != len(args) + 1:
                    raise Unsupported('inconsistent function arity')
                for arg, kind in zip(args, signature): self.infer(arg, kind)
                result = signature[-1]
        if expected is not None: self.unify(result, expected)
        return result


def ground_nodes(node):
    yield freeze(node)
    if isinstance(node, (tuple, list)):
        for child in node[1:]:
            yield from ground_nodes(child)


def matching(patterns, terms, equalities, variables, max_states=3000):
    """Complete finite E-matching for uninterpreted patterns over explicit equalities.

    No arithmetic evaluation, MBQI or prediction of Z3's search scheduling.
    Resource exhaustion raises instead of becoming a false negative.
    """
    nodes = set(n for term in terms for n in ground_nodes(term))
    for left, right in equalities:
        nodes.update(ground_nodes(left)); nodes.update(ground_nodes(right))
    if len(nodes) > 200:
        raise Unsupported('too many ground subterms')
    parent = {n: n for n in nodes}
    def find(n):
        while parent[n] != n:
            n = parent[n]
        return n
    def union(a, b):
        a, b = find(a), find(b)
        if a == b: return False
        parent[b] = a
        return True
    for left, right in equalities: union(freeze(left), freeze(right))
    changed = True
    while changed:
        changed, table = False, {}
        for node in sorted(nodes, key=smt):
            if isinstance(node, tuple):
                key = (node[0], *(find(c) for c in node[1:]))
                if key in table: changed = union(node, table[key]) or changed
                else: table[key] = node
    classes = {}
    for node in sorted(nodes, key=lambda n: (len(smt(n)), smt(n))):
        classes.setdefault(find(node), []).append(node)
    states = 0
    def match(pattern, target, binding):
        nonlocal states
        states += 1
        if states > max_states: raise Unsupported('matching search limit')
        target = find(target)
        if isinstance(pattern, str) and pattern in variables:
            if pattern not in binding or binding[pattern] == target:
                yield {**binding, pattern: target}
        elif isinstance(pattern, str):
            if pattern in parent and find(pattern) == target: yield binding
        else:
            for node in classes[target]:
                if not isinstance(node, tuple) or node[0] != pattern[0] or len(node) != len(pattern): continue
                partial = [binding]
                for p, t in zip(pattern[1:], node[1:]):
                    partial = [b for prior in partial for b in match(p, t, prior)]
                yield from partial
    partial = [{}]
    for pattern in patterns:
        partial = [b for prior in partial for root in classes for b in match(pattern, root, prior)]
    complete = [b for b in partial if set(b) == set(variables)]
    if not complete: return None
    return {name: classes[root][0] for name, root in complete[0].items()}
