# Select consistent A1/A3-only wins

```bash
bash scripts/submit_internals_case_selection.sh --qos low
```

CPU only on new_p_general, 4G RAM, no environment installation, ZMQ, model,
Verus, Z3 or Lynette. Uses Python standard library. Default roots:

- results/solver-needs-feedback-ladder462
- results/solver-needs-feedback-ladder462-seed20270115
- results/solver-needs-ladder-controls462

Strict cases require correct A1/A3 success in 3/3 seeds and A0 failure in 3/3.
Prefer failure in all three seeds for both same-package wrong controls; next
prefer failure in different-category wrong. Exploratory cases require 2/3
correct wins and 0/3 A0 wins and are labeled separately. Missing control tasks
are unknown and never treated as failures. All candidates and per-case outcomes
are exported, even when they do not qualify for the small selected bundle.

Default selection is up to six cases per arm, prioritizing evidence tiers, then
category diversity within tiers. `--top 10` adjusts the maximum. Use `--studies
PATH PATH ...` to override roots and `--output PATH` for a separate export.

Download `analysis/consistent-internals-cases/case-studies.zip` for qualitative
inspection and `report.md` for counts. The archive includes input case JSON and
one representative successful seed per selected case (first successful seed),
with correct/A0/wrong-same/wrong-different task and attempt files. It omits raw
SMT, traces and replay directories. `selection.json` lists successes and their
NLA flags in all seeds; `all-cases.csv` lists every case and completion counts;
`download-paths.txt` lists full cluster directories for optional deeper inspection.

Selection by outcomes is appropriate for case studies, not unbiased effect
estimation or representative success rates. Other-package wrong outcomes are
recorded for context but do not redefine the same-package selection criteria.
Study configuration/tool differences are warned about rather than hidden.
