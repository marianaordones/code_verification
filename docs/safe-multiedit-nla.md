# NLA-only multi-edit re-evaluation

This is a new evaluation, not training. It reuses the 107 paper-labelled NLA
initial failures from `results/safe-multiedit-eval-v1/solver-needs`, the exact same
adapter, verifier binaries, initial candidates and per-task/proposal seeds.
All 107 are retried, including previously repaired cases. Previous responses
are not reused. Task labels and successful probes are never sent to the model.

There are two arms, without internals and with base24k (24,576 tokens), 50 groups
and three instances per group. Both have three proposals, a 32,768 total context
and 4,096 reserved output tokens, matching the prior multi-edit evaluation.
The catalogue and new instructions consume prompt space, so fewer internals
can fit in some requests; packets are measured without silent truncation.

## Submit on the cluster

Update `nla_multiedit/` and the two new submission scripts. Existing runtime,
native-tool and adapter installations are reused. From the repository root:

```bash
bash scripts/submit_safe_multiedit_nla.sh
```

Defaults: `high_performance`, QoS `high`, one L40S, 64 GB host memory, 48 hours.
Use actual paths if the previous study or adapter is elsewhere:

```bash
bash scripts/submit_safe_multiedit_nla.sh \
  --source results/safe-multiedit-eval-v1/solver-needs \
  --adapter results/safe-multiedit-sft-v1/adapter \
  --output results/safe-multiedit-nla-settings-v1
```

Use the same command and output path to resume an interrupted job, once the
old job is no longer running. A lock prevents concurrent writes. Do not update
the experiment code while the job is running. Output `comparison.md` and
`comparison.json` include the prior study's NLA-only curve when available.

## Response and validation

```json
{"edits": [], "nla": true, "law": null}
```

The model may return normal multi-site edits plus the two required settings.
An empty list is valid only when a setting changes. Settings are absolute,
not toggles: `false` disables NLA, `null` removes the selected catalogue law.
They are carried forward only after the editor and preservation checks pass
and verification runs, even if verification finds the proof incomplete.
Rejected actions do not change the code or settings seen next.

`nla: true` adds `--smt-option smt.arith.nl=true` through the existing
StudyVerifier. It does not assert a mathematical fact. The prompt explicitly
explains this option and suggests using it for nonlinear arithmetic.

`law` selects one exact ID from the complete pinned Solver Needs catalogue,
identical in both arms. The harness injects that law's checked proof module and
`broadcast use`, as in the older Solver Needs editor. It never injects an
unchecked axiom. Normal user edits still pass the unchanged preservation gate;
the separately recorded catalogue injection is a deliberate harness permission.
Verus checks the resulting complete program, including the selected lemma.

`candidate.rs` is the editable source; `checked/candidate.rs` is the actual
verification input, with the optional law module. Solver captures from the latter
are retained. Each proposal saves settings and `execution-policy.json`.
Initial saved solver evidence is reused when present; new candidates/settings
generate new verification calls and the usual diagnostic replays as necessary.

This changes the response schema and instructions as well as the available
actions; it is a diagnostic of the previous action-space restriction, not an
isolated test of fine-tuning quality or guaranteed NLA recovery.

Local tests use mocked inference/verifier calls. No GPU inference or native
Verus execution was performed locally for this new evaluation.
