# Auxiliary-SFT paired repair evaluation

Two independent Slurm jobs: all 462 Solver Needs selections and all 150
VerusBench selections. Both compare without_internals vs with_internals, using
base24k (24,576 tokens, at most 50 groups and 3 instances/group, up to 3 queries).
Context: 32,768, reserving 4,096 output tokens. Three multi-edit repair proposals
per eligible frozen failure, using the new adapter. No auxiliary exercise is
asked at evaluation time.

This is the same repair-only candidate protocol as the previous multi-edit
evaluation, not fresh full-file generation. VerusBench prior successes and
rejected initial candidates remain visible exclusions and are not credited to
the new adapter. On the usual saved source this means 90 eligible failures,
57 prior successes and 3 rejected candidates. Solver Needs has 462 eligible
failures. The report records actual statuses rather than assuming these counts.

Solver Needs additionally permits explicit NLA and checked catalogue laws in
both arms. The trained edits-only response remains valid and preserves settings;
the optional extended response is {"edits": [...], "nla": true, "law": null}.
Catalogue code is checked, not trusted; integrity runs before its injection.
VerusBench keeps the existing edits-only policy.

## Update the cluster checkout

- auxiliary_eval/
- scripts/submit_safe_auxiliary_eval.sh
- scripts/slurm/safe_auxiliary_eval.slurm
- Keep the existing localized_sft/, nla_multiedit/, sft_eval/ and native bundles
  available; no changes to the running training code/data are needed.

## Schedule after training succeeds

From the cluster repository root:

```bash
bash scripts/submit_safe_auxiliary_eval.sh all \
  --afterok 26043 \
  --training-output results/safe-aux-sft-v2 \
  --source-root results/safe-multiedit-eval-v1 \
  --output-root results/safe-aux-eval-v2
```

The training-output path must be the --output used by job 26043; override it if
different. The final adapter will be loaded from TRAINING_OUTPUT/adapter and
checked against training-provenance.json. It need not exist when submitting.
The source-root is the parent of the saved solver-needs/ and verusbench/
manifest.json and inputs/ directories. Override it if stored elsewhere.

Each job requests high_performance, QoS high, one L40S, 42G host RAM, 8 CPUs and
48 hours. EVAL_GPU_TYPE/EVAL_TIME can override GPU/time. RAM is not GPU memory;
42G was requested by the user and is not a measured memory guarantee.

Both use afterok:26043 and kill-on-invalid-dep. They may start independently
after training successfully completes, as resources become available. They will
not run if the training job fails. A TSV submission receipt is written in logs/.
Do not submit the same pair twice concurrently or change fingerprinted code
while jobs are queued/running.

```bash
squeue -u "$USER" -o "%.18i %.25j %.10T %.12M %.35R"
```

Results are OUTPUT_ROOT/solver-needs/comparison.md and .json, and
OUTPUT_ROOT/verusbench/comparison.md and .json. After an interruption, resubmit
the desired benchmark with the same paths and a valid successful dependency ID;
saved responses/completed tasks are reused. Do not submit a new training job
solely to provide a dependency: a previously successful training job ID works
while Slurm still retains it. If expired, submit the evaluation .slurm directly
with --source, --adapter and --output and no dependency.

If the training already finished and Slurm no longer accepts its job ID, use
`--no-dependency` instead of `--afterok 26043`. The submitter then checks the
final adapter files and training provenance before submitting. Keep the same
output directory to resume the interrupted evaluation.

Local validation: auxiliary schema/settings, newline/path portability, reuse
of the paired evaluator and resume/rejection handling are covered by tests.
GPU inference and native verifier execution must be validated on the cluster.
