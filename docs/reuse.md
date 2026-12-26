# Reusing the prompt and solver extraction

The prompt and API extraction are useful independently of the full benchmark runner. A GPU and model weights are unnecessary for the examples below. Linux/WSL is recommended; Verus traffic capture uses Linux executable wrappers.

## 1. Install the lightweight extraction dependency

From a clone of this repository, preferably inside an existing virtual environment:

```bash
python -m pip install -e ".[solver]"
python -m diagnostics.z3_internals selftest
```

The replay implementation intentionally requires **`z3-solver==4.12.5.0`**. Its library is a separate installation from the Verus backend executable; their identities and roles must not be conflated. See `requirements-*.txt` for the larger, separately pinned GPU/training environments.

Use an **editable checkout**: research pipelines also read repository-relative configurations and assets. This guide does not require installing vLLM, downloading a model, or submitting Slurm jobs.

## 2. Extract statistics and callback events from one saved query

```bash
python -m diagnostics.z3_internals worker \
  --query examples/quantified.smt2 \
  --output results/example-internals \
  --timeout-ms 5000
```

Replace the example with an SMT-LIB file containing a single supported plain `check-sat` and its required declarations/assertions. The extractor reports unsupported forms rather than approximating their meaning.

The output includes:

- `report.json`: library identity, input hash, replay outcome, statistics, event counts and collection errors.
- `instantiations.jsonl`: bounded callback samples containing `quantifier_smt`, `binding_terms_callback_order`, and `clause_literals_smt`.

The result is **diagnostic replay evidence**, not the original search or a proof certificate. Clause literals describe a disjunction, not independent established facts. Callback term order is not a verified mapping to source variable names. Limits and missing samples must remain visible in downstream uses.

[`repair_study/worker.py`](../repair_study/worker.py) adds a relevance-ranked reservoir and optional input-formula inventory. [`feedback_diagnostics/collect.py`](../feedback_diagnostics/collect.py) combines callback evidence with the separately instrumented trace/Scope path. The [Scope exporter](../tools/smt_scope_ablation_export/) and [`scripts/cluster/setup_scope_ablation.sh`](../scripts/cluster/setup_scope_ablation.sh) show the pinned native integration; Scope is not required for this lightweight example.

## 3. Capture queries from a Verus program

With an appropriate Verus installation and its compatible Z3 executable available on Linux/WSL:

```bash
export VERUS_BIN=/absolute/path/to/verus
export Z3_BIN=/absolute/path/to/z3
export Z3_PROBE_WORK="$(mktemp -d /tmp/verus-capture.XXXXXXXX)"

python -m diagnostics.z3_probe run \
  --source /absolute/path/to/program.rs \
  --output results/query-capture \
  --max-queries 3
```

Use a new empty output directory and executable local scratch. The probe captures original traffic and performs separate diagnostic replays. Inspect its top-level report and per-query folders; this exploratory probe exports more information than the compact model-facing package. A frontend error may legitimately produce no SMT queries. This is a capability probe, not the benchmark success-rate evaluator.

Do not substitute a different Verus version into a benchmark run without recording it and revalidating compatibility. The [cluster guide](cluster.md) and [study guide](feedback-ladder-six-arms.md) describe native-tool staging.

## 4. Reuse the prompt and packet format

The current [shared system prompt](../feedback_ladder/prompts/system.txt) explains the task, allowed edits, explicit NLA option, checked law catalogue and optional feedback fields. It can also serve as a reference when adapting the evidence to another model or verifier.

The prompt expects the study's proof-editing slot, current diagnostics, action settings and checked catalogue. Adapt those interfaces consistently if your editor differs; preserve the distinction between diagnostic evidence and verified source facts.

The [illustrative packet](../examples/solver-feedback/packet.json) shows the compact `base`/`complement` representation. Its values are synthetic, not a measured run. The actual format is constructed in [`feedback_ladder/packets.py`](../feedback_ladder/packets.py): statistics per query, metrics per formula, optional behaviour labels, sampled instantiations and an optional input-formula complement.

[`feedback_ladder/budget.py`](../feedback_ladder/budget.py) demonstrates whole-item reductions with an output-token reservation. It preserves program/diagnostic text and records omissions instead of slicing SMT formulas or JSON objects. Reuse its auditing approach when changing context sizes.

## 5. Full controlled evaluations

The [six-arm study](feedback-ladder-six-arms.md) provides executable Slurm scripts for frozen Solver Needs inputs, shared prompts and multiple seeds. These require benchmark preparation, native tools and GPU inference beyond the minimal API example above. [Training](safe-sft.md) is a separate workflow.
