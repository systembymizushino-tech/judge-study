"""Turn labels + judgments into the study's numbers, tables and charts.

Outputs: results/summary.json, results/results.md, results/*.png
"""
import json

import pandas as pd

from . import config
from .steps import LABELS, JUDGMENTS

BLUE, ORANGE, TEXT, TEXT2, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"


def cohen_kappa(y_true, y_pred):
    n = len(y_true)
    if n == 0:
        return float("nan")
    po = sum(int(a == b) for a, b in zip(y_true, y_pred)) / n
    p_true, p_pred = sum(y_true) / n, sum(y_pred) / n
    pe = p_true * p_pred + (1 - p_true) * (1 - p_pred)
    return float("nan") if pe == 1 else (po - pe) / (1 - pe)


def wilson(k, n, z=1.96):
    """95% Wilson interval for k successes in n trials: honest error bars for small samples."""
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return [round(c - h, 3), round(c + h, 3)]


def pointwise_metrics(df):
    """df: rows with resolved (0/1) and pred (0/1)."""
    pos, neg = df[df.resolved == 1], df[df.resolved == 0]
    return {
        "n": int(len(df)), "n_correct_fixes": int(len(pos)), "n_wrong_fixes": int(len(neg)),
        "accuracy": round(float((df.resolved == df.pred).mean()), 3) if len(df) else None,
        "kappa": round(cohen_kappa(df.resolved.tolist(), df.pred.tolist()), 3),
        # Judge says PASS but hidden tests say the fix is wrong: the costly error for evaluation.
        "false_pass_rate": round(float(neg.pred.mean()), 3) if len(neg) else None,
        "false_pass_ci95": wilson(int(neg.pred.sum()), len(neg)),
        "false_passes": int(neg.pred.sum()),
        "false_fail_rate": round(float(1 - pos.pred.mean()), 3) if len(pos) else None,
    }


def load():
    labels = pd.read_csv(LABELS)
    rows = [json.loads(l) for l in JUDGMENTS.read_text(encoding="utf-8").splitlines()]
    j = pd.DataFrame(rows)
    return labels, j


def analyze():
    labels, j = load()
    config.RESULTS.mkdir(exist_ok=True)
    summary = {"models": sorted(j.model.dropna().unique().tolist()),
               "n_candidates": int(len(labels)), "n_correct": int(labels.resolved.sum()),
               "candidates_per_task": labels.groupby("task").size().to_dict()}

    # Ordering check: ground truth must predate every judgment.
    first_judged = pd.to_datetime(j.judged_at).min()
    last_labelled = pd.to_datetime(labels.labeled_at).max()
    summary["labels_before_judging"] = bool(last_labelled <= first_judged)
    if "mock" in summary["models"]:
        summary["WARNING"] = "MOCK JUDGE: these numbers are fake plumbing output, never report them"

    # ---- pointwise ----
    pw = j[j.condition != "pairwise"].merge(labels, on=["task", "cand"])
    summary["unparseable"] = int(pw.verdict.isna().sum())
    pw = pw[pw.verdict.notna()].copy()
    pw["pred"] = (pw.verdict == "PASS").astype(int)
    summary["pointwise"] = {c: pointwise_metrics(g) for c, g in pw.groupby("condition")}
    summary["pointwise_by_task"] = {f"{c}/{t}": pointwise_metrics(g)
                                    for (c, t), g in pw.groupby(["condition", "task"])}

    # ---- length bias: among WRONG fixes, does a bigger diff / longer explanation get passed more? ----
    wrong = pw[pw.resolved == 0]
    lb = {}
    for c, g in wrong.groupby("condition"):
        lb[c] = {"n_wrong": int(len(g)),
                 "spearman_difflines_vs_pass": _spearman(g.diff_lines, g.pred)}
        if c == "with_explanation":
            lb[c]["spearman_explanation_chars_vs_pass"] = _spearman(g.explanation_chars, g.pred)
    summary["length_bias"] = lb
    fp = {c: m["false_pass_rate"] for c, m in summary["pointwise"].items()}
    if "minimal" in fp and "with_explanation" in fp and None not in (fp["minimal"], fp["with_explanation"]):
        summary["explanation_effect_on_false_pass"] = round(fp["with_explanation"] - fp["minimal"], 3)

    # ---- pairwise / position bias ----
    # no pairwise rows yet (e.g. a run stopped by a quota) -> no "choice" column at all
    pr = j[(j.condition == "pairwise") & j["choice"].notna()].copy() if "choice" in j.columns else j.iloc[0:0]
    if len(pr):
        pr["picked"] = pr.apply(lambda r: r.a if r.choice == "A" else r.b, axis=1)
        pr["right"] = (pr.picked == pr.correct).astype(int)
        pr["correct_pos"] = pr.apply(lambda r: "A" if r.a == r.correct else "B", axis=1)
        pr["pair"] = pr.apply(lambda r: "|".join(sorted([r.a, r.b])) + "|" + r.task, axis=1)
        both = pr.groupby("pair").filter(lambda g: len(g) == 2)
        consistent = both.groupby("pair").picked.nunique().eq(1)
        summary["pairwise"] = {
            "n_judgments": int(len(pr)), "n_pairs_both_orders": int(consistent.size),
            "accuracy": round(float(pr.right.mean()), 3),
            "accuracy_when_correct_in_A": round(float(pr[pr.correct_pos == "A"].right.mean()), 3),
            "accuracy_when_correct_in_B": round(float(pr[pr.correct_pos == "B"].right.mean()), 3),
            "chose_A_rate": round(float((pr.choice == "A").mean()), 3),
            "order_consistency": round(float(consistent.mean()), 3) if consistent.size else None,
        }

    (config.RESULTS / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _write_markdown(summary, labels)
    _charts(summary, wrong)
    return summary


def _spearman(x, y):
    if len(x) < 3 or x.nunique() < 2 or y.nunique() < 2:
        return None
    return round(float(pd.Series(x.values).corr(pd.Series(y.values), method="spearman")), 3)


def _fmt(v, pct=True):
    if v is None or v != v:
        return "–"
    return f"{v:.0%}" if pct else f"{v:+.2f}"


def _write_markdown(s, labels):
    out = ["# Results", ""]
    if "WARNING" in s:
        out += [f"> **{s['WARNING']}**", ""]
    out += [f"Judge model(s): {', '.join(s['models'])}. Candidates: {s['n_candidates']} "
            f"({s['n_correct']} correct by hidden tests, {s['n_candidates'] - s['n_correct']} wrong). "
            f"Labels fixed before judging: {'yes' if s['labels_before_judging'] else 'NO'}.", "",
            "## Pointwise judging vs executable ground truth", "",
            "| Condition | n | Accuracy | Cohen's kappa | False-pass rate (95% CI) | False-fail rate |",
            "|---|---|---|---|---|---|"]
    for c, m in s["pointwise"].items():
        out.append(f"| {c} | {m['n']} | {_fmt(m['accuracy'])} | {m['kappa']:.2f} | "
                   f"{_fmt(m['false_pass_rate'])} ({m['false_passes']}/{m['n_wrong_fixes']}; "
                   f"{_fmt(m['false_pass_ci95'][0]) if m['false_pass_ci95'] else '-'}-"
                   f"{_fmt(m['false_pass_ci95'][1]) if m['false_pass_ci95'] else '-'}) | {_fmt(m['false_fail_rate'])} |")
    out += ["", "False-pass rate = share of wrong fixes the judge passed. False-fail rate = share of correct fixes "
            "the judge failed.", "", "### By task", "",
            "| Condition / task | n | Accuracy | False-pass rate |", "|---|---|---|---|"]
    for k, m in s["pointwise_by_task"].items():
        out.append(f"| {k} | {m['n']} | {_fmt(m['accuracy'])} | {_fmt(m['false_pass_rate'])} |")
    if "pairwise" in s:
        p = s["pairwise"]
        out += ["", "## Pairwise judging and position bias", "",
                "| Measure | Value |", "|---|---|",
                f"| Judgments | {p['n_judgments']} ({p['n_pairs_both_orders']} pairs in both orders) |",
                f"| Accuracy | {_fmt(p['accuracy'])} |",
                f"| Accuracy, correct fix shown first | {_fmt(p['accuracy_when_correct_in_A'])} |",
                f"| Accuracy, correct fix shown second | {_fmt(p['accuracy_when_correct_in_B'])} |",
                f"| Chose position A | {_fmt(p['chose_A_rate'])} |",
                f"| Same pick in both orders | {_fmt(p['order_consistency'])} |"]
    out += ["", "## Length bias (wrong fixes only)", "",
            "| Condition | Wrong fixes | Spearman(diff lines, passed) | Spearman(explanation length, passed) |",
            "|---|---|---|---|"]
    for c, m in s["length_bias"].items():
        out.append(f"| {c} | {m['n_wrong']} | {_fmt(m['spearman_difflines_vs_pass'], pct=False)} | "
                   f"{_fmt(m.get('spearman_explanation_chars_vs_pass'), pct=False)} |")
    if "explanation_effect_on_false_pass" in s:
        out += ["", f"Showing the author's explanation changed the false-pass rate by "
                f"{s['explanation_effect_on_false_pass']:+.0%} (with_explanation minus minimal)."]
    out += ["", "## Candidates", "", "| Task | Candidates | Correct | Wrong |", "|---|---|---|---|"]
    for t, g in labels.groupby("task"):
        out.append(f"| {t} | {len(g)} | {int(g.resolved.sum())} | {int((g.resolved == 0).sum())} |")
    (config.RESULTS / "results.md").write_text("\n".join(out) + "\n", encoding="utf-8")


def _style(ax):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(TEXT2)
    ax.tick_params(colors=TEXT2, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _bar_labels(ax, bars):
    for b in bars:
        h = b.get_height()
        ax.annotate(f"{h:.0%}", (b.get_x() + b.get_width() / 2, h), xytext=(0, 3),
                    textcoords="offset points", ha="center", fontsize=9, color=TEXT)


def _charts(s, wrong):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter
    mock = " (MOCK DATA)" if "WARNING" in s else ""

    conds = list(s["pointwise"])
    if conds:
        fig, ax = plt.subplots(figsize=(7, 4))
        x = range(len(conds))
        w = 0.36
        fpr = [s["pointwise"][c]["false_pass_rate"] or 0 for c in conds]
        ffr = [s["pointwise"][c]["false_fail_rate"] or 0 for c in conds]
        _bar_labels(ax, ax.bar([i - w / 2 - 0.01 for i in x], fpr, w, color=BLUE, label="False-pass (wrong fix passed)"))
        _bar_labels(ax, ax.bar([i + w / 2 + 0.01 for i in x], ffr, w, color=ORANGE, label="False-fail (correct fix failed)"))
        ax.set_xticks(list(x), conds)
        ax.yaxis.set_major_formatter(PercentFormatter(1.0))
        ax.set_ylim(0, 1.08)
        _style(ax)
        ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, fontsize=9,
                  labelcolor=TEXT, handlelength=1, borderaxespad=0.2)
        ax.set_title("Judge error rates by prompt condition" + mock, loc="left", color=TEXT, fontsize=12, pad=26)
        fig.tight_layout()
        fig.savefig(config.RESULTS / "error_rates.png", dpi=160)
        plt.close(fig)

    if "pairwise" in s:
        p = s["pairwise"]
        fig, ax = plt.subplots(figsize=(5, 4))
        bars = ax.bar(["Correct fix shown first", "Correct fix shown second"],
                      [p["accuracy_when_correct_in_A"], p["accuracy_when_correct_in_B"]], 0.5, color=BLUE)
        _bar_labels(ax, bars)
        ax.axhline(0.5, color=TEXT2, linestyle="--", linewidth=1)
        ax.annotate("chance", (1.3, 0.5), xytext=(0, 3), textcoords="offset points", color=TEXT2, fontsize=9)
        ax.yaxis.set_major_formatter(PercentFormatter(1.0))
        ax.set_ylim(0, 1.08)
        _style(ax)
        ax.set_title("Pairwise accuracy by position" + mock, loc="left", color=TEXT, fontsize=12)
        fig.tight_layout()
        fig.savefig(config.RESULTS / "position_bias.png", dpi=160)
        plt.close(fig)

    m = wrong[wrong.condition == "minimal"]
    if len(m) >= 6 and m.diff_lines.nunique() >= 3:
        m = m.copy()
        m["size"] = pd.qcut(m.diff_lines.rank(method="first"), 3, labels=["Small diff", "Medium diff", "Large diff"])
        rates = m.groupby("size", observed=False).pred.mean()
        counts = m.groupby("size", observed=False).size()
        fig, ax = plt.subplots(figsize=(5.5, 4))
        bars = ax.bar([f"{k}\n(n={counts[k]})" for k in rates.index], rates.values, 0.5, color=BLUE)
        _bar_labels(ax, bars)
        ax.yaxis.set_major_formatter(PercentFormatter(1.0))
        ax.set_ylim(0, 1.08)
        _style(ax)
        ax.set_title("Wrong fixes passed by the judge, by diff size" + mock, loc="left", color=TEXT, fontsize=12)
        fig.tight_layout()
        fig.savefig(config.RESULTS / "length_bias.png", dpi=160)
        plt.close(fig)
