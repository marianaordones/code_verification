# Wrong internals: remaining 362

Same protocol as the first-100 wrong-internals experiment: untuned
Qwen2.5-Coder-14B-Instruct, three proposals, 61,440 context tokens, 4,096
output tokens, base24k 50x3 + complement16k from the same OTHER program.
The donor packet is frozen across all proposals; only the recipient's ordinary
diagnostics/history are updated. No recipient SMT capture or replay is run.
Checked catalogue laws and explicit NLA activation remain available.

Selection is exactly `configs/solver-needs-tasks-remaining362.json`, disjoint
from the frozen first 100. Donors come from complete initial packets in the
historical remaining-362 study, excluding the same source family and identical
tokenized candidates. Mapping seed remains 20261202; inference uses historical
seed + proposal number. Assignment balances reuse and approximately matches
packet sizes subject to context fit. This is not exact token matching.

Local preparation retained 356 complete donor packets for 362 recipients:
350 donors are used once and six twice. Initial prompts contain 10,115–52,429
tokens, plus 4,096 reserved output tokens, within the 61,440-token context.
Prepared inputs total approximately 50.77 MiB. All 362 input records and their
frozen file hashes passed the local check; no GPU inference or Verus was run.

## Submit from the cluster repository root

Update/copy:

- `wrong_internals_remaining/`
- `shuffled_internals/` (keep the existing first-100 version)
- `configs/solver-needs-tasks100.json` and `configs/solver-needs-tasks-remaining362.json`
- `scripts/submit_solver_needs_wrong_internals_remaining.sh`
- `scripts/slurm/solver_needs_wrong_internals_remaining.slurm`
- the complete prepared `data/solver-needs-shuffled-internals362/` directory

```bash
bash scripts/submit_solver_needs_wrong_internals_remaining.sh
```

One L40S, partition high_performance, QoS high, 42G host RAM, 24 hours.
Override time if needed with `WRONG_TIME=2-00:00:00` before the command,
subject to the cluster's policy. No node is fixed.

Results: `results/solver-needs-qwen14b-wrong-internals362/comparison.md`
and `comparison.json`. To resume after the job stops, submit the same command;
completed tasks and saved responses are reused. Do not update fingerprinted
code while queued/running. Preparation is separate and refuses nonempty inputs.

Historical correct-internals result is 98/362, versus 33/100 for the first batch.
This is a historical comparison, not a new paired correct-internals control.
Historical correct feedback was refreshed after repair, unlike frozen donors.
Reports stratify by availability of the recipient's original initial packet.
The total historical correct-internals result across both batches is 131/462.

## Optional rebuild (not needed with prepared data)

On a Python environment with the project's dependencies/tokenizers:

```bash
python3 -m wrong_internals_remaining.study prepare \
  --source /path/to/completed/remaining362/study \
  --inputs data/solver-needs-shuffled-internals362
```

`--source` also accepts the historical completed ZIP. No model weights, GPU,
Verus execution or Z3 replay are needed for preparation.
