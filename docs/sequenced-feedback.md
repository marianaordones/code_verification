# Three-arm standardized feedback trajectories

Run from the cluster repository root:

```bash
bash scripts/prepare_sequenced_feedback.sh
bash scripts/submit_sequenced_feedback.sh
```

Preparation reads existing `data/solver-needs-feedback-controls462` and the
completed `results/solver-needs-feedback-controls462-seed20261205/correct` run.
No inference, solver, tokenizer download or GPU is used. Alternative history:

```bash
bash scripts/prepare_sequenced_feedback.sh --history results/OTHER_COMPLETED_CONTROLS
```

It freezes cases, initial packets, donor trajectories, mappings, original source
hashes and code hashes under `data/solver-needs-sequenced-feedback462`. No
reference solutions or task-specific probe answers are used. Existing original
results are never modified. Preparation must finish before submission. A partial
preparation must be preserved and replaced by a fresh directory, not resumed
silently. Do not change code between preparation/submission or during the jobs.

Submission launches three GPU jobs, one L40S per arm, high_performance/QoS high,
8 CPUs, 64G RAM, 48h. EVAL_RAM/EVAL_TIME override RAM/time. A fourth CPU-only
report job runs after the three GPU jobs end, including on failure. It does not
reserve a fourth GPU.

Arms: `correct`, `wrong_same`, `wrong_different`. All 462 initial candidates,
diagnostics, instructions, parsing, checked catalogue, explicit NLA permission,
native tools, 3 TOTAL proposals, 60k total context and 4096 output budget follow
the previous untuned 14B feedback-control evaluator. The required response keys
remain `mechanism`, `statements`, `law`, `nla` in every arm; this is not multi-edit.
Base24k + complement16k is retained. The historical system prompt's FOUR-proposal
wording is corrected to THREE identically in ALL arms and recorded as a prompt
revision. Otherwise the inherited task/internals instructions are unchanged.

Correct uses its own initial packet and recomputes diagnostic feedback for the
current candidate before proposals 2 and 3. Wrong arms receive only the packet
corresponding to proposal 1/2/3 from ONE donor's SAVED correct-run trajectory.
If a later packet is absent or has no query evidence, use the latest earlier
usable packet, never one from a future proposal. Donors must initially have base
and complement available, and differ in source-program family and tokenized code.
Their paper category must match/differ respectively; labels are never exposed.
Later packets may have partial content. Equal available packets may naturally
repeat even without a missing-event fallback; exposure.json preserves the evidence.

The new seed is 20261209, stored consistently in config and manifest. Sampling
seed is config.seed + proposal number, shared across arms (as in the previous
runner). The vLLM engine's initialization seed remains the existing 20261018;
individual SamplingParams seeds control each generation. There is no claim of
independent task seeds. Donor mappings are seeded and balance reuse greedily,
not uniform alternative-category sampling. Donor trajectories are a fixed
historical sample and do NOT respond to the recipient's edits. Token sizes and
source operations are not matched between arms. Thus this controls changing
feedback versus fixed feedback, but does not make the wrong trajectory adaptive.

Results are under `results/solver-needs-sequenced-feedback462-seed20261209`.
Each arm has `comparison.json/md`, `identity.json`, and task/attempt records.
Parent comparison.json/md combines all three, including partial coverage.
JSON summaries include fallback counts by proposal, paper-category successes,
NLA/law selections per attempt, token/verification/inference/refresh costs and
solved IDs. Request/exposure files record donor, selected source proposal and
fallback reason. Fallback means a missing/lacking-evidence packet was replaced;
it is not a claim that the content was semantically different between all steps.

To resume, repeat the submitter or select one unfinished arm:

```bash
bash scripts/submit_sequenced_feedback.sh --arm wrong_same
```

No new inference for completed tasks/proposals. Changing code, tools or packets
requires new output/preparation, not bypassing provenance checks.

## Repeat with different donors only

Do not modify the existing runner or preparation. To isolate donor assignment
from model sampling, use the new CPU-only remapper:

```bash
bash scripts/prepare_sequenced_feedback_remap.sh
bash scripts/submit_sequenced_feedback_remap.sh
```

It copies the original frozen preparation into
`data/solver-needs-sequenced-feedback462-donors2`, retaining prompts, generation
seed 20261209, configuration, candidates, packets and donor trajectories.
Only assignments change, using donor seed 20261210. Every recipient receives a
different donor than in the source preparation, still respecting source-family,
code and paper-category constraints. Both wrong arms run again on L40S, in
`results/solver-needs-sequenced-feedback462-seed20261209-donors2`.
There is no new correct-arm inference; use the original correct result.
Report jobs are CPU-only and may display correct as missing in the NEW output;
this is intentional. They must not credit original correct records as rerun data.

For another mapping, specify a new preparation output and donor seed, then use
the original submitter with matching --inputs/--output/--arm for each wrong arm.
Never reuse an output containing old inference with a different mapping.

### Third donor selection

```bash
bash scripts/prepare_sequenced_feedback_donors3.sh
bash scripts/submit_sequenced_feedback_donors3.sh
```

Update `scripts/remap_sequenced_feedback.py` and the two donors3 shell scripts.
Only the remapping helper changes; the evaluated runner and its implementation
fingerprints remain unchanged. Source files/configuration are checked against
both prior preparations. Donor seed is 20261211; model generation seed remains
20261209. For every recipient, exclude its donors from BOTH the original and
donors2 mappings. Inputs and results use donors3 suffixes. Two independent L40S
jobs retain all prior evaluation settings. No new correct run is submitted.
CPU-only report jobs may show correct as missing because it is intentionally not
executed in this new directory; use the original 131-success correct run as the
shared reference, not as a newly executed result.
