# Solver Needs: unrelated base24k + complement16k

Single-arm experiment on the same frozen first 100 IDs. Model:
Qwen2.5-Coder-14B-Instruct BASE (no adapter). Three actual proposals, with the
historical slot/settings action format: mechanism, statements, law, nla.
The model may select a checked catalogue law or activate NLA, as before.

Both SMT feedback blocks come from the SAME OTHER problem. No recipient SMT
evidence is used in either block. Recipient source code, ordinary Verus
diagnostics, source failure context and edit history remain correct. Do not tell
the model that its internal feedback is unrelated: system instructions are
preserved from the historical requests.

## Run on the cluster

Copy/update:

- `shuffled_internals/`;
- `scripts/submit_solver_needs_wrong_internals.sh`;
- `scripts/slurm/solver_needs_wrong_internals.slurm`;
- the locally prepared `data/solver-needs-shuffled-internals100/` folder.

No need to copy the large historical ZIP or run initial Verus/replay preparation
again. From the repository root:

```bash
bash scripts/submit_solver_needs_wrong_internals.sh
```

Defaults: partition `high_performance`, QoS **high**, **48G host RAM**, one A100,
24 hours, 61,440 total context, 4,096 output tokens, one concurrent sequence,
2,048 prefill batch tokens. No node is fixed. `WRONG_TIME` and `WRONG_GPU_TYPE`
override time/GPU type; a smaller GPU is not guaranteed to fit this context.

Results:

```text
results/solver-needs-qwen14b-wrong-internals100/comparison.md
results/solver-needs-qwen14b-wrong-internals100/comparison.json
results/solver-needs-qwen14b-wrong-internals100/wrong_internals/ID/attempt_01/
```

Resubmit the same command/output after an interruption (once the previous job
has stopped). Cached responses/results are reused. A lock prevents two writers.
Do not update fingerprinted code while queued/running. Output belongs only to
this new experiment; old results are never changed.

## Donor assignment and limitations

The historical first-100 enriched run has 90 initial packets containing both
blocks. Donors are selected only from this pool, without inspecting their model
responses or success. Mapping seed: 20261202. A target cannot receive its own
packet, a packet from the same source_path, or one from an identical tokenized
initial candidate. This excludes known same-program variants, but is not a
proof that all remaining programs are semantically unrelated.

Assignment balances donor reuse and prefers similar saved packet token lengths,
subject to each full recipient prompt fitting. Both blocks stay together so
profile indices and query references remain consistent. Every recipient receives
a complete saved donor pair, not selected fragments. Some donors must be reused
because there are only 90 eligible donors for 100 recipients. Exact mapping,
usage and lengths are frozen in `donor-map.json` and `manifest.json`.

The initial donor pair stays FROZEN across all three proposals. After each repair,
the recipient's conventional Verus diagnostics/history are refreshed. Its SMT
queries are NEVER captured or replayed in this study (`capture=False`). There is
no new SMT Scope/API collection and no correct-task internals to accidentally
fall back to. Shared library axioms can naturally occur in both tasks; “wrong”
describes the source of the evidence, not guaranteed logical irrelevance.

The historical correct-internals run updated feedback after repairs. Consequently,
comparison with its 33/100 result is exploratory and not a new fully controlled
paired experiment. Proposal 1 is the cleanest comparison of initial feedback.
Ten targets lacked their own complete initial packet; reports stratify by that
availability. Those targets now receive a donor packet, which is an additional
availability difference from their historical condition. Token matching is
approximate, not exact per target. No claim about “length alone” is justified.

Historical prompts mention FOUR proposals although the stored enriched config
executed three. That source prompt is preserved to avoid introducing another
instruction change; this runner enforces THREE. Generation seeds remain the
historical config seed + proposal number, not the donor-mapping seed.

The historical native verifier and Z3 hashes are checked at runtime. All prepared
text and code hashes use portable `/` paths and canonical CRLF-to-LF hashes.
No other edits are silently accepted. Initial token measurements reserve an
extra 2,048 tokens for later history. Later overflows are explicit context-budget
outcomes; packets and code are never silently truncated.

## Rebuild preparation locally, only if needed

The default source is the already available complete first-100 complement ZIP.
Preparation needs a tokenizer, not model weights, GPU, Z3 or Verus:

```bash
python3 -m shuffled_internals.study prepare \
  --source download_2026-11-30_17-58-54.zip \
  --inputs data/solver-needs-shuffled-internals100 \
  --tokenizer .cluster/aux-tokenizer/tokenizer.json
```

It also accepts `--source /path/to/the/historical/study` instead of the ZIP.
Use an empty preparation directory. The normal cluster submission requires only
the prepared small input folder, not this preparation command.
