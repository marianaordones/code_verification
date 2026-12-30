# VerusBench A0/A1/A3

Untuned Qwen2.5-Coder-14B-Instruct, official 150-task inventory, seeds 20261018,
20261228 and 20270115. Each seed generates one full-file first proposal per task,
shared by A0/A1/A3. Failed candidates passing preservation receive up to two
multi-edit repairs per arm. Initial rejections and unavailable editor sites are
recorded separately. Initial successes are shared credits, not three physical calls.

The common repair prompt uses the ladder feedback explanation verbatim except
for the response-format instruction. Solver Needs' missing-assertion slot and
law/NLA actions are replaced by the existing VerusBench multi-edit instructions.
There is no catalogue or global NLA toggle here; checked nonlinear_arith proof
blocks are possible. Output is an edits-only JSON object. Contracts and
executable code must pass the existing SAFE preservation gate.

A0 withholds internals; A1 exposes query metadata and merged statistics; A3 adds
up to 50 groups with profiles and three callback samples per group. Both use the
existing ladder builder/selector and concordant replay collectors. Shared failure
evidence is cached once; subsequent accepted edits receive fresh evidence. Invalid
edits leave the current candidate and cached evidence unchanged. The prompt is
identical across arms. Total context 65,536, output reservation 4,096; internals
are trimmed on overflow without cutting program/diagnostics.

The existing Solver Needs ladder input manifest supplies model revision,
sampling and collection parameters; it supplies no Solver Needs tasks or hints.
The reference default is `results/solver-needs-feedback-ladder462/inputs/manifest.json`.
VerusBench uses its staged native tool bundle, not Solver Needs' verifier.

```bash
bash scripts/submit_verusbench_ladder.sh --gpu L40S --qos low
```

Select `--gpu A100`, `--qos high`, `--output PATH`, or `--reference PATH` as
needed. CPU preparation is followed by three GPU jobs, one per seed, and a final
CPU report. Each GPU job requests exactly 48G RAM, eight CPUs and one GPU for
two days. Arms run sequentially inside each seed job to share the model and
initial generation. Existing runtime/native/Scope caches are reused.

Resume after interruption without repeating preparation or completed proposals:

```bash
bash scripts/submit_verusbench_ladder.sh --stage run --seed 20261018 --gpu L40S --qos low
```

Output: `results/verusbench-feedback-ladder150`. `comparison.md/json` report
initial successes, cumulative successes through proposals 2/3, eligible/rejected
counts, recorded outcomes and exposure. Every proposal saves requests, responses,
integrity and verification evidence; repair exposure files contain context audits.
No model inference or native tool execution was performed in local validation.
