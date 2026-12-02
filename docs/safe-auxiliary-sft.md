# SAFE multi-edit with matching and instantiation exercises

## Scope

Start a new QLoRA adapter from the base Qwen2.5-Coder-14B-Instruct. Preserve the
4,481 training and 216 validation multi-edit repair rows supplied in
`data/sft-local-multiedit-v1`. Their messages, internals and JSON targets remain
unchanged. No original generation rows are added by this export.

Add two auxiliary tasks: explicit simultaneous quantifier instantiation and
finite trigger matching modulo supplied equalities. The formulas/triggers come
only from these repairs' saved internals. Ground terms, equalities and explicit
substitutions are constructed exercises, NOT reconstructed observed events.
No callback binding order is interpreted as a variable-name mapping.

The source export does not contain full SMT declarations. The generator builds a
minimal monomorphic signature from the supported formula structure. Unresolved
type variables become explicitly declared abstract `Aux$Type` sorts, rather than
guessed concrete types. This is a constructed, well-typed exercise context, not a claim
to have recovered the original solver's complete symbol signature.

## Build in WSL

Open the repository in WSL, for example:

```bash
cd '/mnt/c/Users/mario/OneDrive - csr.ufmg.br/Documents/GitHub/code_verification'
bash scripts/build_safe_auxiliary_wsl.sh
```

The script uses `python3` (or `PYTHON_BIN=/absolute/path/to/python`), requiring
`z3-solver==4.12.5.0` in that interpreter. If needed it installs only
`tokenizers==0.21.1` into `.cluster/aux-python` using pip; no venv/ensurepip,
Torch, CUDA or Verus installation is needed. It downloads the pinned model's
`tokenizer.json` only, not the model weights. Existing files are reused offline.
If pip is unavailable, use the Python environment where pip/tokenizers are
installed, or install tokenizers into that environment first.

To select another source/output:

```bash
bash scripts/build_safe_auxiliary_wsl.sh \
  --source data/sft-local-multiedit-v1 \
  --output data/sft-multiedit-aux-v2
```

For an optional small check, use a separate output:

```bash
bash scripts/build_safe_auxiliary_wsl.sh \
  --limit 20 --output data/sft-multiedit-aux-pilot
```

Output must be empty. Do not use a pilot for the full training. The generator
does not resume a partial build; choose another output after a failed build.
Avoid editing code while exporting or between export and training; owning
implementation hashes are checked. Moving the exported folder to Linux is fine.

Defaults: at most two examples PER TASK per repair, at most 24 per task per
normalized formula per split, 2,048 tokens per auxiliary example. Some repairs
have no usable quantifiers, so these are upper limits. All repairs remain.
`--per-repair`, `--per-formula`, `--aux-max-tokens` and `--seed` are recorded.
Repair token share is measured, and a warning appears below 70% of full-sequence
tokens. This is not a claim that gradient contribution is proportional to that
share. The mixed export generally costs more than a repair-only epoch.

## Files and validation

- `train.jsonl`, `validation.jsonl`: complete mixed datasets for training.
- `train-auxiliary.jsonl`, `validation-auxiliary.jsonl`: auxiliary-only views.
- `manifest.json`: hashes, settings, counts, token totals, omissions and warnings.
- `report.md`, `examples.json`: readable inputs and supervised targets.
- `formula-audit.jsonl`: unsupported formula signatures and rejection reasons.

The source file hashes and family split are verified. Differences between current
editor code and historical conversion hashes are reported; the export preserves
historical repair messages and does not re-convert or silently update their sites.
Token measurements use plain Qwen2.5 chat serialization. Source hashes are checked;
the first eight repairs per split calibrate against saved prompt/full counts and
the remaining unchanged repairs reuse their original counts for speed. All new
auxiliaries are measured. `--recheck-repair-tokens` retokenizes every repair if
desired; the trainer also checks actual lengths for every example. No silent truncation:
all examples fit 32,768 total tokens and the repair protocol reserves 4,096 output.

Supported auxiliary fragment: universal first-order formulas, 1--8 outer
variables, atomic sorts, supported integer/Boolean operators and monomorphic
uninterpreted functions. `let` is expanded with proper simultaneous scoping.
Nested quantifiers, compound sorts, inconsistent signatures and oversized examples
are omitted, not guessed. Repair rows containing them are still kept unchanged.

Instantiation is checked using Z3 typed parsing and de-Bruijn substitution,
compared against independent structural simultaneous substitution; the target
must survive an AST serialization roundtrip. Matching uses a complete bounded
congruence-closure matcher over the provided finite term set and subterms.
Direct, equality-mediated and negative cases are included. Multi-patterns must
match together with a consistent binding. Exhausting the search bound rejects
the example, rather than labelling it negative. No arithmetic deduction, MBQI
or Z3 scheduling claims are made. No solver `check()` or Verus is run.

Families keep the source split. Before export, 10% (at least two when available)
of usable validation formulas are reserved for auxiliary validation and excluded
from training auxiliaries. A formula used in training auxiliaries is not
used in auxiliary validation. This can substantially reduce auxiliary validation;
the unchanged repair validation still includes all 216 examples. Original repair
inputs can share generic library formulas across splits; the new exclusion does
not claim to eliminate such pre-existing overlap. No benchmark examples are mined
for auxiliary targets; prior contamination filtering is inherited, not rerun.

## Train on the cluster when ready

Copy the complete exported folder plus `auxiliary_sft/`, the new trainer wrapper
and launchers to the cluster. Do not use an old adapter as initialization.

Portability fix (December 2): for the previously generated Windows export, also
copy the updated `data/sft-multiedit-aux-v2/manifest.json`. No JSONL regeneration
is needed. The updated manifest records the old manifest hash and this migration;
training data hashes remain unchanged. Paths now use `/`, the reader also accepts
old `\` separators, and code-only CRLF/LF differences have a separate canonical
hash. Actual code changes and all data hash mismatches still fail validation.

Before submission, run this CPU-only check (no special environment needed):

```bash
bash scripts/check_safe_auxiliary.sh data/sft-multiedit-aux-v2
```

The submitter and batch job also repeat this preflight before loading the model.
It checks code/data fingerprints, file existence, all JSONL rows and target
formats, saved token budgets, counts and train/validation family/formula overlap.
The trainer subsequently re-tokenizes every row before loading model weights.
For an existing export with an old code mismatch, copy the matching updated
manifest and code; do not simply refresh hashes on the cluster.

```bash
bash scripts/submit_safe_auxiliary_sft.sh smoke \
  --data data/sft-multiedit-aux-v2 --output results/safe-aux-sft-smoke-v1
```

After the smoke job succeeds:

```bash
bash scripts/submit_safe_auxiliary_sft.sh train \
  --data data/sft-multiedit-aux-v2 --output results/safe-aux-sft-v1
```

Defaults: one A100 on high_performance, QoS high, no nodelist, 64 GB host memory.
`SFT_GPU_TYPE`, `SFT_TIME` override resources. The existing assistant-only QLoRA
trainer is reused: one epoch, 32,768 context, no truncation/packing. The smoke job
does not certify a full training or its scientific effect. Mixed validation loss
must not be compared directly with repair-only validation loss. Evaluate actual
proof repair with/without internals after training, and score auxiliary tasks
separately before claiming transfer.
