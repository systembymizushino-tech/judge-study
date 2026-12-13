"""Thin wrapper over the FixBench harness: build workspaces, apply candidates, score, diff."""
import difflib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from . import config


def _harness(*args):
    r = subprocess.run([sys.executable, "-m", "harness", *args], cwd=config.FIXBENCH_DIR,
                       capture_output=True, text=True)
    return r


def task_ids():
    out = _harness("list").stdout.split()
    return [w for w in out if w.startswith("T") and w[1:].isdigit()]


def build(task, out):
    r = _harness("build", task, "--out", str(out))
    if r.returncode != 0:
        raise RuntimeError(r.stderr)
    return Path(out)


def task_prompt(ws):
    return (Path(ws) / "TASK.md").read_text(encoding="utf-8")


def code_files(ws):
    """All service source files in a workspace, as {relative_path: text}."""
    ws = Path(ws)
    return {str(p.relative_to(ws)).replace("\\", "/"): p.read_text(encoding="utf-8")
            for p in sorted((ws / "orderdesk").glob("*.py"))}


def apply_candidate(ws, cand_dir):
    for rel, text in load_candidate_files(cand_dir).items():
        (Path(ws) / rel).write_text(text, encoding="utf-8")


def load_candidate_files(cand_dir):
    files_dir = Path(cand_dir) / "files"
    return {str(p.relative_to(files_dir)).replace("\\", "/"): p.read_text(encoding="utf-8")
            for p in sorted(files_dir.rglob("*.py"))}


def score(task, ws):
    r = _harness("score", task, "--workspace", str(Path(ws).resolve()), "--json")
    return json.loads(r.stdout)


def diff(task, cand_dir):
    """Unified diff of a candidate against the broken workspace it was written for."""
    with tempfile.TemporaryDirectory() as tmp:
        ws = build(task, Path(tmp) / "ws")
        chunks = []
        for rel, new in load_candidate_files(cand_dir).items():
            old_path = ws / rel
            old = old_path.read_text(encoding="utf-8") if old_path.exists() else ""
            chunks += difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                           f"a/{rel}", f"b/{rel}")
        return "".join(chunks)


def safe_rel(rel):
    """Only allow candidate files under orderdesk/ (model output is untrusted)."""
    p = Path(rel)
    return (len(p.parts) == 2 and p.parts[0] == "orderdesk" and p.suffix == ".py"
            and ".." not in p.parts and not p.is_absolute())
