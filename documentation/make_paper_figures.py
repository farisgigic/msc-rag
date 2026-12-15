"""English-labelled figures for the IJCSMC paper, built from chatbot/results.
Run from chatbot/:  venv/bin/python ../documentation/make_paper_figures.py"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from pathlib import Path

OUT = Path("../documentation/figures"); OUT.mkdir(exist_ok=True)
C1, C2 = "#2a78d6", "#eb6834"
INK, MUTED, GRID = "#1f1f1e", "#6b6a63", "#e4e3dc"
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
    "font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
    "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "legend.frameon": False, "savefig.dpi": 300})

# Fig. 1 — MRR and Hit@5 vs alpha
a = pd.read_csv("results/tables/A_retrieval_by_alpha.csv")
fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.5), sharex=True)
for ax, metric, label in [(axes[0], "MRR", "MRR"), (axes[1], "hit_at_5", "Hit@5")]:
    for rt, c, mk, ls, name in [("naive", C1, "o", "-", "Naive RAG"), ("parent", C2, "s", "--", "Parent-Document")]:
        s = a[a.rag_type == rt].sort_values("alpha")
        ax.plot(s.alpha, s[metric], color=c, marker=mk, linestyle=ls, linewidth=1.6, markersize=4.5, label=name)
    ax.set_xlabel("α  (0 = BM25 only, 1 = vector only)"); ax.set_ylabel(label)
    ax.set_xticks([0, .25, .5, .75, 1]); ax.set_ylim(0, 0.75); ax.grid(axis="x", visible=False)
axes[0].legend(loc="lower left", fontsize=8)
fig.tight_layout(); fig.savefig(OUT / "fig1_retrieval_alpha.png"); plt.close(fig)

# Fig. 2 — latency per model (Bosnian, all repeats)
g = pd.read_csv("results/generation_runs.csv"); g = g[g.error.isna() & (g.variant == "bs")]
names = {"openai/gpt-oss-120b": "gpt-oss-120b (Groq)", "gemini-3.8-flash": "Gemini 3.8 Flash"}
order = ["openai/gpt-oss-120b", "gemini-3.8-flash"]
fig, ax = plt.subplots(figsize=(3.4, 2.5))
bp = ax.boxplot([g[g.model == m].latency for m in order], patch_artist=True, widths=0.5,
                medianprops={"color": INK, "linewidth": 1.5},
                flierprops={"marker": "o", "markersize": 3, "markeredgecolor": MUTED})
for patch, c, h in zip(bp["boxes"], [C1, C2], ["", "////"]):
    patch.set_facecolor(c); patch.set_hatch(h); patch.set_edgecolor("white")
ax.set_xticks([1, 2], [names[m] for m in order], fontsize=8)
ax.set_ylabel("End-to-end latency (s)"); ax.set_yscale("log"); ax.grid(axis="x", visible=False)
fig.tight_layout(); fig.savefig(OUT / "fig2_latency.png"); plt.close(fig)
print("written", list(OUT.glob("*.png")))
