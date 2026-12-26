# Documentation

Start with the [project overview](../README.md), then use the guide matching your goal.

## Understand and reuse

- [Architecture and verification loop](architecture.md)
- [Reuse the prompt and solver extraction code](reuse.md)
- [Preliminary results and metric definitions](preliminary-results.md)
- [Repository organization and local artifacts](repository-layout.md)
- [Short project description in Portuguese](project-summary-pt.md)

## Research workflows

- [Current six-arm feedback study](feedback-ladder-six-arms.md)
- [SAFE fine-tuning](safe-sft.md)
- [Auxiliary fine-tuning tasks](safe-auxiliary-sft.md)
- [Auxiliary-model evaluation](safe-auxiliary-evaluation.md)
- [Localized model evaluation](safe-sft-local-evaluation.md)
- [Collecting SAFE solver feedback](safe-internals-remaining.md)
- [Continuing localized fine-tuning](safe-multiedit-second-epoch.md)

These operational documents describe individual research configurations; they are not all required to reuse the prompt or basic extraction.

## Runtime

- [Slurm and native-tool setup](cluster.md) — laboratory-specific examples; adapt accounts, partitions and GPU requests to your environment.
- [GPU diagnostics](gpu-nvml-diagnostics.md)
- [Execution scripts](../scripts/README.md)

Historical pilot documentation and generated reports were removed from the current source tree. Their tracked versions remain available in Git history; see [repository organization](repository-layout.md).
