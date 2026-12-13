"""Judge Reliability Study CLI.

  python -m judge_study list-models
  python -m judge_study generate T001 [--n 3] [--temps 0.2,0.8,1.2]   # Gemini-written candidate fixes
  python -m judge_study add T001 --workspace work\\T001 --kind subtle --explanation "..."   # your own fix
  python -m judge_study candidates                                    # what you have so far
  python -m judge_study import-calibration ..\\fixbench\\calibration\\attempts   # model fixes from calibration
  python -m judge_study label                                         # ground truth from hidden tests
  python -m judge_study judge [--conditions minimal,rubric,with_explanation,pairwise] [--max-pairs 6]
  python -m judge_study analyze                                       # results/results.md + charts
"""
import argparse
import json
import os

from . import config, gemini, steps
from .analysis import analyze


def main():
    ap = argparse.ArgumentParser(prog="python -m judge_study")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list-models")
    g = sub.add_parser("generate"); g.add_argument("tasks", nargs="+")
    g.add_argument("--n", type=int, default=3); g.add_argument("--temps", default="0.2,0.8,1.2")
    a = sub.add_parser("add"); a.add_argument("task"); a.add_argument("--workspace", required=True)
    a.add_argument("--kind", choices=["correct", "subtle", "wrong"], required=True)
    a.add_argument("--explanation", default="")
    sub.add_parser("candidates")
    ic = sub.add_parser("import-calibration"); ic.add_argument("attempts_dir")
    sub.add_parser("label")
    j = sub.add_parser("judge")
    j.add_argument("--conditions", default="minimal,rubric,with_explanation,pairwise")
    j.add_argument("--max-pairs", type=int, default=6)
    sub.add_parser("analyze")
    args = ap.parse_args()

    if config.MOCK:
        print("*** JUDGE_MOCK=1: Gemini is replaced by a fake. Use only to test the pipeline. ***")
    if args.cmd in ("generate", "judge") and not config.MOCK and "GEMINI_MODEL" not in os.environ:
        chosen = gemini.pick_model(gemini.list_models())
        if not chosen:
            raise SystemExit("could not pick a Gemini model: set GEMINI_MODEL in .env")
        os.environ["GEMINI_MODEL"] = chosen
        config.MODEL = config.GEN_MODEL = chosen
        print(f"using model {chosen} (set GEMINI_MODEL in .env to override)")
    if args.cmd == "list-models":
        for m in gemini.list_models():
            print(m)
    elif args.cmd == "generate":
        temps = [float(t) for t in args.temps.split(",")]
        for t in args.tasks:
            steps.generate(t, args.n, temps)
    elif args.cmd == "add":
        steps.add_from_workspace(args.task, args.workspace, args.explanation, args.kind)
    elif args.cmd == "candidates":
        for c in steps.all_candidates():
            m = json.loads((c / "meta.json").read_text(encoding="utf-8"))
            print(f"{m['task']}/{m['id']:<22} {m['source']}")
    elif args.cmd == "import-calibration":
        steps.import_calibration(args.attempts_dir)
    elif args.cmd == "label":
        steps.label()
    elif args.cmd == "judge":
        steps.judge([c.strip() for c in args.conditions.split(",")], args.max_pairs)
    elif args.cmd == "analyze":
        s = analyze()
        print((config.RESULTS / "results.md").read_text(encoding="utf-8"))
        if "WARNING" in s:
            print(f"\n!!! {s['WARNING']}")


if __name__ == "__main__":
    main()
