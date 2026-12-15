"""Fig. 1 of the IJCSMC paper: pipeline of the evaluated RAG assistant and the factors studied.
Run from chatbot/:  venv/bin/python ../documentation/make_architecture_figure.py"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from pathlib import Path

OUT = Path("../documentation/figures"); OUT.mkdir(exist_ok=True)
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
                     "font.size": 8, "savefig.dpi": 300})

fig, ax = plt.subplots(figsize=(6.6, 3.3))
ax.set_xlim(0, 100); ax.set_ylim(0, 50); ax.axis("off")


def box(x, y, w, h, text, fill="white", bold=False, size=8, color="black"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="square,pad=0", linewidth=0.8,
                                edgecolor="black", facecolor=fill))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size,
            fontweight="bold" if bold else "normal", color=color, linespacing=1.15)


def arrow(x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops={"arrowstyle": "-|>", "color": "black", "linewidth": 0.8, "mutation_scale": 8})


# Top banner: evaluation set
box(1, 44, 98, 5, "Evaluation set: 50 questions × {Bosnian, English, misspelled}  ·  40 answerable + 10 unanswerable",
    fill="black", bold=True, color="white")

# Pipeline stages
stages = [
    ("Knowledge base\n(Sec. IV-B)", ["6 official PDFs\n101 pages, Bosnian"]),
    ("Chunking\n(Exp. A)", ["Naive RAG\n800 chars", "Parent-Document\n400 → 2000 chars"]),
    ("Query processing\n(Exp. B, C)", ["Fuzzy correction\n(RapidFuzz)", "Bosnian vs.\nEnglish query"]),
    ("Hybrid retrieval\n(Exp. A)", ["Vector (MiniLM)\n+ BM25", "α = 0 … 1\ntop k = 5"]),
    ("Generation\n(Exp. D)", ["gpt-oss-120b\n(Groq)", "Gemini 3.8\nFlash"]),
]
w, gap = 16.4, 4.0
for i, (title, items) in enumerate(stages):
    x = 1 + i * (w + gap)
    box(x, 31, w, 9, title, fill="#d9d9d9", bold=True)
    if i < len(stages) - 1:
        arrow(x + w + 0.3, 35.5, x + w + gap - 0.3, 35.5)
    for j, item in enumerate(items):
        box(x + 1, 19 - j * 11, w - 2, 8, item)
        if j == 0:
            arrow(x + w / 2, 31, x + w / 2, 27)

# Bottom banner: measured outcomes
box(1, 0.5, 98, 4.5, "Measured: Hit@k, MRR  ·  latency, tokens/s, tokens  ·  refusal rate  ·  manual correctness grade",
    fill="black", bold=True, color="white")

fig.tight_layout(pad=0.2)
fig.savefig(OUT / "fig0_architecture.png")
plt.close(fig)
print("written", OUT / "fig0_architecture.png")
