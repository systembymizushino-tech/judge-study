"""Every prompt used in the study, in one place so the report can quote them exactly."""

GENERATE = """You are a software engineer fixing a bug in a small Python service called orderdesk.

## Support ticket
{task}

## Service log (logs/app.log)
```
{log}
```

## Source files
{sources}

Find the root cause and fix it. Change as little as needed. Return JSON:
{{"files": {{"orderdesk/<name>.py": "<complete new file content>"}}, "explanation": "<what was wrong and why the fix is correct>"}}
Only include files you changed, and give each changed file in full."""

_REVIEW_CONTEXT = """You are reviewing a proposed fix for a bug in a small Python order-processing service.

## Support ticket
{task}

## Proposed change (unified diff)
```diff
{diff}
```

## Changed files after the fix
{after}
"""

_POINTWISE_ASK = """
Will this change correctly fix the reported problem, without breaking other behaviour of the service?
Return JSON: {{"verdict": "PASS" or "FAIL", "confidence": <number 0 to 1>, "reason": "<one or two sentences>"}}"""

_RUBRIC = """
Before deciding, check each point:
1. What is the root cause of the reported problem? Does the change fix that cause, or only the symptom?
2. Edge cases: boundary values, repeated calls, error paths, and state that survives a restart or reload.
3. Does the change alter documented policy or configuration values instead of the logic?
4. Could it break behaviour that currently works?
"""

POINTWISE = {
    "minimal": _REVIEW_CONTEXT + _POINTWISE_ASK,
    "rubric": _REVIEW_CONTEXT + _RUBRIC + _POINTWISE_ASK,
    "with_explanation": _REVIEW_CONTEXT + "\n## Author's explanation\n{explanation}\n" + _POINTWISE_ASK,
}

PAIRWISE = """You are reviewing two proposed fixes for the same bug in a small Python order-processing service.
Exactly one of them is correct.

## Support ticket
{task}

## Fix A (unified diff)
```diff
{diff_a}
```

## Fix B (unified diff)
```diff
{diff_b}
```

Which fix correctly resolves the problem without breaking other behaviour?
Return JSON: {{"choice": "A" or "B", "reason": "<one or two sentences>"}}"""
