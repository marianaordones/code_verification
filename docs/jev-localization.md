# Jev: missing assertion location

Run from the repository root in PowerShell. Python 3.12.4 was found at
`C:/Users/mario/anaconda3/python.exe`; an isolated `.venv-jev` was created.
The runner uses Python's standard library to call the **official TypeSafe HTTP
API**, not a third-party gateway. No pip packages or GPU are required.
An optional attempt to install `typesafe-sdk` failed because this session could
not resolve external hosts. That package is not needed by this runner.

## Credentials and execution

1. Sign in at https://console.typesafe.ai/ using your existing account.
2. Generate an API key and add prepaid credits under Billing.
3. Run a small paid pilot; the script asks for the key with hidden input:

```powershell
./scripts/run_jev.ps1 -Command run -Limit 5 -Execute
```

The key is kept only in the process environment, never written to a file.
Alternatively set `TYPESAFE_API_KEY` locally. Do not paste keys into chat.

After reviewing the pilot, run the full benchmark and evaluate:

```powershell
./scripts/run_jev.ps1 -Command run -Execute
./scripts/run_jev.ps1 -Command evaluate
```

Without `-Execute`, `run` saves requests only, with no API calls or charges.
Completed predictions and responses are reused on resume. Network errors are
not automatically retried because a timed-out request might have been billed.
API errors stop execution, including insufficient credits (402).
The official long-context opt-in header is enabled for these large inputs.
HTTP failures display the API's error response body, with the key redacted.
Results go to `results/jev-localization462/`.
For publication, select an available pinned model version using `-Model` on the
first run, instead of the moving `jev-latest` alias. Use the same value on resume.
The server's resolved model name is saved in every response.

## Prepared data and task

`data/jev-localization462/inputs/` contains the program, conventional failure
messages, all line boundaries, and base24k + complement16k replay evidence.
`references.json` contains evaluation-only locations, labels and families; it
is never passed to the API. `manifest.json` records source hashes and budgets.
Rebuild into a fresh directory with `python -m jev_localization prepare --data PATH`.

The source is `data/solver-needs-feedback-controls462`. Only each task's own
packet is used, checked against its donor ID and initial-evidence stage.
Missing packets explicitly recorded as unavailable are represented as null,
not borrowed from another problem. No later repaired-program evidence is used.
There are 446 available packets and 16 unavailable. Report both the full 462 and
the available-packet subset; `evaluate` includes both. The diagnostic-proximity
baseline ranks anchors by distance to the closest reported diagnostic line,
breaking ties by ascending line number; absent diagnostics are reported separately.

All repair markers, comments, blank lines and original indentation are removed
uniformly; no source filenames, task IDs, paper labels, prefix/suffix boundaries,
reference lines, previous answers, repair prompts or catalogue are sent.
Conventional diagnostic locations are mapped to the displayed program.
SMT qid/skolemid annotations and file/hash metadata are removed from the sent
internals. Semantic formulas, triggers, instantiations and solver statistics
remain. This is an automatic leakage reduction, not a proof that all artifacts
are free of indirect correlations.

Jev chooses a displayed line boundary. Candidates cover the entire file and are
constructed independently of the reference, including unsuitable boundaries.
This is a line-level localization benchmark, not exact character-level insertion
or verified repair. Inline removals are anchored to their containing displayed
line. Top-1/3/5 accuracy measures only agreement with that reference.

Choice accepts at most 255 options. Larger files use contiguous groups, then
refine the top three groups. The ranking uses coarse × conditional probability;
it is a hierarchical approximation, not a single global distribution. Both arms
use the same grouping. At most four calls per task per arm are needed.
Jobs are deterministically interleaved between arms. No training is performed.

Official API: https://docs.typesafe.ai/api
Choice limit and output: https://docs.typesafe.ai/primitives/choice
