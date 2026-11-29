"""Figures for the final report, drawn from the files in docs/evidence/compare/.

  python charts.py [EVIDENCE_DIR]      writes EVIDENCE_DIR/figures/*.png
"""

import csv
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

ev = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "../../docs/evidence/compare")
out = os.path.join(ev, "figures")
os.makedirs(out, exist_ok=True)

for f in font_manager.findSystemFonts():
    if os.path.basename(f) in ("Inter-Regular.otf", "Inter-Medium.otf", "Inter-SemiBold.otf"):
        font_manager.fontManager.addfont(f)
plt.rcParams.update({
    "font.family": "Inter", "font.size": 9.5, "axes.titlesize": 11, "axes.titleweight": "semibold",
    "axes.titlelocation": "left", "axes.edgecolor": "#b0b0b0", "axes.linewidth": 0.8, "axes.labelcolor": "#191919",
    "xtick.color": "#666666", "ytick.color": "#666666", "axes.grid": True, "grid.color": "#e6e6e6",
    "grid.linewidth": 0.7, "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    "figure.dpi": 200, "savefig.bbox": "tight", "savefig.pad_inches": 0.12,
})
TEXT, MUTED = "#191919", "#666666"
# fixed categorical order (validated: scripts/validate_palette.js, light mode, all checks pass)
COLOR = {"polydb": "#257de0", "polydb-memory": "#f47230", "pg-jsonb": "#00b894", "pg+redis": "#f2a600"}
MARK = {"polydb": "o", "polydb-memory": "s", "pg-jsonb": "^", "pg+redis": "D"}
LABEL = {"polydb": "polydb (durable)", "polydb-memory": "polydb --memory", "pg-jsonb": "PostgreSQL 16 (jsonb)",
         "pg+redis": "PostgreSQL 16 + Redis 7"}
SYSTEMS = ["polydb", "polydb-memory", "pg-jsonb", "pg+redis"]

rows = list(csv.DictReader(open(os.path.join(ev, "summary.csv"))))


def get(system, workload, clients, size, field="median_ms"):
    for r in rows:
        if (r["system"], r["workload"], r["clients"], r["size"]) == (system, workload, str(clients), str(size)):
            return float(r[field])
    return None


sizes = sorted({int(r["size"]) for r in rows})

# ---- Figure 1: cross-model report latency vs data size (log-log)
fig, ax = plt.subplots(figsize=(6.4, 3.6))
for s in SYSTEMS:
    y = [get(s, "W3_report", 1, n) for n in sizes]
    lo = [get(s, "W3_report", 1, n, "min_rep_median_ms") for n in sizes]
    hi = [get(s, "W3_report", 1, n, "max_rep_median_ms") for n in sizes]
    ax.errorbar(sizes, y, yerr=[[a - b for a, b in zip(y, lo)], [b - a for a, b in zip(y, hi)]], color=COLOR[s],
                marker=MARK[s], markersize=6, linewidth=2, capsize=3, markeredgecolor="white", markeredgewidth=1,
                label=LABEL[s])
    dy = {"polydb": 5, "polydb-memory": -6}.get(s, 0)  # the two polydb arms end close together
    ax.annotate(f"{y[-1]:,.0f} ms", (sizes[-1], y[-1]), xytext=(8, dy), textcoords="offset points", va="center",
                color=TEXT, fontsize=8.5)
ax.set_xscale("log")
ax.set_yscale("log")
ax.set_xticks(sizes, [f"{n:,}" for n in sizes])
ax.set_xlim(sizes[0] * 0.7, sizes[-1] * 2.4)
ax.set_xlabel("Customers (orders = 2 × customers)")
ax.set_ylabel("Median latency per report (ms, log)")
ax.set_title(f"W3 cross-model report: PostgreSQL alone is {get('polydb', 'W3_report', 1, sizes[-1]) / get('pg-jsonb', 'W3_report', 1, sizes[-1]):.1f}× faster than polydb at {sizes[-1]:,}")
ax.legend(loc="upper left", fontsize=8.5)
fig.text(0, -0.04, "Median of 5 repetitions × 5 runs; whiskers: lowest and highest repetition median. "
         "Same answer on all systems at every size.", color=MUTED, fontsize=7.5)
fig.savefig(os.path.join(out, "fig-w3-report-scaling.png"))
plt.close(fig)

# ---- Figure 2: atomic write latency, 1 and 4 clients, at the largest size
n = sizes[-1]
fig, axes = plt.subplots(1, 2, figsize=(6.6, 3.0), sharey=True)
for ax, clients in zip(axes, (1, 4)):
    ys = [get(s, "W1_place_order", clients, n) for s in SYSTEMS]
    lo = [get(s, "W1_place_order", clients, n, "min_rep_median_ms") for s in SYSTEMS]
    hi = [get(s, "W1_place_order", clients, n, "max_rep_median_ms") for s in SYSTEMS]
    x = range(len(SYSTEMS))
    ax.bar(x, ys, width=0.62, color=[COLOR[s] for s in SYSTEMS], edgecolor="white", linewidth=2, zorder=2)
    ax.errorbar(x, ys, yerr=[[a - b for a, b in zip(ys, lo)], [b - a for a, b in zip(ys, hi)]], fmt="none",
                ecolor=MUTED, capsize=3, linewidth=1, zorder=3)
    for i, v in enumerate(ys):
        ax.text(i, hi[i] + 0.04, f"{v:.2f}", ha="center", va="bottom", fontsize=8.5, color=TEXT)
    ax.set_xticks(list(x), ["polydb", "polydb\n--memory", "PG\njsonb", "PG +\nRedis"], fontsize=8.5)
    ax.set_title(f"{clients} client{'s' if clients > 1 else ''}", fontsize=10)
    ax.grid(axis="x", visible=False)
axes[0].set_ylabel("Median latency per order (ms)")
fig.suptitle(f"W1 atomic three-model write at {n:,} customers", x=0.01, ha="left", fontsize=11, fontweight="semibold")
fig.text(0, -0.06, "Median of 5 repetitions × 400 orders; whiskers: lowest and highest repetition median. "
         "PG + Redis is two commits and is not atomic.", color=MUTED, fontsize=7.5)
fig.tight_layout()
fig.savefig(os.path.join(out, "fig-w1-write-latency.png"))
plt.close(fig)

# ---- Figure 3: before/after the expression hash join
js = [json.loads(l) for l in open(os.path.join(ev, "join-scaling.jsonl"))]
fig, ax = plt.subplots(figsize=(6.4, 3.4))
for label, color, mk, name in (("before", "#ec4647", "o", "before (nested loop)"),
                               ("after", COLOR["polydb"], "s", "after (expression hash join)")):
    pts = [(r["customers"], r["median_ms"]) for r in js if r.get("binary") == label]
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=color, marker=mk, markersize=6, linewidth=2, markeredgecolor="white", label=name)
    ax.annotate(f"{ys[-1] / 1000:,.1f} s" if ys[-1] > 1000 else f"{ys[-1]:,.0f} ms", (xs[-1], ys[-1]),
                xytext=(8, 0), textcoords="offset points", va="center", fontsize=8.5, color=TEXT)
ax.set_xscale("log")
ax.set_yscale("log")
xs = sorted({r["customers"] for r in js if "binary" in r})
ax.set_xticks(xs, [f"{v:,}" for v in xs])
ax.set_xlim(xs[0] * 0.75, xs[-1] * 2.2)
ax.set_xlabel("Customers (orders = 2 × customers)")
ax.set_ylabel("Median report latency (ms, log)")
ax.set_title("DEFECT-03: the same report before and after the planner change")
ax.legend(loc="upper left", fontsize=8.5)
fig.text(0, -0.04, "polydb --memory, same data and query; 5 runs per point (1 run before the fix at 20,000: 183 s). "
         "Answers identical at every size.", color=MUTED, fontsize=7.5)
fig.savefig(os.path.join(out, "fig-join-before-after.png"))
plt.close(fig)

# ---- Figure 4: crash consistency
cs = [json.loads(l) for l in open(os.path.join(ev, "crash-summary.jsonl"))]
fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.9), sharey=True)
order = ["polydb", "pg-jsonb", "pg+redis"]
for ax, mode, title in zip(axes, ("client", "server"), ("Application killed", "Server killed")):
    vals = [next(c for c in cs if c["system"] == s and c["mode"] == mode)["trials_that_broke_an_invariant"] for s in order]
    trials = next(c for c in cs if c["mode"] == mode)["trials"]
    ax.bar(range(3), vals, width=0.6, color=[COLOR[s] for s in order], edgecolor="white", linewidth=2, zorder=2)
    for i, v in enumerate(vals):
        ax.text(i, v + 0.6, f"{v} / {trials}", ha="center", fontsize=8.5, color=TEXT)
    ax.set_xticks(range(3), ["polydb", "PG jsonb", "PG + Redis\n(Redis killed)" if mode == "server" else "PG + Redis"],
                  fontsize=8.5)
    ax.set_title(title, fontsize=10)
    ax.set_ylim(0, trials)
    ax.grid(axis="x", visible=False)
axes[0].set_ylabel("Trials leaving a half-written order")
fig.suptitle("Crash consistency: SIGKILL at a random moment during a stream of orders", x=0.01, ha="left",
             fontsize=11, fontweight="semibold")
fig.text(0, -0.05, "30 trials per bar. No system lost an acknowledged order in any trial.", color=MUTED, fontsize=7.5)
fig.tight_layout()
fig.savefig(os.path.join(out, "fig-crash-consistency.png"))
plt.close(fig)
print("figures in", out)
