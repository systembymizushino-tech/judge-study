# LLM-as-Judge vs. Executable Ground Truth for Code Fixes

*Author: Krishna Prasad Dash. Write each section yourself from `results/results.md` once the real run is done.
Every number here must match `results/summary.json`. Delete these italic notes before publishing.*

## Summary

*Two or three sentences: what you tested, the headline number (e.g. "the judge passed X% of wrong fixes"),
and the one finding that matters most.*

## Setup

- **Tasks:** FixBench T001–T00N (link), with difficulty and fault type.
- **Candidates:** N fixes; how many Gemini-generated (model, temperatures) and how many hand-written, and why
  (subtle wrong fixes the hidden tests are designed to catch).
- **Ground truth:** hidden + visible tests; N correct, N wrong.
- **Judge:** model id, temperature 0, the three pointwise conditions and the pairwise setup. Prompts are in
  `judge_study/prompts.py`.

## Results

### Agreement with ground truth
*Insert the pointwise table and `results/error_rates.png`. Say which condition did best and by how much.*

### Where the judge was fooled
*Pick 2–3 false passes. For each: the task, what the fix did, why the tests reject it, and the judge's stated
reason (from `data/judgments.jsonl`). This error analysis is the most valuable part of the report.*

### Position bias
*Insert `results/position_bias.png` and the order-consistency number.*

### Length and explanation effects
*Spearman correlations and the change in false-pass rate when the author's explanation is shown.
Say plainly if the sample is too small to conclude anything.*

## Limitations

- Small sample (N candidates, N tasks); confidence intervals are wide.
- One judge model, one service codebase, Python only.
- Hidden tests can miss bugs too: ground truth is only as good as the tests (example: the T002 coupon-first fix).
- Free-tier model; results may differ for larger models.

## Reproducing

See `README.md`. Raw model outputs are in `cache/responses.jsonl`.
