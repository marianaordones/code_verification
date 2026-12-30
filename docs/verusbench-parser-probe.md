# Investigate saved Lynette parser rejections

```bash
bash scripts/submit_verusbench_parser_probe.sh --partition new_p_general --qos low
```

One CPU, 4G RAM, two-hour limit, no GPU. Reads the VerusBench ladder study and
tests every saved `integrity.status=unparseable` initial/repair rejection. Stages
the existing VerusBench tool bundle and invokes Lynette only for comparisons;
the staging helper may print tool versions. No inference, new Verus verification,
SMT replay or changes to the source study. The model is not loaded.

For a small initial sample:

```bash
bash scripts/submit_verusbench_parser_probe.sh --partition new_p_general --qos low --max-cases 30
```

Use `--study PATH` and `--output PATH` to override defaults. Default output is
`analysis/verusbench-parser-probe`. Use a separate output for each sampled/full
audit to avoid leftover example files from an earlier invocation.

Four file variants are tested using `lynette additions FILE FILE`: raw original,
normalized original (`preservation-input.rs`), raw candidate, normalized candidate
(`preservation-copy.rs`). Raw rejected candidates are reconstructed from the
saved full-file response or the saved multi-edit response plus its current input
and offered regions. Reconstruction does not call a model or checker. Saved
normalization copies are used exactly as recorded, rather than renormalized.

Self-comparison acceptance establishes that Lynette can parse/compare that file.
Only explicit `Unable to parse` is classified as a parser rejection; timeouts and
other failures are inconclusive. When both normalized files pass self-comparison,
the pair comparison is repeated to investigate comparison-specific failures.
Identical file contents share one self-test, reducing collection cost.

`report.md` gives original-only, candidate-only, both-file and inconclusive failures,
plus raw-versus-normalized failures. `audit.json` contains full diagnostics and
the current binary hash alongside historical tool identities. Each `cases/`
directory contains four available file variants, four unified diffs, and
`diagnosis.json`. `probes/` preserves process stdout/stderr and exact tested files.
These tests cannot establish whether a proof is valid, or whether an original
gate rejection was justified. They identify where the parser fails.
