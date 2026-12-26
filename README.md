# Solver Feedback for LLM-Based Proof Repair

**Can a language model repair program proofs more effectively when it can inspect what the SMT solver is doing?**

This research project investigates solver internals as feedback for language-model-guided formal verification. It focuses on Rust programs verified with **Verus**, using **Z3** as the SMT backend.

## Motivation

An SMT solver can be treated as a black box in a proof-repair loop: the model proposes an annotation, receives a verification error, and tries again. Yet the solver also produces evidence about the facts it instantiated, the terms it considered, and the activity of its search. That information may help distinguish a missing intermediate assertion from a quantifier-instantiation problem, an arithmetic limitation, or insufficient unfolding of a definition.

The project studies how to turn this evidence into **compact, interpretable feedback** for a language model. The goal is to improve the connection between symbolic verification and learned proof construction while keeping the verifier responsible for checking every proposed repair.

```text
Program and proof annotations → Verus / Z3 → Selected solver feedback
              ↑                                      ↓
              └──────── Checked proof edits ← Language model
```

## Approach

The implementation captures SMT queries and builds bounded feedback packages containing search statistics, quantified formulas, sampled instantiations, and formulas for which no instantiation event was observed. Optional analysis with **SMT Scope** adds quantifier profiles and detected search behaviours.

Controlled comparisons vary the information shown to the model while preserving the initial candidate and the evaluation policy. Related work in the repository explores localized proof edits, supervised fine-tuning and auxiliary tasks for interpreting solver evidence.

Feedback is diagnostic, not a proof certificate. Captured queries are replayed with instrumentation, and those replays need not reproduce the original search. A repair succeeds only when it satisfies the experiment's editing constraints and passes full verification with Verus.

## Preliminary results

In one complete paired comparison on **462 Solver Needs proof-repair tasks**, exposing selected Z3 internals increased repairs from **105 to 133** with Qwen2.5-Coder-14B-Instruct: an approximately **27% relative improvement** in repaired tasks, or **22.7% → 28.8%** success within three proposals. This is a preliminary, configuration-specific result. Further controls and ablations investigate which information contributes to the improvement and how results vary across models and tasks.

See the [result summary and interpretation](docs/preliminary-results.md). Evaluation also includes VerusBench; the two benchmarks address different proof-construction settings.

## Reuse the prompt and extraction code

- **Prompt:** [shared proof-repair instructions](feedback_ladder/prompts/system.txt), including explanations of optional solver feedback and permitted proof edits.
- **Extraction:** [Z3 replay and callback collection](diagnostics/z3_internals.py), [Verus query capture](diagnostics/z3_probe.py), and [feedback selection and packaging](feedback_ladder/packets.py).
- **Examples:** [a small SMT query](examples/quantified.smt2) and an [illustrative feedback packet](examples/solver-feedback/packet.json).
- **Guide:** [reuse the prompt, extract internals, and interpret the outputs](docs/reuse.md).

A minimal API extraction check does not need a GPU or a language model:

```bash
python -m pip install -e ".[solver]"
python -m diagnostics.z3_internals selftest
```

Use an editable installation from this checkout; full experiments also use repository-relative prompts, configurations and benchmark assets. GPU inference, native Verus tools and cluster execution have separate setup requirements in the [documentation index](docs/README.md).

## Repository map

| Area | Entry point |
|---|---|
| Solver capture and diagnostic extraction | [`diagnostics/`](diagnostics/) |
| Feedback representation and current content ablations | [`feedback_ladder/`](feedback_ladder/) |
| Inference, verification and proof-preservation checks | [`baseline/`](baseline/), [`solver_needs_study/`](solver_needs_study/) |
| Repair examples and fine-tuning workflows | [`safe_internals/`](safe_internals/), [`localized_sft/`](localized_sft/), [`auxiliary_sft/`](auxiliary_sft/) |
| Fixed configurations and prompts | [`configs/`](configs/), [`prompts/`](prompts/) |
| Execution and validation | [`scripts/`](scripts/README.md), [`tests/`](tests/) |

See [architecture](docs/architecture.md) and [repository organization](docs/repository-layout.md). Generated datasets, model weights, raw traces, downloads and local run outputs are kept out of source control. Historical study modules remain where shared imports depend on them; the links above identify the main entry points.

## Related tools and benchmarks

- [Verus](https://github.com/verus-lang/verus)
- [Z3](https://github.com/Z3Prover/z3)
- [SMT Scope](https://github.com/viperproject/smt-scope)
- [Identifying What the Solver Needs](https://github.com/knutsa/solver-needs)
- [VerusBench / Verus proof synthesis](https://github.com/microsoft/verus-proof-synthesis)

This repository is an ongoing research implementation, not an official distribution of these tools or benchmarks. Third-party components and benchmark inputs retain their respective licenses.
