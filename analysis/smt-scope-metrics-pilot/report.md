# Local SMT Scope metrics pilot

No LLM inference or Verus execution. Diagnostic Z3 replays with a fixed solver timeout.

| Case | Baseline s | Proof-only s | Trace+proof s | Trace MiB | Export s | Behaviours |
|---|---:|---:|---:|---:|---:|---:|
| ground_unsat | 0.1535 | 0.1407 | 0.1506 | 0.004 | 0.027415405500505585 | 0 |
| one_instantiation | 0.1177 | 0.1133 | 0.1301 | 0.005 | 0.022289218999503646 | 0 |
| paper_running_example | 0.0779 | 0.1003 | 0.1042 | 0.474 | 0.03637718699974357 | 2 |
| verus_query_0 | 0.0620 | 0.0774 | 0.0935 | 0.702 | 0.07077111899980082 | 0 |
| verus_query_1 | 0.1261 | 0.2117 | 0.2933 | 3.041 | 0.21577485400030127 | 0 |

Compilation/setup time is excluded. Two repetitions are a pilot, not a performance benchmark.
A zero multiplicativity is the upstream sentinel for no counted matching inputs; it is not proof of absence of fan-out.
Average cost is structural attribution, not elapsed seconds. Formulas use bounded display (depth 12; 4096 bytes).
See report.json for raw outputs, return codes, result concordance, trace paths, and checks.
