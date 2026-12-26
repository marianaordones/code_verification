# Repository organization

The source tree contains reusable implementation, fixed task selections, small examples, tests and a selected preliminary result. Generated solver traces, downloaded ZIPs, per-attempt snapshots and exploratory output folders are kept outside the published source tree or in ignored local directories.

## Main entry points

| Area | Modules |
|---|---|
| Capture, replay and input inventory | `diagnostics`, `repair_study` |
| Current feedback representation and ablations | `feedback_ladder` |
| Model inference, verification and editing constraints | `baseline`, `solver_needs_study` |
| Training-data validation and fine-tuning | `safe_internals`, `localized_sft`, `auxiliary_sft` |
| Examples and selected evidence | `examples`, `reports/preliminary` |

Other study packages remain at their original import paths because they share utilities, tests and frozen implementation manifests. Eight superseded leaf workflows were archived with their dedicated tests and launchers after checking that retained application modules do not import them. Shared modules and the current proof-acceptance implementation retain their paths and behavior. The current [documentation index](README.md) and [script index](../scripts/README.md) identify supported starting points without requiring readers to navigate every historical experiment.

## Data and outputs

See [`data/README.md`](../data/README.md). Official benchmark inputs and small fixed selections remain versioned. Generated repair pools, enriched SAFE data, downloaded dependencies, model weights and runtime results are not automatically added to Git.

`analysis/` is an ignored workspace for new analyses; `results/` is an ignored workspace for executions. They may be recreated by scripts. Curated public summaries belong in `reports/` and should identify provenance and the comparison being made.

## Historical material

The local cleanup moved generated analyses, superseded feedback examples, old pilot documentation, three generated experiment-input pools and eight superseded leaf workflows into a **sibling archive outside the checkout**, preserving their files. It did not rewrite Git history. Tracked historical versions can still be inspected at [the pre-cleanup revision](https://github.com/marianaordones/code_verification/tree/e1e384e46ec71b5286c980e47bae862276adc835).

For the original workstation, `.maintenance/archive-receipt.json` records the archive location. The archive contains `cleanup-plan.json`, `archive-manifest.json` and the pre-cleanup Git status. These machine-specific recovery records are ignored and are not part of the public repository.

To inspect an old tracked file without restoring generated results:

```bash
git show e1e384e46ec71b5286c980e47bae862276adc835:docs/solver-needs-qwen14b.md
```

Historical runners whose default generated input directories were archived need those inputs restored from the archive or rebuilt with their preparation scripts. Current prompt reuse and the standalone extraction example do not require them. Native caches, active local training datasets and retained application modules were left in place. Archived workflow packages are `guidance_more`, `guidance_study`, `internals_ablation`, `local_ablation`, `missing_opus48`, `scope14_study`, `verusbench_shared` and `wrong_internals_remaining`. Their source, tests and launchers are preserved together under the archive's `legacy-workflows/` directory.

Do not synchronize a changing checkout over an active experiment. Existing studies validate code/prompt hashes; pin or preserve the checkout used to produce their frozen manifests. This maintenance is local source organization, not a migration of cluster results.
