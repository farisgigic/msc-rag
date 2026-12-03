"""
analyze_experiments.py — Statistička analiza eksperimenata iz run_experiments.py

Ulaz:
  results/retrieval_runs.csv   (eksperimenti A, B, C)
  results/generation_runs.csv  (eksperiment D, opcionalno)
  results/grading_sheet.csv    (ručne ocjene odgovora, opcionalno)

Izlaz:
  results/report.md            — sažetak sa tabelama i p-vrijednostima
  results/tables/*.csv         — tabele za rad
  results/figures/*.png        — grafikoni (300 dpi, čitljivi i u crno-bijeloj štampi)

Statistika: ista pitanja se postavljaju pod svim konfiguracijama, pa su uzorci
UPARENI — koriste se Friedman (više od dvije konfiguracije), Wilcoxon signed-rank
(dvije konfiguracije, kontinuirane mjere) i McNemar egzaktni test (binarne mjere).

Pokretanje:
    python scripts/thesis/analyze_experiments.py
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

RESULTS = Path("./results")
ALPHA_SIG = 0.05
# Standardna poruka iz SYSTEM_PROMPT-a kad kontekst ne sadrži odgovor (BS/EN)
REFUSAL_RE = (r"nemam (tu|ovu|te|tih|takv)\w* informacij|nemam podatk|"
              r"do not have (that|this|the|such) information")

# Validirana paleta (2 kategorije) + markeri/linije kao sekundarno kodiranje za štampu
COLORS = {"a": "#2a78d6", "b": "#eb6834"}
INK, MUTED, GRID = "#1f1f1e", "#6b6a63", "#e4e3dc"

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
    "font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "legend.frameon": False, "savefig.dpi": 300,
})


# ── Statistički testovi ───────────────────────────────────────────────────────

def mcnemar_exact(x: pd.Series, y: pd.Series) -> dict:
    """McNemar egzaktni test za uparene binarne ishode (0/1)."""
    b = int(((x == 1) & (y == 0)).sum())
    c = int(((x == 0) & (y == 1)).sum())
    p = 1.0 if b + c == 0 else stats.binomtest(b, b + c, 0.5).pvalue
    return {"discordant_x_only": b, "discordant_y_only": c, "p": p}


def wilcoxon_paired(x: pd.Series, y: pd.Series) -> dict:
    diff = (x - y).to_numpy()
    if np.allclose(diff, 0):
        return {"W": np.nan, "p": 1.0, "n_nonzero": 0}
    res = stats.wilcoxon(x, y)
    return {"W": res.statistic, "p": res.pvalue, "n_nonzero": int((diff != 0).sum())}


def holm(pvals: list[float]) -> list[float]:
    """Holm–Bonferroni korekcija za višestruka poređenja."""
    order = np.argsort(pvals)
    adjusted, running = [0.0] * len(pvals), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(pvals) - rank) * pvals[i]))
        adjusted[i] = running
    return adjusted


def fmt_p(p: float) -> str:
    if p is None or np.isnan(p):
        return "–"
    return "< 0.001" if p < 0.001 else f"{p:.3f}"


def md_table(df: pd.DataFrame, floatfmt: str = "{:.3f}") -> str:
    cols = list(df.columns)
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "---|" * len(cols)]
    for _, row in df.iterrows():
        cells = [floatfmt.format(v) if isinstance(v, (float, np.floating)) else str(v) for v in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


# ── Eksperiment A: α × strategija ─────────────────────────────────────────────

def analyze_a(df: pd.DataFrame, out: list[str], tables: Path, figs: Path) -> None:
    a = df[df.experiment == "A"]
    if a.empty:
        return
    ans = a[a.answerable]
    out.append("## Eksperiment A — hibridna pretraga (RQ1)\n")
    out.append(f"Pitanja s odgovorom u bazi: n = {ans.question_id.nunique()}\n")

    summary = (ans.groupby(["rag_type", "alpha"])
               .agg(hit_at_1=("hit_at_1", "mean"), hit_at_3=("hit_at_3", "mean"),
                    hit_at_5=("hit_at_5", "mean"), MRR=("reciprocal_rank", "mean"))
               .reset_index())
    summary.to_csv(tables / "A_retrieval_by_alpha.csv", index=False)
    out.append(md_table(summary) + "\n")

    # Friedman preko α nivoa + Holm-korigovani Wilcoxon: α=0.5 naspram ostalih
    for rag_type, g in ans.groupby("rag_type"):
        wide = g.pivot(index="question_id", columns="alpha", values="reciprocal_rank")
        fr = stats.friedmanchisquare(*[wide[c] for c in wide.columns])
        out.append(f"**{rag_type}** — Friedman (RR preko α): χ² = {fr.statistic:.2f}, p = {fmt_p(fr.pvalue)}\n")
        if 0.5 in wide.columns:
            others = [c for c in wide.columns if c != 0.5]
            raw = [wilcoxon_paired(wide[0.5], wide[c])["p"] for c in others]
            adj = holm(raw)
            rows = [f"α=0.5 vs α={c}: Δ MRR = {wide[0.5].mean() - wide[c].mean():+.3f}, p_Holm = {fmt_p(p)}"
                    for c, p in zip(others, adj)]
            out.append("- " + "\n- ".join(rows) + "\n")

    # Naive vs parent na istom α
    lines = []
    for alpha, g in ans.groupby("alpha"):
        wide = g.pivot(index="question_id", columns="rag_type", values="reciprocal_rank")
        if {"naive", "parent"} <= set(wide.columns):
            w = wilcoxon_paired(wide["naive"], wide["parent"])
            lines.append(f"α={alpha}: MRR naive {wide['naive'].mean():.3f} vs parent "
                         f"{wide['parent'].mean():.3f}, Wilcoxon p = {fmt_p(w['p'])}")
    if lines:
        out.append("Naive vs Parent-Document (Wilcoxon, RR):\n\n- " + "\n- ".join(lines) + "\n")

    # Pitanja bez odgovora: da li retrieval ikad odbije upit?
    un = a[~a.answerable]
    if not un.empty:
        fb = un.groupby(["rag_type", "alpha"]).fallback.mean().reset_index()
        out.append("Udio pravilno odbijenih pitanja bez odgovora (fallback na nivou pretrage):\n")
        out.append(md_table(fb) + "\n")

    # Grafikon: MRR po α
    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    for (rag_type, g), color, marker, ls in zip(summary.groupby("rag_type"), COLORS.values(),
                                                ["o", "s"], ["-", "--"]):
        ax.plot(g.alpha, g.MRR, color=color, marker=marker, linestyle=ls, linewidth=2,
                markersize=6, markeredgecolor="white", markeredgewidth=1.2,
                label="Naive RAG" if rag_type == "naive" else "Parent-Document RAG")
    ax.set_xlabel("α (0 = BM25, 1 = vektorska pretraga)")
    ax.set_ylabel("MRR")
    ax.set_xticks(sorted(summary.alpha.unique()))
    ax.set_ylim(0, 1)
    ax.legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(figs / "fig_A_mrr_by_alpha.png")
    plt.close(fig)


# ── Eksperimenti B i C: upareno poređenje dvije varijante ─────────────────────

def paired_two(df: pd.DataFrame, column: str, x_val, y_val, labels: tuple[str, str],
               title: str, fname: str, out: list[str], tables: Path, figs: Path) -> None:
    ans = df[df.answerable]
    metrics = ["hit_at_1", "hit_at_5", "reciprocal_rank"]
    summary = ans.groupby(column)[metrics].mean().reindex([x_val, y_val])
    summary.index = labels
    summary.to_csv(tables / f"{fname}.csv")
    out.append(md_table(summary.reset_index().rename(columns={"index": "varijanta"})) + "\n")

    wide = {m: ans.pivot(index="question_id", columns=column, values=m) for m in metrics}
    w = wilcoxon_paired(wide["reciprocal_rank"][x_val], wide["reciprocal_rank"][y_val])
    m1 = mcnemar_exact(wide["hit_at_1"][x_val], wide["hit_at_1"][y_val])
    m5 = mcnemar_exact(wide["hit_at_5"][x_val], wide["hit_at_5"][y_val])
    out.append(f"- Wilcoxon (RR): p = {fmt_p(w['p'])}\n"
               f"- McNemar (Hit@1): {m1['discordant_x_only']} vs {m1['discordant_y_only']} "
               f"neusklađenih parova, p = {fmt_p(m1['p'])}\n"
               f"- McNemar (Hit@5): {m5['discordant_x_only']} vs {m5['discordant_y_only']} "
               f"neusklađenih parova, p = {fmt_p(m5['p'])}\n")

    # Grafikon: grupisani stupci Hit@1 / Hit@5 / MRR, dvije varijante
    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    xs, width = np.arange(len(metrics)), 0.36
    for i, (label, color, hatch) in enumerate(zip(labels, COLORS.values(), ["", "////"])):
        vals = summary.loc[label, metrics].to_numpy()
        bars = ax.bar(xs + (i - 0.5) * (width + 0.02), vals, width, color=color,
                      hatch=hatch, edgecolor="white", linewidth=0.8, label=label)
        ax.bar_label(bars, fmt="%.2f", fontsize=7, color=INK, padding=1)
    ax.set_xticks(xs, ["Hit@1", "Hit@5", "MRR"])
    ax.set_ylim(0, 1.25)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_title(title, fontsize=9, color=INK)
    ax.legend(loc="upper center", ncols=2, fontsize=8, bbox_to_anchor=(0.5, 1.02))
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    fig.savefig(figs / f"fig_{fname}.png")
    plt.close(fig)


def analyze_b(df, out, tables, figs):
    b = df[df.experiment == "B"]
    if b.empty:
        return
    out.append("## Eksperiment B — fuzzy korekcija upita s tipfelerima\n")
    paired_two(b, "query_correction", True, False, ("S korekcijom", "Bez korekcije"),
               "Upiti s tipfelerima", "B_typo_correction", out, tables, figs)
    n_corr = (b[b.query_correction].corrections != "[]").sum()
    out.append(f"Upita s tipfelerima u kojima je korekcija nešto promijenila: {n_corr}/{b[b.query_correction].shape[0]}\n")
    # Lažne korekcije: ispravno napisana pitanja (eksperiment A, BS) koja je korekcija ipak izmijenila
    a = df[(df.experiment == "A") & (df.variant == "bs")]
    if not a.empty:
        first = a.drop_duplicates("question_id")
        n_false = (first.corrections != "[]").sum()
        out.append(f"Lažne korekcije (ispravno napisana pitanja koja je korekcija izmijenila): "
                   f"{n_false}/{len(first)} ({n_false / len(first):.0%})\n")


def analyze_c(df, out, tables, figs):
    c = df[df.experiment == "C"]
    if c.empty:
        return
    out.append("## Eksperiment C — bosanski vs engleski upiti (RQ3)\n")
    paired_two(c, "variant", "bs", "en", ("Bosanski", "Engleski"),
               "Jezik upita", "C_language", out, tables, figs)


# ── Eksperiment D: modeli ─────────────────────────────────────────────────────

def analyze_d(gen: pd.DataFrame, out: list[str], tables: Path, figs: Path) -> None:
    out.append("## Eksperiment D — poređenje modela (RQ2)\n")
    gen["error"] = gen["error"].fillna("")
    n_err = (gen.error != "").sum()
    out.append(f"Ukupno poziva: {len(gen)}, grešaka (isključene iz analize): {n_err}\n")
    ok = gen[(gen.error == "") & (gen.fallback == 0)]
    src = ok.groupby("model").token_source.value_counts().unstack(fill_value=0)
    out.append("Izvor broja tokena (api = usage_metadata iz API-ja):\n\n" + md_table(src.reset_index()) + "\n")

    bs = ok[ok.variant == "bs"]
    summary = (bs.groupby("model")
               .agg(n=("latency", "size"),
                    latency_median=("latency", "median"),
                    latency_iqr=("latency", lambda s: s.quantile(0.75) - s.quantile(0.25)),
                    generation_median=("generation_time", "median"),
                    tps_median=("tokens_per_second", "median"),
                    prompt_tokens_mean=("prompt_tokens", "mean"),
                    completion_tokens_mean=("completion_tokens", "mean"))
               .reset_index())
    summary.to_csv(tables / "D_models.csv", index=False)
    out.append(md_table(summary, "{:.2f}") + "\n")

    # Upareno po pitanju: medijana preko ponavljanja, pa Wilcoxon
    per_q = bs.groupby(["question_id", "model"])[["latency", "tokens_per_second"]].median().unstack()
    models = sorted(bs.model.unique())
    if len(models) == 2:
        for metric in ["latency", "tokens_per_second"]:
            wide = per_q[metric].dropna()
            w = wilcoxon_paired(wide[models[0]], wide[models[1]])
            out.append(f"- Wilcoxon ({metric}, {models[0]} vs {models[1]}, n = {len(wide)}): p = {fmt_p(w['p'])}\n")

    # Odbijanje odgovora (standardna poruka "nemam tu informaciju") — automatski,
    # bez ručne ocjene. Uslovljeno time da li je pretraga vratila tačan izvor.
    gen_ok = gen[gen.error == ""].copy()
    gen_ok["refused"] = gen_ok.answer.fillna("").str.contains(REFUSAL_RE, case=False, regex=True).astype(int)
    ref = (gen_ok.groupby(["model", "variant", "answerable"])
           .agg(n=("refused", "size"), refusal_rate=("refused", "mean")).reset_index())
    ref.to_csv(tables / "D_refusals.csv", index=False)
    out.append("Udio odbijenih odgovora (automatski, po standardnoj poruci):\n\n" + md_table(ref) + "\n")
    ans = gen_ok[(gen_ok.variant == "bs") & (gen_ok.answerable.astype(str) == "True")]
    by_hit = (ans.groupby(["model", "hit_at_5"])
              .agg(n=("refused", "size"), refusal_rate=("refused", "mean")).reset_index())
    by_hit.to_csv(tables / "D_refusals_by_hit.csv", index=False)
    out.append("Odbijanje kod BS pitanja s odgovorom, prema Hit@5 pretrage "
               "(Hit@5 = 0 → model nije dobio tačan izvor):\n\n" + md_table(by_hit) + "\n")
    miss = ans[ans.hit_at_5 == 0].pivot_table(index=["question_id", "repeat"], columns="model",
                                              values="refused").dropna()
    if len(models) == 2 and len(miss):
        m = mcnemar_exact(miss[models[0]].astype(int), miss[models[1]].astype(int))
        out.append(f"- McNemar (odbijanje kad Hit@5 = 0, {models[0]} vs {models[1]}, "
                   f"n = {len(miss)} parova): {m['discordant_x_only']} vs {m['discordant_y_only']} "
                   f"neusklađenih, p = {fmt_p(m['p'])}\n")

    # Grafikon: latencija po modelu
    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    data = [bs[bs.model == m].latency for m in models]
    bp = ax.boxplot(data, patch_artist=True, widths=0.5, showfliers=True,
                    medianprops={"color": INK, "linewidth": 1.5},
                    flierprops={"marker": "o", "markersize": 3, "markeredgecolor": MUTED})
    for patch, color, hatch in zip(bp["boxes"], COLORS.values(), ["", "////"]):
        patch.set_facecolor(color)
        patch.set_hatch(hatch)
        patch.set_edgecolor("white")
    ax.set_xticks(range(1, len(models) + 1), models, fontsize=8)
    ax.set_ylabel("Latencija (s)")
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    fig.savefig(figs / "fig_D_latency.png")
    plt.close(fig)


def analyze_grades(path: Path, out: list[str], tables: Path) -> None:
    g = pd.read_csv(path, dtype=str).fillna("")
    llm = g[(g.grade_2 != "") & g.grader_2.str.contains("LLM")]
    if not llm.empty:
        out.append("## LLM ocjene odgovora (NEPOTVRĐENE — služe kao pomoć, ne kao rezultat)\n")
        dist = (llm.groupby(["model", "variant", "answerable"]).grade_2
                .value_counts().unstack(fill_value=0).reset_index())
        dist.to_csv(tables / "grades_llm.csv", index=False)
        out.append(md_table(dist) + "\n")
    graded = g[g.grade != ""]
    out.append("## Ručna ocjena odgovora\n")
    if graded.empty:
        out.append(f"Još nema ocjena u `{path}` (kolona `grade`: correct / partial / incorrect / refused).\n")
        return
    out.append(f"Ocijenjeno: {len(graded)}/{len(g)} odgovora\n")
    dist = (graded.groupby(["model", "variant", "answerable"]).grade
            .value_counts(normalize=True).unstack(fill_value=0).reset_index())
    dist.to_csv(tables / "grades.csv", index=False)
    out.append(md_table(dist) + "\n")

    graded = graded.assign(correct=(graded.grade == "correct").astype(int))
    models = sorted(graded.model.unique())
    if len(models) == 2:
        wide = graded[(graded.variant == "bs") & (graded.answerable.str.upper() == "TRUE")].pivot(index="question_id", columns="model", values="correct").dropna()
        m = mcnemar_exact(wide[models[0]], wide[models[1]])
        out.append(f"- McNemar (tačni odgovori, {models[0]} vs {models[1]}, n = {len(wide)}): p = {fmt_p(m['p'])}\n")

    two = g[(g.grade != "") & (g.grade_2 != "")].copy()
    # LLM ocjenjivač je pravilno odbijanje kod pitanja bez odgovora označavao kao
    # "correct"; ručne ocjene koriste "refused" — ista kategorija, usklađuje se.
    unans = (two.answerable.str.upper() != "TRUE") & (two.grade_2 == "correct")
    two.loc[unans, "grade_2"] = "refused"
    if len(two) >= 10:
        cats = ["correct", "partial", "incorrect", "refused"]
        cm = pd.crosstab(two.grade, two.grade_2).reindex(index=cats, columns=cats, fill_value=0).to_numpy()
        n = cm.sum()
        po = np.trace(cm) / n
        pe = (cm.sum(0) * cm.sum(1)).sum() / n ** 2
        kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0
        out.append(f"- Slaganje ocjenjivača: Cohen's κ = {kappa:.2f}, sirovo slaganje {po:.0%} (n = {n})\n")
        ans2 = two[two.answerable.str.upper() == "TRUE"]
        dis = ans2[ans2.grade != ans2.grade_2]
        if len(dis):
            out.append("- Neslaganja (pitanja s odgovorom):\n\n" + md_table(dis[["row_id", "question_id", "model", "grade", "grade_2"]]) + "\n")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Analiza eksperimenata")
    parser.add_argument("--results", default=str(RESULTS))
    args = parser.parse_args()
    results = Path(args.results)
    tables, figs = results / "tables", results / "figures"
    tables.mkdir(parents=True, exist_ok=True)
    figs.mkdir(parents=True, exist_ok=True)

    out = ["# Rezultati eksperimenata\n"]
    retrieval = results / "retrieval_runs.csv"
    if retrieval.exists():
        df = pd.read_csv(retrieval)
        df["answerable"] = df["answerable"].astype(str) == "True"
        analyze_a(df, out, tables, figs)
        analyze_b(df, out, tables, figs)
        analyze_c(df, out, tables, figs)
    generation = results / "generation_runs.csv"
    if generation.exists():
        analyze_d(pd.read_csv(generation), out, tables, figs)
    grading = results / "grading_sheet.csv"
    if grading.exists():
        analyze_grades(grading, out, tables)

    report = results / "report.md"
    report.write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))
    print(f"\nIzvještaj: {report}\nTabele: {tables}/\nGrafikoni: {figs}/")


if __name__ == "__main__":
    main()
