# Script entry points

For the project motivation and preliminary results, start with the [main README](../README.md). Most scripts in this directory implement individual research configurations; they are not all setup steps.

| Goal | Entry point |
|---|---|
| Check lightweight Z3 extraction | `python -m diagnostics.z3_internals selftest` |
| Replay one saved query | [Reuse guide](../docs/reuse.md) |
| Current feedback-content study | [`submit_feedback_ladder.sh`](submit_feedback_ladder.sh) and [study guide](../docs/feedback-ladder-six-arms.md) |
| Inspect saved feedback without inference | [`check_feedback_ladder.py`](check_feedback_ladder.py) |
| Analyse saved Solver Needs outcomes | [`analyze_solver_needs.py`](analyze_solver_needs.py) |
| Audit saved context/group coverage | [`audit_solver_needs_context.py`](audit_solver_needs_context.py) |
| Train on SAFE-derived data | [Training guide](../docs/safe-sft.md) |
| Add auxiliary training tasks | [Auxiliary-task guide](../docs/safe-auxiliary-sft.md) |

`cluster/` contains environment/native-tool helpers; `slurm/` contains job entry points. Their laboratory-specific defaults can be adjusted when adapting the code to another cluster.

Shared and still-useful earlier submission scripts are retained. Launchers dedicated to the eight archived workflows were moved with those workflows. Consult Git history for their archived pilot documentation and restore or regenerate their required input artifacts before using them.

A small protocol test suite with mocked inference/verifiers:

```bash
python -m unittest tests.test_feedback_ladder tests.test_packet_components_budget
```

These tests do not substitute for a native Verus or GPU inference check.
