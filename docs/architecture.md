# Architecture

The project separates three concerns: obtaining diagnostic evidence, selecting what the model receives, and accepting or rejecting the proposed proof edit.

## Verification and evidence

Verus checks a candidate program using its Z3 backend. A proxy captures SMT traffic, including the state required for individual `check-sat` calls. Source diagnostics remain separate from solver feedback. A compilation or syntax error may prevent SMT obligations from being produced.

Selected queries are replayed through an instrumented Z3 API process. Callback events provide quantified formulas, substitution terms and associated clause literals. A separate trace replay can be analysed with SMT Scope to obtain quantifier profiles and behavioural alerts. Their input hashes and outcomes support association; matching outcomes do not imply matching search histories.

Main implementation: [`diagnostics/z3_probe.py`](../diagnostics/z3_probe.py), [`diagnostics/z3_internals.py`](../diagnostics/z3_internals.py), [`repair_study/worker.py`](../repair_study/worker.py), [`feedback_diagnostics/collect.py`](../feedback_diagnostics/collect.py), and the [Scope exporter](../tools/smt_scope_ablation_export/).

## Feedback selection

The current representation groups events by query and formula. Selection combines source relevance, detected behaviours and search activity under bounded query, group, sample and token limits. Separate ablation arms expose different portions of the same selected evidence, described in one shared prompt.

[`feedback_ladder/packets.py`](../feedback_ladder/packets.py) constructs the packages; [`feedback_ladder/budget.py`](../feedback_ladder/budget.py) fits structured feedback to context and records omissions. Missing evidence is not silently converted to zero activity.

## Model and acceptance

The model receives the current candidate, diagnostics and optional feedback. Depending on the study, it returns a program or constrained proof edits. The harness applies the proposal and enforces that study's preservation policy, then checks the resulting program with Verus. Solver observations and the model's mechanism prediction are not acceptance criteria.

[`baseline/`](../baseline/) contains shared inference, verification and integrity utilities. [`solver_needs_study/`](../solver_needs_study/) supplies the frozen missing-assertion tasks and slot/settings evaluation. The [current study guide](feedback-ladder-six-arms.md) specifies its action space and budgets.

## Records and reproducibility

Study inputs, prompts, versions and hashes are frozen before inference. Requests, responses, candidates, verification outcomes and exposure audits are saved per attempt. Results distinguish proof failure, rejected edits, context limitations and infrastructure errors. Seeds improve traceability but do not promise bitwise-identical GPU execution.

Generated run folders, raw traces and training datasets are not part of the source distribution. Small examples and a selected result summary are retained for readers.
