# Replication and nontechnical-context control: 462 Solver Needs tasks

Three independent jobs, each requesting one A100, partition high_performance, 8 CPUs,
64G host RAM and 48 hours. Untuned Qwen2.5-Coder-14B-Instruct at the pinned
historical revision; three TOTAL proposals; 61,440 total context; 4,096 output;
BF16, YaRN factor 2, one sequence, prefill batch 2048. Catalogue laws and NLA
remain available in every arm. No adapter is used.
QoS is high for all three arms, including irrelevant (the literary-text arm).
The submitter's explicit --qos overrides the shared .slurm default of high.

The new generation seed is **20261205**, with seed + proposal number as in the
historical runner. The previous generation seed was 20261018. All three jobs
use this same new generation seed. The wrong-donor mapping remains the saved
mapping from seed 20261202; it is not resampled. Every task starts from the
same saved failed candidate as the prior experiment.

| Arm | Additional context | Subsequent proposals |
|---|---|---|
| correct | Own saved initial base24k/50x3 + complement16k | Own feedback refreshed from each failed candidate, reproducing the historical correct protocol |
| wrong | Both blocks from the same other-source-family donor | Initial donor packet frozen, reproducing the historical wrong protocol |
| irrelevant | Contiguous literary prose matching the own correct initial prompt length within 8 tokens | Initial prose frozen |

This deliberately reproduces the historical feedback-refresh policies; it does
not silently replace them with an all-frozen protocol. Consequently the first
proposal is the cleanest content comparison. Later trajectories differ in both
content and refresh policy. The new seed adds one replicate, not a distribution
of many runs. No new without-internals arm is submitted.
All three new arms request A100. Comparisons to earlier L40S runs can also
reflect backend/numerical differences, not solely the new sampling seed.

## The irrelevant text

**Pride and Prejudice**, Jane Austen (1813), English literary prose about social
and domestic life. Source: https://www.gutenberg.org/ebooks/1342
Raw text: https://www.gutenberg.org/ebooks/1342.txt.utf-8

The raw downloaded edition, attribution/license and SHA-256 are retained in the
prepared input folder. Exposed excerpts start within the novel's narrative;
front matter before its opening sentence and the Gutenberg footer are excluded.
They contain no program-specific diagnostics, solver events, proofs or solutions.
Each task receives a deterministic contiguous excerpt, without repeating the
book to fill the target length. The start offset is chosen from the task ID and
new seed, without inspecting success labels. Several excerpts may overlap.

The full initial prompt is tokenized using the pinned Qwen tokenizer, including
wrappers. Frozen historical counts can be reused only after exact prompt
equality (and rendered ChatML equality for own correct prompts); otherwise the
prompt is tokenized again. This avoids repeated large-SMT tokenization during
local preparation. Prose is put in `<additional_context>` at the same insertion point as
the two solver blocks. It is not mislabeled as solver evidence and no new
instruction to ignore/read the text is added. System instructions and all
conventional prompt fields are unchanged from saved historical templates.
The historical system's FOUR-proposal wording is preserved; the runner actually
enforces THREE, as in the prior wrong experiment. This avoids adding a new
prompt change to the replication.

Matching is against the initial own correct packet, not the wrong donor's size.
`length-matching.json` records full prompt counts, deltas and corpus offsets.
After repairs, histories/code sizes can differ; later full prompt lengths are
not guaranteed equal. No code or packet is silently truncated on overflow.

There are 446 complete own initial packets. For the other 16 tasks the saved
own feedback is absent, so the initial irrelevant block is absent too. The wrong
arm still receives its historical donor packet. Reports stratify successes by
initial own-packet availability. Later correct feedback can become available.

One novel is a specific control, not evidence about all unrelated text. Its
format also differs from the JSON solver blocks. Results cannot fully separate
length, structure, domain priming and semantic relevance.

## Files to update on the cluster

- `feedback_controls/`
- `scripts/submit_solver_needs_feedback_controls.sh`
- `scripts/slurm/solver_needs_feedback_controls.slurm`
- `scripts/report_solver_needs_feedback_controls.sh`
- **The complete locally prepared `data/solver-needs-feedback-controls462/`**
- Keep existing shared dependencies (`shuffled_internals/`, `baseline/`,
  `solver_needs_study/`, `repair_study/`, `diagnostics/`) synchronized. Do not
  change fingerprinted source while any related experiment is running.

No historical ZIPs need to be copied and no initial Verus/replay preparation
needs repeating on the cluster. New correct-arm repairs collect/replay feedback;
the wrong and literary arms never capture recipient SMT queries.

## Submit three independent A100 jobs

From the cluster repository root:

```bash
bash scripts/submit_solver_needs_feedback_controls.sh
```

All three can run simultaneously if the scheduler can allocate the three A100s.
There are no dependencies between them and no node is pinned. A submission TSV
in `logs/` records each job ID and arm. `FEEDBACK_RAM=42G` and
`FEEDBACK_TIME=3-00:00:00` can override RAM/time if desired and allowed by Slurm.
Default RAM is 64G per job, separate from GPU VRAM.

Check progress:

```bash
squeue -u "$USER" -o "%.18i %.25j %.10T %.12M %.35R"
```

Each arm writes to its own directory and lock. If interrupted, after that arm's
previous job has stopped, resume only that arm:

```bash
bash scripts/submit_solver_needs_feedback_controls.sh --arm wrong
```

Use `correct` or `irrelevant` for the other arms. Completed tasks and saved
responses are reused. Do not run concurrent writers for the same arm/output.

## Reports

Per-arm files:

```text
results/solver-needs-feedback-controls462-seed20261205/correct/comparison.md
results/solver-needs-feedback-controls462-seed20261205/wrong/comparison.md
results/solver-needs-feedback-controls462-seed20261205/irrelevant/comparison.md
```

Aggregate saved records at any time, without GPU, model or solver:

```bash
bash scripts/report_solver_needs_feedback_controls.sh
```

This writes the parent `comparison.md` and `comparison.json`, including curves,
categories, missing IDs, successes, pair membership, and availability strata.
Per-attempt requests, responses, applied actions, verification and exposure are
saved. Raw verifier error labels may overlap rejected/no-effect edits, matching
the historical acceptance policy; null verification errors are not alone proof
of an accepted successful proposal.

## Optional local rebuild

The default input folder must contain the downloaded raw book file before
preparation. Partial generated cases/prose from an interrupted preparation may
be deterministically regenerated; other unknown files are rejected. The two historical prepared wrong input folders must
also be available locally. With the existing tokenizer dependency:

```bash
python3 -m feedback_controls.study prepare
python3 -m feedback_controls.study check
```

Preparation never invokes an LLM, Verus or Z3. Tests simulate inference/verifiers
to check seed/resume, capture policy, refreshed versus frozen blocks and prose
token matching. Actual GPU/native execution is left for the cluster.

Completed local preparation: 462 cases, 446 own initial packets, 1,372 frozen
input files, approximately 115.42 MiB. Maximum initial correct-vs-prose prompt
length difference: 2 tokens. Maximum initial input plus output reservation:
56,713 tokens, below 61,440. All frozen hashes passed validation. Independent
native tokenization of three representative tasks (all three arms each) matched
the stored measurements. Ten new/historical control tests and syntax checks for
the three Bash scripts passed. No GPU inference was executed locally.
