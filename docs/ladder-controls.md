# Wrong feedback and dots controls

Five conditions, each on 462 frozen cases and seeds 20261018, 20261228, 20270115: `wrong_same_A1`, `wrong_same_A3`, `wrong_different_A1`, `wrong_different_A3`, `dots_A3`.

```bash
bash scripts/submit_ladder_controls.sh --gpu L40S --qos high
```

Default allocation: one GPU, 48G system RAM, eight CPUs per inference job. Preparation copies saved inputs and exposure packets on CPU (4G). Fifteen GPU jobs and a final report are submitted with dependencies. GPU concurrency depends on cluster policy. A100 and QoS low are also supported. Set `EVAL_RAM` to override RAM.

Inputs: `results/solver-needs-feedback-ladder462` and `results/solver-needs-feedback-ladder462-seed20270115`. Both must contain completed A1/A3 runs, individual exposure records and frozen inputs. Override with `--source` and `--third-source`. Output defaults to `results/solver-needs-ladder-controls462`. Original results are preserved.

The original system prompt, conventional template, localized actions, NLA/catalogue permissions, acceptance, seeds, 64k context and 4096 output reserve are reused. Every proposal is generated afresh. Wrong packets come entirely from one other-program donor, chosen deterministically per seed and target. Same/different category selection uses hidden paper labels. Same donor mappings are used for A1 and A3. Each package follows its own historical A1/A3 donor trajectory. Selection takes the latest usable saved packet at or before the requested proposal; the last available packet repeats when needed. It never borrows a future proposal. Donors require a usable first packet in both packages. This availability restriction and nonuniform donor reuse should be considered when interpreting results.

`donor-selection.json` records donor, reference proposal and repetition for every target attempt. Source packet paths/hashes and all donor maps are frozen under `inputs/`. Donor provenance/category is not added to the model prompt. No diagnostic replay of the target is used for feedback; verification and query capture retain the existing evaluator.

Dots contain only repeated ASCII periods inside the conventional additional-context wrapper. Their full prompt length is matched to the target's saved historical A3 packet, fitted to the CURRENT program/diagnostics/history. Matching counts tokenized messages, including wrapper overhead; `context-budget.json` records target, actual length and difference. Historical A3 trajectories use latest-prior fallback as well. Thus this is a length control for A3, not a length-matched A1 control. Repetitive punctuation tests this particular filler, not every possible effect of irrelevant content. Prompt instructions are identical; the optional data block differs.

Resume one condition/seed:

```bash
bash scripts/submit_ladder_controls.sh --stage run --arm wrong_same_A3 --seed 20270115 --gpu L40S --qos high
```

Offline analysis, including mechanism predictions and mean error proportions:

```bash
bash scripts/submit_feedback_ladder_analysis.sh --qos low --studies results/solver-needs-feedback-ladder462 results/solver-needs-feedback-ladder462-seed20270115 results/solver-needs-ladder-controls462 --output analysis/ladder-controls
```

Use the updated analyzer that discovers arm names dynamically. Missing raw responses cannot provide mechanism agreement. Comparison to historical correct A1/A3 is not a newly run concurrent correct control. Across three seeds both generation and donor assignment vary; this does not isolate donor variability alone.
