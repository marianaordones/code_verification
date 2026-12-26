# Preliminary result highlighted in the README

The selected result comes from a complete, saved-record comparison on the same **462 Solver Needs Verus/Z3 missing-assertion tasks**, using Qwen2.5-Coder-14B-Instruct without fine-tuning and at most three proposals. The two arms used the same initial failed candidates, the same system prompt and the same slot/catalogue/NLA acceptance policy. The feedback arm used the historical selected-statistics/instantiations package plus its input-formula complement.

| Condition | Repaired | Repair rate |
|---|---:|---:|
| Conventional diagnostics, without internals | 105 | 22.7% |
| Conventional diagnostics plus selected internals | 133 | 28.8% |

This is **28 additional repairs**, a **26.7% relative increase**: `(133 - 105) / 105`. The change in success rate is **6.1 percentage points**, not 27 percentage points. The README rounds the relative increase to approximately 27%; “about 30%” is a looser approximation of this particular comparison.

The [compact supporting record](../reports/preliminary/solver-needs-paired.json) contains the two arm summaries, solved IDs, original aggregate measurements, calculation and source-report checksum. It was derived from the saved comparison supplied during the project, not by rerunning inference for this repository cleanup. Full raw run artifacts are not bundled with the source.

## Interpretation

These are repairs of frozen failed candidates, not a full generation success rate on VerusBench. Other model, prompt, editing and feedback configurations have produced different outcomes. Unrelated-feedback controls also show that solver-like context can affect performance, so this comparison alone does not establish that every exposed event supplied task-specific causal guidance.

The current research uses content ablations, repeated seeds and exposure audits to investigate those mechanisms. Its newer Scope-enhanced feedback representation differs from the historical package behind this result; the README does not claim that the current runner reproduces these exact totals.
