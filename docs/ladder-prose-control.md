# Natural-language length control

`prose_A3` substitutes nontechnical passages from Jane Austen's *Pride and
Prejudice* for the historical A3 packet. The conventional prompt, action schema,
localized evaluator, NLA/catalogue permissions and generation settings are
inherited unchanged from the prepared ladder controls. No reference packet is
sent to the model. This is a natural-prose control, not semantically empty text.

The three seeds are 20261018, 20261228 and 20270115. Preparation copies the
existing control inputs, without inference or replay. Each proposal uses its
own task's historical A3 trajectory as the length reference, repeating the latest
available earlier packet when necessary. The complete prompt is fitted to the
existing context/output reservation. Book tokens are cached once per process;
deterministic contiguous excerpts vary by seed, task and proposal. Up to twelve
full-prompt checks adjust the excerpt. Any mismatch is recorded, not hidden.

Required cluster files:

- `results/solver-needs-ladder-controls462/inputs/` (already prepared).
- `data/solver-needs-feedback-controls462/pride-and-prejudice-source.txt` (same
  Gutenberg edition used in the earlier irrelevant-text control).

Submit preparation, three GPU jobs, and a dependent report:

```bash
bash scripts/submit_ladder_prose.sh --gpu L40S --qos high
```

Each GPU job requests 48G RAM, eight CPUs, one GPU and two days. `--gpu A100`,
`--qos low`, `--seed 20261018`, `--book PATH`, `--source PATH`, `--output PATH`
and `EVAL_RAM=64G` are supported. Preparation and reporting use CPU only.

Resume a prepared run (preserves completed attempts):

```bash
bash scripts/submit_ladder_prose.sh --stage run --seed 20261018 --gpu L40S --qos high
```

Outputs default to `results/solver-needs-ladder-prose462`, separate from dots.
`context-budget.json` records `prose_target_tokens`, `input_tokens_after`,
`prose_delta_tokens`, `length_match_within_8_tokens`, excerpt offsets and check
count. `prose-selection.json` records the source proposal and fallback. Review
these along with truncation and inference times: natural prose does not guarantee
short responses. The old dots and wrong-control implementation is unchanged.
