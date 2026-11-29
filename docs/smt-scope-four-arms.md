# SMT Scope: C, CX, CY, G

Same frozen `configs/solver-needs-tasks100.json`, 100 Solver Needs cases, three total JSON slot/settings proposals per arm. No model training or reference/probe answers are exposed. This is a repair-only comparison; none of the four arms is a no-internals control.

| Arm | Evidence | Maximum additional block budgets |
|---|---|---|
| C | B's base24k 50×3 + complement16k, losslessly reorganized into string IDs/references | 24,576 + 16,384 |
| CX | C + per-pattern profiles, detected behaviours, matches, equalities and bounded dependency neighbourhoods | X: 8,192 |
| CY | C + partial proof steps, rule/results/frames and full prerequisite closures | Y: 4,096 |
| G | C + the exact same selected X and Y for the same candidate | X: 8,192; Y: 4,096 |

Total context: 65,536 tokens, including 4,096 reserved output tokens. No budget is transferred between X and Y. Selection first respects block caps, then removes whole trailing X/Y bundles if G would exceed the remaining prompt space. This shared reduction is recorded and reused unchanged by all arms; candidate, diagnostics and C are never truncated. A final full-prompt check stops on any remaining overflow. The 50×3 cap refers only to C, not additional Scope neighbourhoods.

The actual SMT Scope library is compiled from commit `665f9263c6102ff63494dafb39976d015c675951`, not approximated by the previous Python parser. The small Rust exporter uses public APIs for parsing, quantifier/redundancy analysis, matching-loop detection, graph construction and proof steps. This local Windows installation has no Rust compiler; compilation and the native trace integration must be checked on Linux before the full model run. Public API compatibility was inspected against the pinned source.

Source: [SMT Scope](https://github.com/viperproject/smt-scope). New prompt interpretation guide: `prompts/smt-scope/system.txt`; the historical Solver Needs task/action instructions and checked-law catalogue are retained. All arms get the same guide. C is checked by exact round-trip reconstruction, retaining every selected B value. This is an ID/reference representation inspired by Scope's linked objects, not a copy of its GUI.

## Run on the cluster

Update `scope_study/`, `tools/smt_scope_export/`, `prompts/smt-scope/`, `configs/smt-scope-qwen30b.json`, `tests/test_scope_study.py`, `scripts/cluster/setup_smt_scope.sh`, `scripts/slurm/smt_scope_study.slurm`, and `scripts/submit_smt_scope_study.sh`. Keep the existing dependency modules/scripts in the repository.

From the repository root, first run one case in all four arms:

```bash
bash scripts/submit_smt_scope_study.sh smoke results/smt-scope-qwen30b-100
```

This prepares all 100 frozen inputs and runs one case through all four arms. Preparation compiles the exporter, runs a native quantified control through the real parser, collects Scope data once per initial candidate, audits initial context fit and saves evidence. It refuses inference if X or Y is empty on every initial input; inspect `coverage.json` and the saved collection logs in that case. No reference restoration tests are rerun. Preparation may take time; it is resumable.

After the smoke job succeeds, complete the same study, reusing saved responses:

```bash
bash scripts/submit_smt_scope_study.sh run results/smt-scope-qwen30b-100
```

To reuse precisely the initial B selections and captured queries of a previous **base24k+complement16k** study, supply its study directory as the third argument to the first submission:

```bash
bash scripts/submit_smt_scope_study.sh smoke results/smt-scope-qwen30b-100 /absolute/path/to/previous-base24k-complement16k-study
```

The source must contain the same 100 IDs and the expected budgets; it is read and copied, never edited. Without that argument, selection B is regenerated using the same 50×3/24k+16k limits; it is not claimed to reproduce a previously saved packet byte-for-byte. Even with reuse, the new Scope trace is a **separate proof-enabled replay**, with its own provenance.

Two L40S on one node, partition `high_performance`, QoS `high`, 128 GiB CPU memory, 48 hours. No node name is forced. BF16 tensor parallelism uses both GPUs; this avoids attempting to fit about 61 GB of weights on one 48 GB L40S. The existing pinned torch/vLLM environment is reused; the smoke run validates this model/runtime combination and KV-cache feasibility before a complete run. Model revision is resolved once and frozen in `preparation.json`/`manifest.json`.

Do not update code/prompts during a study. If infrastructure interrupts the job, resubmit `run` in the same directory without changing code. Results are written atomically. Saved responses are reused. `report` reads saved results without requiring current-code hash equality.

## Audit and limitations

Inspect `inputs/<ID>/scope-audit.json`, `scope/packet.json`, and `scope/<query>/replay.json`, `export.json`, `export-process.json`. For actual LLM input use `<ARM>/<ID>/attempt_01/request.json`. Each query/trace has its own ID namespace; graphs never join independent replays. The first packets are shared across all arms; later packets follow each arm's different candidates. Identical candidates can still have separate later replays, so compare saved provenance rather than assuming identical search sequences.

Native replay is capped at 5 solver seconds, 20 wall seconds, 4 GiB address space and 64 MiB trace. Export parsing has a 90-second wall limit. Only result-concordant completed replays contribute; failed/discordant collection remains explicit in availability. Profiles, graph selection and partial derivations describe the replay, not the original Verus call. Proof production may change the search. A complete Y bundle requires its prerequisite closure; large/incomplete bundles are omitted. Empty Y is legitimate and must not be interpreted as an experimental benefit of proof information.

`comparison.md` contains cumulative success by proposal; `comparison.json` includes paired exclusive wins and missing cases. Initial context/collection coverage is in per-input audits. The code saves Verus failures separately from invalid/no-effect actions. There is no claim that a missing Scope field or an editor limitation proves the theorem impossible.
