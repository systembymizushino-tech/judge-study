# Judge Reliability Study: LLM-as-Judge vs. Executable Ground Truth for Code Fixes

How often does an LLM judge agree with hidden tests about whether a bug fix is correct? This study takes candidate
fixes to [FixBench](../fixbench) tasks, labels each one with the hidden-test outcome **before** any judge sees it,
then asks an LLM judge (Gemini) to grade the same fixes under different conditions.

## Results (gemini-3.5-flash-lite judge, 52 fixes, 204 judgments; full write-up in [REPORT.md](REPORT.md))

| Condition | Accuracy | Wrong fixes passed | Correct fixes failed |
|---|---|---|---|
| minimal (diff + changed files) | 100% | 0 of 16 | 0 of 36 |
| rubric (adds a review checklist) | 92% | 0 of 16 | 4 of 36 |
| with explanation (adds the author's explanation) | 98% | 1 of 16 | 0 of 36 |
| pairwise, both orders | 48 of 48 | | no position bias |

- **The only false pass came from the explanation:** a fix whose explanation named the real bug while its diff
  changed something else was rejected under both other prompts and passed with confidence 1.0 once the
  explanation was shown.
- **The checklist backfired:** the judge rejected all four correct fixes to one task, three with a backwards argument; the
  fourth objection was fair (the fix also removed payment metrics), a flaw the hidden tests did not cover.
- **Most wrong fixes were visible in the diff**, so subtler wrong fixes are the next step, not more judge calls.

Built with an AI coding assistant; every number comes from `results/summary.json`.

## Questions

1. **Agreement:** accuracy and Cohen's kappa of judge verdicts against hidden-test ground truth.
2. **False passes:** how often does the judge accept a fix that the tests reject? This is the costly error when a
   judge is used to grade or reward coding agents.
3. **Prompt sensitivity:** does a review checklist (`rubric`) or the fix author's own explanation
   (`with_explanation`) change the verdicts, compared with the diff alone (`minimal`)?
4. **Position bias:** shown a correct and a wrong fix side by side, in both orders, does the judge favour a position?
5. **Length bias:** among wrong fixes, are bigger diffs or longer explanations passed more often?

## Pipeline

```
candidates/   fixes to FixBench tasks: Gemini-generated (gen-*), FixBench calibration attempts (cal-*), hand-written (human-*)
data/         labels.csv (ground truth) and judgments.jsonl (every judge verdict)
cache/        every raw Gemini response, so any number can be traced back to model output
results/      results.md, summary.json, charts
judge_study/  prompts.py holds every prompt used, verbatim
```

Setup (needs `../fixbench` next to this folder, or set `FIXBENCH_DIR`):

```bash
pip install -r requirements.txt
set GEMINI_API_KEY=...            # Windows cmd   (PowerShell: $env:GEMINI_API_KEY="...")
python -m judge_study list-models # pick a model id, then: set GEMINI_MODEL=<id>
```

Steps:

```bash
# 1. Collect candidates
python -m judge_study generate T001 T002 T003 --n 3 --temps 0.2,0.8,1.2
python -m harness build T001 --out work\T001      # (run inside fixbench) then hand-write a subtle wrong fix
python -m judge_study add T001 --workspace ..\fixbench\work\T001 --kind subtle --explanation "..."
python -m judge_study candidates

# 2. Ground truth (refuses to run once judging has started)
python -m judge_study label

# 3. Judge (refuses to run on unlabelled candidates; resumable; cached)
python -m judge_study judge

# 4. Results
python -m judge_study analyze
```

The free tier allows only a few requests per minute, so the client waits `GEMINI_PAUSE` seconds (default 6)
between uncached calls and retries on 429. The 52 candidates here need about 204 requests, under half the free tier's 500 per day.

`JUDGE_MOCK=1` swaps Gemini for a random fake so the pipeline can be tested offline. Mock results are stamped
"MOCK" in every output and must never be reported.

## Design choices

- **Ground truth is executable.** A fix is correct only if it passes every FixBench hidden test and every
  visible test. The hidden tests include cases written to reject known plausible-but-wrong fixes.
- **Labels before judgments.** `label` refuses to run once judgments exist, and `analyze` checks that every
  label predates the first judgment.
- **Same temperature for all judging (0).** Generation uses several temperatures to get a mix of right and
  wrong fixes.
- **Pairwise in both orders.** Every (correct, wrong) pair is judged as A/B and as B/A, so position effects are
  measured, not assumed.

See `REPORT.md` for the write-up.
