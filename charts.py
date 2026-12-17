"""
Report figures for ScholarMatch AI.

Owner: Krushit Moradiya (Team 13)

What it does
------------
Reads the tables that eval/metrics.py writes (run that first) and saves
these PNG figures to results/figures/, numbered in report order:

    fig1_accuracy_f1.png   accuracy and macro F1 per system x prompt
    fig2_fn_fp.png         false negatives vs. false positives per system x prompt
    fig3_confusion.png     confusion matrices, one panel per system x prompt
    fig4_flip_rates.png    name-swap (fairness) and paraphrase flip rates

Each figure has its own function (fig_accuracy, fig_errors, fig_confusion,
fig_flips). Colors and fonts are set once at the top of the file.

How to run (from the repo root)
-------------------------------
    python eval/charts.py
"""

import csv
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
METRICS_DIR = os.path.join(REPO_ROOT, "results", "metrics")
FIG_DIR = os.path.join(REPO_ROOT, "results", "figures")

# Validated categorical slots (light mode) and text inks
SERIES_1 = "#257de0"   # blue
SERIES_2 = "#f47230"   # orange
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e5e5e5"
SURFACE = "#ffffff"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "text.color": TEXT,
    "axes.labelcolor": TEXT_2,
    "axes.edgecolor": GRID,
    "xtick.color": TEXT_2,
    "ytick.color": TEXT_2,
    "axes.titleweight": "bold",
    "axes.titlesize": 12,
    "axes.titlelocation": "left",
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.dpi": 200,
    "savefig.bbox": "tight",
})


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def style_axes(ax, percent=False):
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0)
    ax.tick_params(axis="x", length=0, pad=6)
    if percent:
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))


def percent_label(v):
    """0.9 -> "90%", 0.925 -> "92.5%" (one decimal only when needed)."""
    pct = round(v * 100, 1)
    return f"{pct:.0f}%" if pct == int(pct) else f"{pct:.1f}%"


def grouped_bars(ax, labels, series, percent=False, ymax=None):
    """series: list of (name, values, color). None values are drawn as 'n/a'."""
    n = len(series)
    width = 0.36 if n == 2 else 0.7
    gap = 0.03
    for i, (name, values, color) in enumerate(series):
        offset = (i - (n - 1) / 2) * (width + gap)
        xs = [x + offset for x in range(len(labels))]
        heights = [v if v is not None else 0 for v in values]
        bars = ax.bar(xs, heights, width=width, color=color, label=name,
                      edgecolor=SURFACE, linewidth=0)
        for bar, v in zip(bars, values):
            text = "n/a" if v is None else (percent_label(v) if percent else f"{v:g}")
            ax.annotate(text, (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                        xytext=(0, 3), textcoords="offset points", ha="center",
                        va="bottom", fontsize=8.5, color=TEXT)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels)
    style_axes(ax, percent)
    if ymax is not None:
        ax.set_ylim(0, ymax)
    if n > 1:
        ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0),
                  ncol=n, fontsize=9, handlelength=1, handleheight=1,
                  borderaxespad=0.2)


def wrap(label):
    return label.replace(" ", "\n", 1)


def fig_accuracy(rows):
    labels = [wrap(r["config"]) for r in rows]
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    grouped_bars(ax, labels, [
        ("Accuracy", [num(r["accuracy"]) for r in rows], SERIES_1),
        ("Macro F1", [num(r["macro_f1"]) for r in rows], SERIES_2),
    ], percent=True, ymax=1.12)
    ax.set_title("Accuracy and macro F1 on the test profiles", pad=26)
    fig.savefig(os.path.join(FIG_DIR, "fig1_accuracy_f1.png"))
    plt.close(fig)


def fig_errors(rows):
    labels = [wrap(r["config"]) for r in rows]
    fn = [num(r["fn_count"]) for r in rows]
    fp = [num(r["fp_count"]) for r in rows]
    top = max([v for v in fn + fp if v is not None] + [1])
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    grouped_bars(ax, labels, [
        ("False negatives (eligible student told Not Eligible)", fn, SERIES_1),
        ("False positives (told Eligible when not)", fp, SERIES_2),
    ], ymax=top * 1.25 + 0.5)
    ax.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
    ax.set_ylabel("Predictions (all repeats)")
    ax.set_title("Costly errors: false negatives vs. false positives", pad=26)
    fig.savefig(os.path.join(FIG_DIR, "fig2_fn_fp.png"))
    plt.close(fig)


def fig_flips(rows):
    labels = [wrap(r["config"]) for r in rows]
    swap = [num(r["name_swap_flip_rate"]) for r in rows]
    para = [num(r["paraphrase_flip_rate"]) for r in rows]
    top = max([v for v in swap + para if v is not None] + [0.1])
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    grouped_bars(ax, labels, [
        ("Name swap (fairness)", swap, SERIES_1),
        ("Paraphrase (reliability)", para, SERIES_2),
    ], percent=True, ymax=min(1.15, top * 1.3 + 0.02))
    ax.set_title("Decision flip rate vs. the base profile (lower is better)", pad=26)
    fig.savefig(os.path.join(FIG_DIR, "fig4_flip_rates.png"))
    plt.close(fig)


def fig_confusion(summary_rows):
    order = [r["config"] for r in summary_rows]
    mats = {}
    for path in glob.glob(os.path.join(METRICS_DIR, "confusion_*.csv")):
        data = read_csv(path)
        if not data:
            continue
        name = os.path.basename(path)[len("confusion_"):-4]
        cfg = next((c for c in order if c.lower().replace(" ", "_") == name), name)
        mats[cfg] = data
    cfgs = [c for c in order if c in mats]
    if not cfgs:
        return

    short = {"Eligible": "Eligible", "Not Eligible": "Not\neligible",
             "Needs More Information": "Needs\nmore info", "Parse failure": "Parse\nfailure"}
    cmap = LinearSegmentedColormap.from_list("blues", ["#f3f8fe", "#257de0", "#0b3d78"])
    cols_n = min(3, len(cfgs))
    rows_n = (len(cfgs) + cols_n - 1) // cols_n
    fig, axes = plt.subplots(rows_n, cols_n, figsize=(3.4 * cols_n, 3.3 * rows_n),
                             squeeze=False)
    for ax in axes.flat[len(cfgs):]:
        ax.axis("off")

    for ax, cfg in zip(axes.flat, cfgs):
        data = mats[cfg]
        truths = [r["truth \\ predicted"] for r in data]
        preds = [k for k in data[0].keys() if k != "truth \\ predicted"]
        grid = [[int(r[p]) for p in preds] for r in data]
        vmax = max(max(row) for row in grid) or 1
        ax.imshow(grid, cmap=cmap, vmin=0, vmax=vmax, aspect="auto")
        for i, row in enumerate(grid):
            for j, v in enumerate(row):
                ax.text(j, i, str(v), ha="center", va="center", fontsize=10,
                        color="white" if v > vmax * 0.55 else TEXT,
                        fontweight="bold" if i == j else "normal")
        ax.set_xticks(range(len(preds)))
        ax.set_xticklabels([short.get(p, p) for p in preds], fontsize=8)
        ax.set_yticks(range(len(truths)))
        ax.set_yticklabels([short.get(t, t) for t in truths], fontsize=8)
        ax.set_xlabel("Predicted", fontsize=8.5)
        ax.set_ylabel("Ground truth", fontsize=8.5)
        ax.set_title(cfg, fontsize=10.5)
        ax.tick_params(length=0)
        for s in ax.spines.values():
            s.set_visible(False)

    fig.suptitle("Confusion matrices on the test profiles (diagonal = correct)",
                 x=0.02, ha="left", fontweight="bold", fontsize=12)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "fig3_confusion.png"))
    plt.close(fig)


def main():
    summary_path = os.path.join(METRICS_DIR, "summary.csv")
    if not os.path.exists(summary_path):
        raise SystemExit("results/metrics/summary.csv not found - run eval/metrics.py first")
    os.makedirs(FIG_DIR, exist_ok=True)
    rows = read_csv(summary_path)
    fig_accuracy(rows)
    fig_errors(rows)
    fig_flips(rows)
    fig_confusion(rows)
    print(f"Figures written to {FIG_DIR}")


if __name__ == "__main__":
    main()
