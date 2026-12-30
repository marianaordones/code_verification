# Error and mechanism audit for wrong-feedback and prose controls

Submit a CPU-only job (one CPU, 8G RAM, high_performance, low QoS):

```bash
bash scripts/submit_ladder_controls_analysis.sh --qos low
```

The default inputs are `results/solver-needs-ladder-controls462` and
`results/solver-needs-ladder-prose462`. Missing prose runs are skipped with a
warning. Run the same command again after prose completes. No inference,
Verus/Z3 execution, or current-code hash validation is performed.

Outputs in `analysis/ladder-controls`:

- `outcomes-summary.md`: seed availability; mean counts, total counts and mean
  proportions of verifier outcomes; edit rejections in a separate table;
  mechanism agreement by proposal and true category.
- `outcomes-mean.csv`: outcome counts and proportions for plotting.
- `analysis.json`: per-seed records, confusion matrices, predicted distributions,
  mean and pooled rates, repair statistics and paired comparisons.
- `attempts.csv`: one row per saved attempt, including raw-response mechanism,
  true category, verifier outcome and edit rejection.
- `report.md`: full analysis, including repair counts, costs and overlaps.

Only complete seeds contribute to aggregate means; each seed has equal weight.
Partial runs remain visible in availability and per-run tables. A completed run
with missing response files is flagged in the response coverage table; labels
are never reconstructed from accepted/fallback actions. Proposal-1 agreement
uses all expected problems; proposals 2/3 use recorded calls conditional on
earlier failures. `null` is not an error category and is not necessarily an
accepted success. Rejected edits can leave the previous candidate unchanged and
produce another verifier failure, so rejection counts overlap verifier outcomes.

Include the correct-feedback reference runs by overriding the studies:

```bash
bash scripts/submit_ladder_controls_analysis.sh --qos low \
  --studies results/solver-needs-ladder-controls462 \
    results/solver-needs-ladder-prose462 \
    results/solver-needs-feedback-ladder462 \
    results/solver-needs-feedback-ladder462-seed20270115 \
  --output analysis/ladder-controls-with-correct
```

The analyzer discovers configuration names in each manifest. Same tasks across
seeds are repeated evaluations, not additional independent benchmark tasks.
