# Data

This directory distinguishes small reproducibility assets from generated research data.

- `unverified/`, `manifest.json` and `LICENSE` contain the existing VerusBench inputs and their provenance/license.
- The small `pilot*.json` files preserve historical fixed task selections.
- Additional current task selections are in [`configs/`](../configs/).

Downloaded SAFE data, enriched examples, frozen repair pools, model-generated candidates and captured solver evidence are local inputs/outputs. They are ignored by Git and must be prepared or supplied separately. Raw results are not bundled merely because a script uses a default path under `data/`.

Generated guidance pools and a historical shuffled-feedback input snapshot were archived outside the checkout during cleanup. Their generators remain in the source. See [repository organization](../docs/repository-layout.md) for historical access and recovery information.

Keep train/evaluation provenance, split controls and benchmark-overlap checks with any regenerated training dataset. Preserve third-party licenses; the benchmark license here is not a project-wide license for unrelated components.
