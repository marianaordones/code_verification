"""Build constructed, type-checked exercises from real saved quantifier formulas.

These are not reconstructions of observed callback substitutions or matches.
"""
import hashlib
import json

from .logic import Signature, Unsupported, expand, matching, parse, quantifier, smt, substitute

INSTANTIATE = '''Instantiate a universal SMT formula using the explicit substitution.
Return only JSON {"instance_smt": "..."}. Substitute all outer bound variables
simultaneously and respect their sorts. Return the entire resulting body, not just
its consequent. Do not assume premises of an implication. The signature below is
a minimal constructed signature, not the full Verus/Z3 query. Aux$Type sorts are
explicit abstract types for information absent from the saved declarations. This is a
constructed exercise derived from a saved formula; the substitution is supplied,
not inferred from a callback and not claimed to have occurred during search.'''
MATCH = '''Determine finite E-matching for the supplied trigger group (all its patterns
must match together) over the explicitly listed ground terms, all their subterms,
and the explicitly supplied equalities. Use congruence closure of those equalities;
do not use arithmetic evaluation, unseen terms or other solver facts. All trigger
variables must receive one consistently typed ground substitution. Return only JSON
{"matching_possible": true, "substitution": {"x": "term"}}, or
{"matching_possible": false, "substitution": {}}. Any valid complete substitution
is acceptable. Possibility of matching does not predict whether Z3 will actually
instantiate the formula. This is a constructed exercise using a real saved trigger,
not a reconstruction of the solver's actual term database or matching event.'''


def formula(text, z3):
    if len(text) > 6500:
        raise Unsupported('formula exceeds character cap')
    binders, body, patterns = quantifier(text)
    if 'aux$' in text:
        raise Unsupported('reserved synthetic namespace')
    signature = Signature(binders, body)
    normalized = smt(['forall', binders, body])
    declarations = '\n'.join(signature.declarations)
    context = z3.Context()
    parsed = z3.parse_smt2_string(declarations + '\n(assert ' + normalized + ')', ctx=context)
    if len(parsed) != 1 or not z3.is_quantifier(parsed[0]) or not parsed[0].is_forall():
        raise Unsupported('not a universal Z3 AST')
    # A stable semantic grouping omits qid/pattern metadata and normalizes binder names.
    canonical = smt(['forall', [[f'v{i}', s] for i, (_, s) in enumerate(binders)],
                     substitute(body, {n: f'v{i}' for i, (n, _) in enumerate(binders)})])
    key = hashlib.sha256(canonical.encode()).hexdigest()
    return {'binders': binders, 'body': body, 'patterns': patterns, 'declarations': declarations,
            'quantifier': normalized, 'key': key,
            'abstract_sort_count': signature.abstract_sort_count}


def make_example(info, parent, index, kind, z3):
    # Parsing a deliberately unsupported formula must not leave a stale error
    # on another example's Z3 context. Cache strings, not live AST/context objects.
    context = z3.Context()
    def parsed(text): return z3.parse_smt2_string(text, ctx=context)
    binders = info['binders']
    suffix = hashlib.sha256(f'{parent["family_id"]}:{info["key"]}:{index}'.encode()).hexdigest()[:12]
    declarations = info['declarations']
    values = {}
    for i, (name, sort) in enumerate(binders):
        a = f'aux${suffix}$a{i}'
        declarations += f'\n(declare-fun {a} () {sort})'
        if index % 2 and sort == 'Int':
            values[name] = ['+', a, str(i + 1)]
        else:
            f = f'aux${suffix}$f{i}'
            declarations += f'\n(declare-fun {f} ({sort}) {sort})'
            values[name] = [f, a] if index % 2 else a
    origin = {'source_id': parent['id'], 'family_id': parent['family_id'], 'formula_sha256': info['key'],
              'data_scope': 'constructed_from_saved_formula_not_observed_event',
              'signature_scope': 'constructed_monomorphic_signature_with_explicit_abstract_types_not_original_declarations',
              'abstract_sort_count': info['abstract_sort_count'],
              'callback_binding_order_used': False}
    if kind == 'instantiate':
        # Parse the terms under a typed sentinel to get Z3 ground ASTs without a check().
        terms = []
        for name, sort in binders:
            q = parsed(declarations + f'\n(assert (= {smt(values[name])} {smt(values[name])}))')
            terms.append(q[0].arg(0))
        quantified = parsed(info['declarations'] + '\n(assert ' + info['quantifier'] + ')')[0]
        target = z3.substitute_vars(quantified.body(), *reversed(terms))
        serialized = target.sexpr()
        roundtrip = parsed(declarations + '\n(assert ' + serialized + ')')[0]
        if not target.eq(roundtrip):
            raise Unsupported('instantiation roundtrip mismatch')
        expected = parsed(declarations + '\n(assert ' + smt(substitute(info['body'], values)) + ')')[0]
        if not expected.eq(target):
            raise Unsupported('independent AST substitution mismatch')
        task = {'signature_smt2': declarations, 'quantifier_smt': info['quantifier'],
                'substitution': {n: smt(values[n]) for n, _ in binders}}
        answer = {'instance_smt': serialized}
        system = INSTANTIATE
        origin['validation'] = 'Z3 typed parsing; de-Bruijn substitution equals independent simultaneous AST substitution; serialization roundtrip'
    else:
        names = {n for n, _ in binders}
        usable = []
        for group in info['patterns']:
            atoms = set()
            def collect(node):
                if isinstance(node, str): atoms.add(node)
                else:
                    for c in node[1:]: collect(c)
            for pattern in group: collect(pattern)
            if atoms & names == names and all(isinstance(p, list) and p for p in group):
                usable.append(group)
        if not usable:
            raise Unsupported('no trigger group covering all binders')
        patterns = usable[index % len(usable)]
        terms = [substitute(p, values) for p in patterns]
        equalities = []
        mode = ('direct', 'equality', 'negative')[index % 3]
        if mode == 'equality':
            # Replace one ground argument by an alias of the exact same inferred sort.
            original = terms[0][1] if len(terms[0]) > 1 else None
            if original is None: raise Unsupported('zero-arity trigger')
            expression = smt(original)
            ast = parsed(declarations + f'\n(assert (= {expression} {expression}))')[0].arg(0)
            alias = f'aux${suffix}$alias'
            declarations += f'\n(declare-fun {alias} () {ast.sort().sexpr()})'
            terms[0] = [terms[0][0], alias, *terms[0][2:]]
            equalities = [(alias, original)]
        elif mode == 'negative':
            # Fresh constants contain no trigger-root application, hence no whole-group match.
            terms = list(values.values())
        # Check all generated terms/equalities are well typed; do not ask satisfiability.
        constraints = [f'(= {smt(t)} {smt(t)})' for t in terms]
        constraints += [f'(= {smt(a)} {smt(b)})' for a, b in equalities]
        parsed(declarations + '\n' + '\n'.join('(assert ' + c + ')' for c in constraints))
        binding = matching(patterns, terms, equalities, names)
        if (binding is None) != (mode == 'negative'):
            raise Unsupported('constructed matching label not certified')
        answer = {'matching_possible': binding is not None,
                  'substitution': {n: smt(binding[n]) for n, _ in binders} if binding else {}}
        task = {'signature_smt2': declarations, 'variables': [{'name': n, 'sort': s} for n, s in binders],
                'trigger_group_smt': [smt(p) for p in patterns], 'ground_terms_smt': [smt(t) for t in terms],
                'equalities_smt': [f'(= {smt(a)} {smt(b)})' for a, b in equalities]}
        system = MATCH
        origin.update(validation='Z3 typed parsing plus complete bounded finite congruence-closure matching; search exhaustion is rejected', matching_mode=mode)
    return {'id': f'{parent["id"]}-{kind}-{suffix}', 'family_id': parent['family_id'],
            'kind': 'aux_' + kind, 'response_format': 'smt-auxiliary-json-v1', 'provenance': origin,
            'messages': [{'role': 'system', 'content': system},
                         {'role': 'user', 'content': json.dumps(task, ensure_ascii=False, indent=2)},
                         {'role': 'assistant', 'content': json.dumps(answer, ensure_ascii=False)}]}
