# Illustrative solver-feedback packet

[`packet.json`](packet.json) is a small **synthetic** example of query-level statistics, quantified formulas, profile metrics, callback samples and an optional input-formula complement. Its numbers were not measured by executing the formulas, and it is not an experimental result.

The [current prompt](../../feedback_ladder/prompts/system.txt) explains optional fields and the distinction between callback and trace replay evidence. Production packages can also attach `detected_behaviours` to formulas with associated alerts; absent fields are not proof that no behaviour occurred.

For a runnable standalone API example, use [`../quantified.smt2`](../quantified.smt2) with the [extraction guide](../../docs/reuse.md). Generated examples and full traces belong in ignored output directories rather than this folder.
