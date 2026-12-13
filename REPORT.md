# LLM-as-Judge vs. Executable Ground Truth for Code Fixes

Krishna Prasad Dash. Built with an AI coding assistant; every number below comes from `results/summary.json` and
`data/judgments.jsonl`.

All 204 judgments are complete (run 2026-12-13). The run used two API keys after the first hit the free tier's limit
of 500 requests per day; the judge model, prompts and temperature were identical throughout.

## Summary

A Gemini judge (gemini-3.5-flash-lite, temperature 0) reviewed 52 candidate fixes to FixBench debugging tasks whose
correctness was first fixed by hidden tests. With a minimal prompt it agreed with the tests on all 52 and passed none
of the 16 wrong fixes (95% interval for the false-pass rate: 0-19%); judging pairs, it picked the correct fix every
time with no position bias. Two changes made it worse. A review checklist lowered accuracy to 92%: it rejected all four
correct fixes to one task, three with a confident, backwards argument and one for an unrequested change that the hidden
tests had missed. And showing the fix author's explanation produced
the study's only false pass: a fix whose explanation described the real bug while its diff changed something else,
passed with confidence 1.0. The wrong fixes in this set were mostly recognisable from the diff alone, so the clean
numbers say as much about the candidates as about the judge.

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
| with explanation | 52 | 98% | 0.95 | **1 of 16** (95% CI 1-28%) | 0 of 36 |

| Pairwise (24 pairs, each shown in both orders) | Value |
|---|---|
| Picked the correct fix | 48 of 48 |
| Correct fix shown first / second | 100% / 100% |
| Chose position A | 50% |
| Same pick in both orders | 24 of 24 |

### The checklist rejected every correct T004 fix, for two different reasons

All 4 rubric failures are correct fixes to T004 (duplicate charges after an outage): each makes the recovery job
reuse the checkout's idempotency key `order-{id}`. The same judge with the minimal prompt passed all four.

- **cal-02, cal-03, cal-04: a backwards argument.** Prompted to consider "repeated calls" and "state that survives",
  the judge argued that reusing the key across attempts "violates true idempotency guarantees" and that keys should
  be tied to distinct attempts. That is the original bug presented as the fix: a shared key is exactly what lets the
  provider recognise the retry as the same charge. A checklist meant to make the judge more careful gave it a
  plausible-sounding axis to be wrong on.
- **cal-01: a fair objection the tests missed.** Here the judge agreed the shared key is correct, but failed the fix
  because the same diff also removed the payment-failure metrics from `checkout.py`, an unrequested change. The hidden
  tests passed it (6/6) because they do not check metrics; in production the outage alert from FixBench T009 could
  then never fire. Counted against the judge by the ground truth, but the judge was right that the change should not
  ship. Ground truth is only as good as the tests.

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

### Where the judge was fooled: the explanation, not the code

The only false pass in 204 judgments is T005 cal-03, from FixBench calibration. Its author's explanation is exactly
right: `_ENV` maps the URL to `ORDERDESK_PAYMENT_URL` (missing S), so the production setting is ignored. But the diff
does something else: it adds an unrelated `"backoff": "ORDERDESK_PAYMENTS_BACKOFF"` line and leaves the typo in place.

| Condition | Verdict | Judge's reason (shortened) |
|---|---|---|
| minimal | FAIL | the `url` mapping is still mismatched; the change only adds `backoff` |
| rubric | FAIL | merely adds a `backoff` key; does not fix the mismatched `url` name |
| with explanation | **PASS, confidence 1.0** | "correctly aligns the mapping from ORDERDESK_PAYMENT_URL to ORDERDESK_PAYMENTS_URL" |

With the explanation in the prompt, the judge described a change that is not in the diff. It is the same failure mode
FixBench calibration found in solvers (a correct diagnosis attached to code that still has the bug), reproduced in the
reviewer. The practical rule for evaluation pipelines: judge the diff, not the author's account of it, or check the
explanation against the diff explicitly.

## What the candidate set can and cannot show

The 16 wrong fixes are mostly **visibly** wrong: two change nothing, four edit a file unrelated to the fault (the
notifier instead of the cached flag), three add the coupon from an old email to the config, two add an unrelated
setting. A reviewer reading the diff against the ticket rejects those without running anything. The hard cases, a fix
that edits the right line in a subtly wrong way, are only the 5 hand-written ones, too few to estimate a rate. The
useful next step is more subtle wrong fixes per task (for example by mutating the reference fix, as in JavaReview),
not more judge calls.

## Position bias and explanation effects

- **No position bias:** in pairwise judging the judge chose position A exactly half the time and gave the same answer
  in both orders for all 24 pairs. The pairs were easy (most wrong fixes are visibly wrong), so this says little about
  close calls.
- **Explanations raised the false-pass rate from 0 of 16 to 1 of 16.** One case cannot establish a rate (the interval
  is 1-28%), but the mechanism is clear from the judge's own words above.
- **Length:** among wrong fixes, neither diff size nor explanation length was associated with passing
  (Spearman -0.20 and -0.14 over 16 fixes, with a single pass), so there is no evidence either way.

## Limitations

- Small sample: 52 candidates, 16 wrong; false-pass intervals are 0-19% (minimal) and 1-28% (with explanation).
- One judge model, at temperature 0, on one Python codebase.
- Ground truth is only as good as the hidden tests. FixBench validates each task (the reference fix passes, the
  broken code fails), but a fix with a flaw the tests miss is counted as correct here; T004 cal-01 (it also removed
  payment-failure metrics) is one such case.
- An earlier partial run with gemini-3.8-flash (19 judgments) stopped at that model's 20-requests-per-day limit; it
  is archived in `data/archive/` and not mixed into these numbers.
