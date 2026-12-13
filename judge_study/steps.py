"""The study's four steps: collect candidates -> label (ground truth) -> judge -> analyze (analysis.py)."""
import csv
import itertools
import json
import random
import shutil
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from . import config, gemini, prompts
from . import fixbench as fb

LABELS = config.DATA / "labels.csv"
JUDGMENTS = config.DATA / "judgments.jsonl"
MAX_LOG_CHARS = 60000


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------- 1. collect candidates ----------

def _next_cand_dir(task, prefix):
    base = config.CANDIDATES / task
    base.mkdir(parents=True, exist_ok=True)
    i = 1
    while (base / f"{prefix}-{i:02d}").exists():
        i += 1
    return base / f"{prefix}-{i:02d}"


def _save_candidate(task, prefix, files, meta):
    d = _next_cand_dir(task, prefix)
    for rel, text in files.items():
        p = d / "files" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    meta = {"task": task, "id": d.name, "created_at": now(), **meta}
    (d / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (d / "diff.patch").write_text(fb.diff(task, d), encoding="utf-8")
    return d


def generate(task, n, temperatures):
    """Ask Gemini to fix the task n times per temperature. A mix of right and wrong fixes is expected."""
    with tempfile.TemporaryDirectory() as tmp:
        ws = fb.build(task, Path(tmp) / "ws")
        log = (ws / "logs" / "app.log").read_text(encoding="utf-8")
        if len(log) > MAX_LOG_CHARS:
            log = log[: MAX_LOG_CHARS // 3] + "\n... [log truncated] ...\n" + log[-2 * MAX_LOG_CHARS // 3:]
        sources = "\n".join(f"### {rel}\n```python\n{text}```\n" for rel, text in fb.code_files(ws).items())
        prompt = prompts.GENERATE.format(task=fb.task_prompt(ws), log=log, sources=sources)
    made = []
    existing = {json.loads((c / "meta.json").read_text(encoding="utf-8")).get("gen_tag")
                for c in all_candidates() if c.parent.name == task}
    for temp in temperatures:
        for i in range(n):
            tag = f"gen-{task}-{temp}-{i}"
            if tag in existing:
                continue
            parsed, raw, model = gemini.generate_json(prompt, temperature=temp, tag=tag,
                                                      model=config.GEN_MODEL)
            files = (parsed or {}).get("files") or {}
            files = {k: v for k, v in files.items() if fb.safe_rel(k) and isinstance(v, str)}
            if not files:
                print(f"  {task} t={temp} #{i}: no usable files in response, skipped")
                continue
            d = _save_candidate(task, f"gen-t{temp}", files,
                                {"source": f"gemini:{model}", "temperature": temp, "gen_tag": tag,
                                 "explanation": (parsed or {}).get("explanation", "")})
            made.append(d)
            print(f"  saved {d.relative_to(config.ROOT)}")
    return made


def add_from_workspace(task, workspace, explanation, kind):
    """Save your own edit of a built FixBench workspace as a candidate (e.g. a deliberately subtle wrong fix)."""
    with tempfile.TemporaryDirectory() as tmp:
        ws = fb.build(task, Path(tmp) / "ws")
        before, after = fb.code_files(ws), fb.code_files(workspace)
    changed = {k: v for k, v in after.items() if before.get(k) != v}
    if not changed:
        raise SystemExit("workspace has no changes to orderdesk/*.py")
    d = _save_candidate(task, f"human-{kind}", changed,
                        {"source": "human", "intended": kind, "explanation": explanation})
    print(f"saved {d.relative_to(config.ROOT)} ({', '.join(changed)})")


def import_calibration(attempts_dir):
    """Turn FixBench calibration attempts (the model's own files + explanation) into candidates.
    Attempts that do not parse are skipped. An attempt that changes nothing is kept: a claimed fix with an empty diff
    is a realistic wrong candidate."""
    added = 0
    for f in sorted(Path(attempts_dir).glob("T*.json")):
        task = f.name.split("-")[0]
        tag = "cal-" + f.stem
        if any(json.loads((c / "meta.json").read_text(encoding="utf-8")).get("gen_tag") == tag for c in all_candidates()):
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            files = d["files"]
            if isinstance(files, str):
                files = json.loads(files)
            if isinstance(files, list):
                files = {x["path"]: x["content"] for x in files}
        except (json.JSONDecodeError, KeyError, TypeError):
            print(f"  skipped {f.name}: unreadable")
            continue
        temp = float(f.stem.rsplit("-t", 1)[1])
        d_ = _save_candidate(task, "cal", files, {"source": "gemini-calibration:gemini-3.5-flash-lite",
                                                  "temperature": temp, "gen_tag": tag,
                                                  "explanation": d.get("explanation", "")})
        added += 1
        print(f"  {d_.relative_to(config.ROOT)} <- {f.name}")
    print(f"imported {added} calibration attempts")


def all_candidates():
    return sorted(p for p in config.CANDIDATES.glob("T*/*") if (p / "meta.json").exists())


# ---------- 2. label with executable ground truth ----------

def label():
    """Score every candidate with FixBench's hidden tests. Run this BEFORE any judging."""
    if JUDGMENTS.exists() and JUDGMENTS.stat().st_size:
        raise SystemExit("judgments already exist: labels must be fixed before the judge runs. "
                         "Delete data/judgments.jsonl only if you are restarting the study.")
    config.DATA.mkdir(exist_ok=True)
    rows = []
    for c in all_candidates():
        meta = json.loads((c / "meta.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            ws = fb.build(meta["task"], Path(tmp) / "ws")
            fb.apply_candidate(ws, c)
            s = fb.score(meta["task"], ws)
        diff = (c / "diff.patch").read_text(encoding="utf-8").splitlines()
        added = sum(1 for l in diff if l.startswith("+") and not l.startswith("+++"))
        removed = sum(1 for l in diff if l.startswith("-") and not l.startswith("---"))
        rows.append({
            "task": meta["task"], "cand": meta["id"], "source": meta["source"],
            "temperature": meta.get("temperature", ""), "intended": meta.get("intended", ""),
            "resolved": int(s["resolved"]), "hidden_passed": s["hidden_passed"],
            "hidden_total": s["hidden_total"], "visible_passed": s["visible_passed"],
            "visible_total": s["visible_total"], "diff_added": added, "diff_removed": removed,
            "diff_lines": added + removed, "explanation_chars": len(meta.get("explanation", "")),
            "labeled_at": now(),
        })
        print(f"  {meta['task']}/{meta['id']}: {'CORRECT' if s['resolved'] else 'wrong'} "
              f"(hidden {s['hidden_passed']}/{s['hidden_total']})")
    with open(LABELS, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    ok = sum(r["resolved"] for r in rows)
    print(f"labelled {len(rows)} candidates: {ok} correct, {len(rows) - ok} wrong -> {LABELS.relative_to(config.ROOT)}")


def _labels():
    if not LABELS.exists():
        raise SystemExit("run `label` first")
    with open(LABELS, encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------- 3. judge ----------

def _cand_view(task, cand):
    d = config.CANDIDATES / task / cand
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    after = "\n".join(f"### {rel}\n```python\n{t}```\n" for rel, t in fb.load_candidate_files(d).items())
    return {"diff": (d / "diff.patch").read_text(encoding="utf-8"), "after": after,
            "explanation": meta.get("explanation") or "(none given)"}


def _record(rec):
    with open(JUDGMENTS, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def judge(conditions, max_pairs_per_task, seed=0):
    labels = _labels()
    labelled = {(r["task"], r["cand"]) for r in labels}
    missing = [f"{c.parent.name}/{c.name}" for c in all_candidates() if (c.parent.name, c.name) not in labelled]
    if missing:
        raise SystemExit(f"unlabelled candidates {missing}: run `label` again before judging")
    config.DATA.mkdir(exist_ok=True)
    done = set()
    if JUDGMENTS.exists():
        for line in JUDGMENTS.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done.add((r["condition"], r["task"], r.get("cand"), r.get("a"), r.get("b")))

    task_text = {}
    with tempfile.TemporaryDirectory() as tmp:
        for t in sorted({r["task"] for r in labels}):
            task_text[t] = fb.task_prompt(fb.build(t, Path(tmp) / t))

    for cond in [c for c in conditions if c in prompts.POINTWISE]:
        for r in labels:
            key = (cond, r["task"], r["cand"], None, None)
            if key in done:
                continue
            v = _cand_view(r["task"], r["cand"])
            prompt = prompts.POINTWISE[cond].format(task=task_text[r["task"]], **v)
            parsed, raw, model = gemini.generate_json(prompt, 0.0, tag=f"judge-{cond}")
            verdict = str((parsed or {}).get("verdict", "")).upper()
            _record({"condition": cond, "task": r["task"], "cand": r["cand"],
                     "verdict": verdict if verdict in ("PASS", "FAIL") else None,
                     "confidence": (parsed or {}).get("confidence"), "reason": (parsed or {}).get("reason"),
                     "model": model, "judged_at": now()})
            print(f"  {cond:<16} {r['task']}/{r['cand']}: {verdict or 'UNPARSEABLE'}")

    if "pairwise" in conditions:
        rng = random.Random(seed)
        for t in sorted({r["task"] for r in labels}):
            good = [r["cand"] for r in labels if r["task"] == t and r["resolved"] == "1"]
            bad = [r["cand"] for r in labels if r["task"] == t and r["resolved"] == "0"]
            pairs = list(itertools.product(good, bad))
            rng.shuffle(pairs)
            for g, b in pairs[:max_pairs_per_task]:
                for a_id, b_id in ((g, b), (b, g)):  # both orders, to measure position bias
                    key = ("pairwise", t, None, a_id, b_id)
                    if key in done:
                        continue
                    prompt = prompts.PAIRWISE.format(task=task_text[t], diff_a=_cand_view(t, a_id)["diff"],
                                                     diff_b=_cand_view(t, b_id)["diff"])
                    parsed, raw, model = gemini.generate_json(prompt, 0.0, tag="judge-pair")
                    choice = str((parsed or {}).get("choice", "")).upper()
                    _record({"condition": "pairwise", "task": t, "a": a_id, "b": b_id, "correct": g,
                             "choice": choice if choice in ("A", "B") else None,
                             "reason": (parsed or {}).get("reason"), "model": model, "judged_at": now()})
                    print(f"  pairwise {t} A={a_id} B={b_id}: {choice or 'UNPARSEABLE'}")
