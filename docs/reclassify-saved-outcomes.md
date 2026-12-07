# Reclassify saved proposal outcomes

From the cluster repository root:

```bash
bash scripts/submit_reclassify_saved_outcomes.sh
```

CPU-only Slurm job: high_performance, QoS high, 1 CPU, 4G RAM, 2 hours.
No model inference, Verus, Z3, package installation, training or GPU allocation.
The script uses only Python's standard library. Results are read without
changing them or enforcing current-code hashes.

Optional paths (also useful for snapshots):

```bash
bash scripts/submit_reclassify_saved_outcomes.sh \
  --results results --output analysis/saved-outcomes-reclassified --proposals 3
```

Outputs: report.md, audit.json (including coverage and warnings), counts.csv,
and proposals.jsonl with each classified outcome and source location.
The same output path is replaced on another analysis run; source results remain
unchanged. Use another output path to retain a previous snapshot.

Sources: full-file SFT, single-site localized SFT, multi-edit SFT, auxiliary SFT,
both NLA-only reruns, the three feedback controls and original wrong-internals
100/362 runs. Missing studies and partially saved tasks are allowed and reported.
Individual proposal files recover completed outcomes not yet in task.json.
Aggregate comparison.json alone is not enough and is not used to invent records.

For multi-edit and auxiliary Solver Needs, additional hybrid rows replace all
original NLA proposals with the corresponding NLA-only rerun. Partial reruns
remain partial; missing cases never fall back silently to old NLA outcomes.
Consult coverage of BOTH components. Original and hybrid rows are alternatives,
not additional experiments whose costs or proposals should be summed.

Classification is exclusive: infrastructure/context failures; explicit edit
errors (no-effect separately); integrity or editor rejection; unchanged output;
success; saved syntax/compilation/verification/timeout; indeterminate otherwise.
An editor rejection overrides a diagnostic obtained by rechecking the retained
old candidate. Integrity-unparseable is an edit rejection, not a newly verified
syntax failure. Rejection subtypes remain available in audit.json. Syntax and
compilation retain the saved distinction: a uniform finer diagnosis would require
an additional text audit and is not inferred here. Truncation is an overlapping
flag, not an extra outcome. No attempt is labelled a proof failure solely because
its diagnostics are absent.

Proposal numbers use overall_proposal when saved (single-site VerusBench repairs
start after the shared initial generation). Other studies use their saved proposal
or attempt numbers. Thus three repair-only multi-edit proposals remain three
repairs, whereas original single-site VerusBench covers two repairs through overall
proposal three. Full-file VerusBench includes its shared first proposal in both
arms, as in the original report; shared_records makes this explicit. Prior shared
successes excluded from repair-only sources are not credited to their adapters.
These evaluation protocols still differ despite a common error taxonomy.
