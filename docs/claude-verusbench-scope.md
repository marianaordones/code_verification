# Claude: resistant VerusBench candidates, C versus G

This is a new experiment; it does not resume or overwrite earlier model runs.
The approved previous snapshot has 149 eligible programs: 124 solved with
internals, 121 without, and 119 solved by both. The union of previous failures
contains **30 programs**: 23 failed in both arms, five only without internals,
and two only with internals. The original `misc_havoc_inline_post` remains
ineligible. Selection is outcome-dependent; these results describe this
resistant subset, not an unbiased estimate for the full benchmark.

The initial state is the saved shared first candidate for 22 programs. Eight
programs instead use their saved original unverified source: the first proposed
candidate was invalid or had compilation errors without a usable SMT query.
Both new arms always start from exactly the same bytes. The fallback IDs are
`cloverbench_two_sum`, `mbpp_task_id_798`, `cloverbench_all_digits_strong`,
`misc_deduplicate`, `mbpp_task_id_431`, `mbpp_task_id_69`, `mbpp_task_id_3`, and
`mbpp_task_id_576`. No new common first proposal is generated.

## Fixed protocol

| Setting | C | G |
|---|---|---|
| Model / effort | Sonnet 4.6 / Low | Same |
| Base internals | Up to 24,576 tokens, 50 groups × 3 instances | Identical common packet |
| Complement | Up to 16,384 tokens | Identical common packet |
| Scope X | Withheld | Up to 16,384 tokens |
| Scope Y | Withheld | Up to 8,192 tokens |
| New proposals | Two, numbered 2 and 3 | Two, numbered 2 and 3 |
| Output budget | 8,192 tokens including thinking | Same |
| Local inference timeout | 120 seconds per proposal | Same |
| Prompt + output planning budget | 98,304 tokens | Same |

These input budgets use the existing pinned Qwen tokenizer as a reproducible
approximation, not Claude's exact token count. The common packet uses lossless
string references. Caps are maxima, not guaranteed exposure. Actual prompts,
raw artifacts, exposure counts, omitted items and hashes are saved. The first
new request has the same program, diagnostic history and common packet in both
arms; G only adds Scope. After different edits, the trajectories may diverge.

The complement summarizes observed group counts and selects relevant input
quantifiers without observed callback events. Absence is not treated as proof
of non-instantiation when collection or input inventory is incomplete. Scope X
contains native quantifier profiles, sampled matches/instances and bounded
dependency neighborhoods. Scope Y contains available native proof derivations
and their closed dependencies. Native frame IDs are kept, but frame lifecycle
is not reconstructed. Hypotheses and proof records are diagnostic evidence,
not facts that the proposed source may assume.

Up to three saved SAT/UNKNOWN queries are replayed. Base and Scope use separate
diagnostic replays, and only result-concordant data are exposed. These are not
the original verifier search. Scope terms can be abbreviated (4,096 bytes and
AST depth 12); this is explicit in the prompt and metadata. The exporter first
allows 30 seconds for full processing and, on a processing resource stop,
allows a further 60 seconds without behaviour analysis. Missing analysis is
recorded. Local collector/exporter processes have 4 GiB address-space and
64 MiB file-size limits. Native selection is bounded to 256 profiles,
three instances per quantifier, 4,096 graph edges, 256 proof roots,
128 steps per closure and 2,048 exported proof steps. Further prompt selection
may omit more items. No synthetic graph edges or proof dependencies are added.

Every structurally admissible repair is checked by Lynette and whole-file
Verus. The executable implementation and contracts must be preserved. Empty,
invalid, unchanged or rejected responses and model resource stops consume a
proposal. A rejected edit keeps the previous valid state and evidence and adds
the rejection feedback to the next prompt. An admissible failed edit supplies
new captured verifier queries for collection. Successful arms stop early.

## Installation and preparation in WSL

Use the isolated checkout already created at
`/home/mariorso/projects/code_verification-claude-scope`. It reuses the original
checkout's Python environment and verifier binaries, and reads old results
without changing them. The pinned native exporter has already been built and
self-tested there. Its source is separate from the open-model exporter.

```bash
cd ~/projects/code_verification-claude-scope
bash scripts/run_claude_scope.sh prepare
```

Preparation runs local collection only: it does **not** call Claude. It freezes
the 30 selected IDs, source hashes, starting candidates, queries, tools, code
and packets. Progress prints `COLLECT`, `EXPORT`, and `PREPARED`. Existing
finished collection is reused. The command must finish all 30 before `run`.
Inspect initial coverage and generate the initial report:

```bash
cat results/verusbench-claude-scope-resistant30-v1/coverage.json
bash scripts/run_claude_scope.sh report
cat results/verusbench-claude-scope-resistant30-v1/comparison.md
```

If setting up the exporter again is necessary, use
`bash scripts/setup_claude_scope.sh` **before preparing a study**. Changing
frozen code/configuration/tools requires a new study directory; it does not
silently mutate an existing experiment. A different directory can be supplied
as `--study results/another-name` on every command.

## Run one paired task, then the rest

The following commands call Claude using the existing logged-in CLI account.
They do not use an API key or enable paid extra usage. Check the account's
subscription allowance before running; a time window is not a guaranteed
number of calls.

```bash
cd ~/projects/code_verification-claude-scope
bash scripts/run_claude_scope.sh run --max-tasks 1
bash scripts/run_claude_scope.sh report
cat results/verusbench-claude-scope-resistant30-v1/comparison.md
```

One paired task costs at most four new model calls. If its recorded prompts,
coverage and outcomes look correct, complete or resume the experiment with:

```bash
bash scripts/run_claude_scope.sh run
```

All 30 tasks require at most 120 model calls, fewer when successful. Arm order
alternates between tasks. Saved responses are reused; completed proposals are
not automatically repeated. For a particular selected ID use `run --task ID`.

A CLI failure without a saved response blocks automatic reissue so that an
interrupted request is not charged twice. After the subscription allowance
resets, this explicit command only archives proven zero-usage quota rejections:

```bash
bash scripts/run_claude_scope.sh release-quota
bash scripts/run_claude_scope.sh run
```

Other infrastructure failures require inspection of the saved
`claude-call.json`, stream/error logs and request; they are not silently
converted to failed proofs or retried. The 120-second local deadline stops the
local process and is not a precise server-side consumption ceiling.

Reports in `comparison.md` and `comparison.json` give cumulative successes
after the first and second new repairs, exclusive wins, resource stops,
available usage counts and actual Scope exposure. Raw evidence and provenance
are retained per input and proposal. The new successes must not be added
directly to 124/121 as if all arms had followed the old protocol.
