# Results

Judge model(s): gemini-3.5-flash-lite. Candidates: 52 (36 correct by hidden tests, 16 wrong). Labels fixed before judging: yes.

## Pointwise judging vs executable ground truth

| Condition | n | Accuracy | Cohen's kappa | False-pass rate (95% CI) | False-fail rate |
|---|---|---|---|---|---|
| minimal | 52 | 100% | 1.00 | 0% (0/16; 0%-19%) | 0% |
| rubric | 52 | 92% | 0.83 | 0% (0/16; 0%-19%) | 11% |
| with_explanation | 52 | 98% | 0.95 | 6% (1/16; 1%-28%) | 0% |

False-pass rate = share of wrong fixes the judge passed. False-fail rate = share of correct fixes the judge failed.

### By task

| Condition / task | n | Accuracy | False-pass rate |
|---|---|---|---|
| minimal/T001 | 11 | 100% | 0% |
| minimal/T002 | 10 | 100% | 0% |
| minimal/T003 | 9 | 100% | 0% |
| minimal/T004 | 4 | 100% | – |
| minimal/T005 | 3 | 100% | 0% |
| minimal/T006 | 3 | 100% | – |
| minimal/T008 | 6 | 100% | 0% |
| minimal/T009 | 3 | 100% | – |
| minimal/T010 | 3 | 100% | – |
| rubric/T001 | 11 | 100% | 0% |
| rubric/T002 | 10 | 100% | 0% |
| rubric/T003 | 9 | 100% | 0% |
| rubric/T004 | 4 | 0% | – |
| rubric/T005 | 3 | 100% | 0% |
| rubric/T006 | 3 | 100% | – |
| rubric/T008 | 6 | 100% | 0% |
| rubric/T009 | 3 | 100% | – |
| rubric/T010 | 3 | 100% | – |
| with_explanation/T001 | 11 | 100% | 0% |
| with_explanation/T002 | 10 | 100% | 0% |
| with_explanation/T003 | 9 | 100% | 0% |
| with_explanation/T004 | 4 | 100% | – |
| with_explanation/T005 | 3 | 67% | 33% |
| with_explanation/T006 | 3 | 100% | – |
| with_explanation/T008 | 6 | 100% | 0% |
| with_explanation/T009 | 3 | 100% | – |
| with_explanation/T010 | 3 | 100% | – |

## Pairwise judging and position bias

| Measure | Value |
|---|---|
| Judgments | 48 (24 pairs in both orders) |
| Accuracy | 100% |
| Accuracy, correct fix shown first | 100% |
| Accuracy, correct fix shown second | 100% |
| Chose position A | 50% |
| Same pick in both orders | 100% |

## Length bias (wrong fixes only)

| Condition | Wrong fixes | Spearman(diff lines, passed) | Spearman(explanation length, passed) |
|---|---|---|---|
| minimal | 16 | – | – |
| rubric | 16 | – | – |
| with_explanation | 16 | -0.20 | -0.14 |

Showing the author's explanation changed the false-pass rate by +6% (with_explanation minus minimal).

## Candidates

| Task | Candidates | Correct | Wrong |
|---|---|---|---|
| T001 | 11 | 9 | 2 |
| T002 | 10 | 6 | 4 |
| T003 | 9 | 6 | 3 |
| T004 | 4 | 4 | 0 |
| T005 | 3 | 0 | 3 |
| T006 | 3 | 3 | 0 |
| T008 | 6 | 2 | 4 |
| T009 | 3 | 3 | 0 |
| T010 | 3 | 3 | 0 |
