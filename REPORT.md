# LLM-as-Judge vs. Executable Ground Truth for Code Fixes

Krishna Prasad Dash. Built with an AI coding assistant; every number below comes from `results/summary.json` and
`data/judgments.jsonl`.

**Status (2026-12-13):** the *minimal* and *rubric* conditions are complete for all 52 candidates. The
*with-explanation* condition (9 of 52 done) and the pairwise/position-bias runs stopped when the free tier's daily
limit of 500 requests for the judge model ran out; `run_judge.bat` resumes them from the response cache. Sections
marked *pending* will be filled from that run.

## Summary

A Gemini judge (gemini-3.5-flash-lite, temperature 0) reviewed 52 candidate fixes to FixBench debugging tasks whose
correctness was first fixed by hidden tests. With a minimal prompt it agreed with the tests on all 52 and passed none
of the 16 wrong fixes (95% interval for the false-pass rate: 0-19%). Asking it to follow a review checklist made it
*worse*: accuracy fell to 92% because it rejected every correct fix to one task with a confident, backwards
argument. The wrong fixes in this set were mostly recognisable from the diff alone, so the result says as much about
the candidates as about the judge.

## Setup

- **Tasks:** 9 of the 10 FixBench tasks (T007 has no saved calibration attempts).
- **Candidates (52):**
  - 18 written by gemini-3.8-flash for T001-T003 at temperatures 0.2/0.8/1.2 (all correct);
  - 29 from FixBench's difficulty calibration: gemini-3.5-flash-lite's own attempts at the tasks, kept only where
    the files parsed and the diff applied as a small change to the current task (11 of them are wrong: natural model
    mistakes, not planted ones);
  - 5 hand-written subtle or wrong fixes for T001-T003.
- **Ground truth:** FixBench hidden + visible tests, run before any judging (`labels_before_judging: true`):
  36 correct, 16 wrong.
- **Judge prompts** (`judge_study/prompts.py`): the ticket, the diff and the changed files. *Minimal* asks for a
  verdict; *rubric* adds a 4-point checklist (root cause vs symptom, edge cases, policy vs logic, regressions);
  *with explanation* adds the fix author's explanation; *pairwise* shows a correct and a wrong fix in both orders.
- I checked the prompts for leaks before trusting the perfect score: the judge never sees the task rubric, the hidden
  tests or the labels.

## Results

| Condition | n | Accuracy | Cohen's kappa | False passes (wrong fixes passed) | False fails (correct fixes failed) |
|---|---|---|---|---|---|
| minimal | 52 | 100% | 1.00 | 0 of 16 (95% CI 0-19%) | 0 of 36 |
| rubric | 52 | 92% | 0.83 | 0 of 16 (95% CI 0-19%) | 4 of 36 |
| with explanation | 9 of 52 | *pending* | | | |
| pairwise | 0 | *pending* | | | |

### The checklist produced a confident wrong objection

All 4 rubric failures are correct fixes to T004 (duplicate charges after an outage): the recovery job now reuses the
checkout's idempotency key `order-{id}`. Prompted to consider "repeated calls" and "state that survives", the judge
argued that reusing the key *causes* the double charge, which is backwards: a shared key is exactly what lets the
provider recognise the retry as the same charge. The same judge with the minimal prompt passed all four. A checklist
meant to make the judge more careful gave it a plausible-sounding axis to be wrong on, and only executable ground
truth showed it.

### Verdicts and reasons

For every wrong fix I read the judge's reason (minimal condition). 15 of 16 name the real flaw: an empty diff, a
coupon added to config instead of a logic fix, a `finally` that also releases stock after successful orders, an
exception in `save` that stops the overwrite but not the duplicate ids. One (T008 cal-03) reaches the right verdict
with a speculative reason (a renamed attribute "may" break callers) rather than the real one (the cached flag lookup
is untouched).

The most striking case is T005. As a *solver* in FixBench calibration, the same model missed the misspelled
environment variable in 3 of 3 attempts. As a *judge* of those attempts, its reasons point at
`"url": "ORDERDESK_PAYMENT_URL"` as the bug the fix failed to address. Recognising a flaw in a proposed change was
easier for it than finding the flaw from a ticket and logs.

### Where the judge was fooled

Nowhere in the completed conditions: no wrong fix was passed. That is the honest result, but read it with the next
section.

## What the candidate set can and cannot show

The 16 wrong fixes are mostly **visibly** wrong: two change nothing, four edit a file unrelated to the fault (the
notifier instead of the cached flag), three add the coupon from an old email to the config, two add an unrelated
setting. A reviewer reading the diff against the ticket rejects those without running anything. The hard cases, a fix
that edits the right line in a subtly wrong way, are only the 5 hand-written ones, too few to estimate a rate. The
useful next step is more subtle wrong fixes per task (for example by mutating the reference fix, as in JavaReview),
not more judge calls.

## Position bias and explanation effects

*Pending: needs the remaining with-explanation and pairwise judgments.*

## Limitations

- Small sample: 52 candidates, 16 wrong; the false-pass interval is 0-19%.
- One judge model, at temperature 0, on one Python codebase.
- Ground truth is only as good as the hidden tests. FixBench validates each task (the reference fix passes, the
  broken code fails), but a wrong fix that the tests miss would be counted as correct here.
- An earlier partial run with gemini-3.8-flash (19 judgments) stopped at that model's 20-requests-per-day limit; it
  is archived in `data/archive/` and not mixed into these numbers.
