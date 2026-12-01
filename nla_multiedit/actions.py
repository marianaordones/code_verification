import json

from baseline.integrity import tokens
from localized_sft.editor import EditError, _object, apply
from localized_sft.prompt import messages as base_messages
from repair_study.regions import spans

EMPTY = {'nla': False, 'law': None}
GUIDE = '''For this evaluation, return exactly one JSON object with exactly three fields:
{"edits": [{"site_id": "R1", "replacement": "..."}], "nla": true, "law": null}.
This replaces the edits-only response schema. All existing code-edit restrictions remain.
The nla Boolean explicitly controls Verus's Z3 option smt.arith.nl=true for this proposal.
Set nla=true to enable nonlinear arithmetic when products or other nonlinear relationships
need it. It is permitted to try {"edits": [], "nla": true, "law": null} without changing code.
Enabling this option is not assuming a theorem, and does not guarantee verification.
law is null or one exact ID from checked_law_catalogue. The harness injects the selected
checked lemma module and broadcast use; you must not insert that module or imports yourself.
Catalogue lemmas are verified by Verus, not trusted axioms. They may be irrelevant to a task.
Both fields are absolute settings: preserve the current value to keep it; null removes a law,
and false disables the NLA option. An empty edits array is allowed only if a setting changes.
Every proposal starts from current_program and current_settings, not a rejected proposal.
No task label, successful probe or reference solution is provided.'''


def apply_action(code, text, offered, current, catalogue):
    text = text.strip()
    if text.startswith('```'):
        lines = text.splitlines()
        if len(lines) < 3 or lines[0] not in ('```', '```json') or lines[-1] != '```':
            raise EditError('json_error', 'Expected one complete JSON fence')
        text = '\n'.join(lines[1:-1])
    try:
        obj = json.loads(text, object_pairs_hook=_object)
    except json.JSONDecodeError as error:
        raise EditError('json_error', str(error)) from error
    if not isinstance(obj, dict) or set(obj) != {'edits', 'nla', 'law'}:
        raise EditError('json_error', 'Expected exactly edits, nla, law')
    if not isinstance(obj['edits'], list) or type(obj['nla']) is not bool:
        raise EditError('json_error', 'edits must be an array and nla must be a Boolean')
    if obj['law'] is not None and (not isinstance(obj['law'], str) or obj['law'] not in catalogue):
        raise EditError('editor_error', 'Unknown law ID')
    settings = {'nla': obj['nla'], 'law': obj['law']}
    # Empty edits are a distinct explicit action. Never swallow an error in a nonempty list.
    changed = apply(code, {'edits': obj['edits']}, offered) if obj['edits'] else code
    if tokens(changed) == tokens(code) and settings == current:
        raise EditError('no_effect', 'No effective code or solver/catalogue setting change')
    return changed, settings


def render_law(code, law, catalogue):
    if law is None:
        return code
    if '__solver_needs_law' in tokens(code):
        raise EditError('editor_error', 'Reserved law module collides with candidate')
    ts = spans(code)
    start = next((ts[i + 2][2] for i in range(len(ts) - 2)
                  if [x[0] for x in ts[i:i + 3]] == ['verus', '!', '{']), None)
    if start is None:
        raise EditError('editor_error', 'No Verus module found')
    code = code[:start] + '\nbroadcast use __solver_needs_law::ax;\n' + code[start:]
    return code + '\nmod __solver_needs_law { use vstd::prelude::*; verus! {\n' + catalogue[law] + '\n} }\n'


def messages(code, diagnostics, payload=None, rejection=None, offered=None, *, settings=None, catalogue=None):
    result = base_messages(code, diagnostics, payload, rejection, offered)
    old = 'Return exactly one JSON object {"edits":[{"site_id":"R1","replacement":"..."}]} and no prose.'
    if old not in result[0]['content']:
        raise ValueError('Base response-schema prompt changed; inspect the NLA extension')
    result[0]['content'] = result[0]['content'].replace(old, 'Return the extended JSON schema specified below and no prose.')
    result[0]['content'] += '\n\n' + GUIDE
    result[1]['content'] += '\n<current_settings>\n' + json.dumps(settings or EMPTY) + '\n</current_settings>\n'
    result[1]['content'] += '<checked_law_catalogue>\n' + '\n'.join('LAW ' + key + '\n' + body.strip() for key, body in (catalogue or {}).items()) + '\n</checked_law_catalogue>\n'
    return result
