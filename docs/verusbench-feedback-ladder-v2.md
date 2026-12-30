# VerusBench ladder v2: historical prompts with the new internals guide

```bash
bash scripts/submit_verusbench_ladder_v2.sh --gpu L40S --qos low
```

Three seeds (20261018, 20261228, 20270115), 150 tasks, untuned 14B. One GPU job
per seed runs A0/A1/A3 sequentially with one shared full-file first proposal per
task, then at most two multi-edit repairs per arm. Each GPU job requests one
selected L40S/A100, eight CPUs and 48G RAM. Total context 65,536, output 4,096.
`--gpu A100`, `--qos high`, `--seed`, `--reference` and `--output` are supported.

Generation now calls the existing `baseline.prompts.build_messages(version='v4')`
without rewriting its instructions or user template. Repairs retain the exact
`prompts/safe-multiedit.txt` instructions and the historical multiedit user layout.
The old solver guide is replaced by the current feedback-ladder guide, changing
only its four-field response instruction to refer to the edits object. A0/A1/A3
share that repair prompt. The existing multiedit editor, preservation gate,
VerusBench verifier bundle, feedback builder and selector are retained.
No catalogue/global NLA action is added. This version does not claim to fix or
explain historical parser rejections; it restores prompt comparability.

New default output: `results/verusbench-feedback-ladder150-v2`. The prior runner,
launcher and results are untouched. Do not reuse the prior output for v2.
The frozen manifest includes prompt hashes/templates; `prompts/` contains rendered
system prompts. Initial results now record token counts, truncation and no-effect
comparisons using program lexer tokens. `comparison.json` includes an
`initial_generation` section counted once per seed, plus arm-level repair totals.

Resume a prepared seed:

```bash
bash scripts/submit_verusbench_ladder_v2.sh --stage run --seed 20261018 --gpu L40S --qos low
```

Existing runtime setup still needs writable scratch for model IPC. A node with
full `/tmp` and `/var/tmp` cannot run evaluation until space/inodes are available
or a working node-local directory is supplied through `CLUSTER_IPC_TMP`.
