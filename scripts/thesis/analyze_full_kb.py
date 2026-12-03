"""
Analiza eksperimenta skaliranja (I): retrieval na punoj bazi (44 PDF-a + 123 HTML stranice kurikuluma)
u poređenju sa indeksom od 6 dokumenata iz rada. Ulaz: results/multilingual/<model>.csv (6 dokumenata)
i results/full_kb/<model>.csv (puna baza), oba iz run_multilingual_retrieval.py.
Izlaz: results/tables/I_full_kb_summary.csv, I_full_kb_tests.csv i ispis.
Testovi su upareni po pitanju: Wilcoxon (RR), egzaktni McNemar (Hit@5), bootstrap 95% CI za razliku MRR.
"""
from pathlib import Path

import pandas as pd

from analyze_multilingual import LABEL, MODELS, boot_ci, mcnemar, wilcoxon

KEYS = ["fusion", "variant", "correction", "rag_type", "alpha"]


def load(kb, path):
    frames = [pd.read_csv(f"{path}/{m}.csv") for m in MODELS if Path(f"{path}/{m}.csv").exists() and Path(f"{path}/{m}.csv").stat().st_size > 200]
    d = pd.concat(frames)
    d["kb"] = kb
    return d


def main():
    # Na punoj bazi se mjeri samo fuzija koju aplikacija stvarno koristi (original)
    full = load("full", "results/full_kb")
    full = full[full.fusion == "original"]
    small = load("kb6", "results/multilingual")
    small = small[small.model.isin(set(full.model)) & (small.fusion == "original")]
    d = pd.concat([small, full]).sort_values("question_id")

    summary = (d.groupby(["kb", "model"] + KEYS)
               .agg(MRR=("reciprocal_rank", "mean"), hit_at_1=("hit_at_1", "mean"), hit_at_5=("hit_at_5", "mean"))
               .round(3).reset_index())
    out = Path("results/tables")
    summary.to_csv(out / "I_full_kb_summary.csv", index=False)

    rows = []
    for m in sorted(set(full.model), key=MODELS.index):
        a = full[full.model == m].set_index(KEYS + ["question_id"])
        b = small[small.model == m].set_index(KEYS + ["question_id"])
        for k, g in a.groupby(level=KEYS):
            s = b.loc[k]
            g = g.loc[k].loc[s.index]
            x, y = g.reciprocal_rank.to_numpy(float), s.reciprocal_rank.to_numpy(float)
            lo, hi = boot_ci(x - y)
            n10, n01, p_mc = mcnemar(g.hit_at_5.to_numpy(), s.hit_at_5.to_numpy())
            rows.append(dict(zip(KEYS, k), model=m, MRR_full=x.mean(), MRR_kb6=y.mean(), diff=x.mean() - y.mean(),
                             ci_low=lo, ci_high=hi, wilcoxon_p=wilcoxon(x, y),
                             hit5_full=g.hit_at_5.mean(), hit5_kb6=s.hit_at_5.mean(),
                             mcnemar_n10=n10, mcnemar_n01=n01, mcnemar_p=p_mc))
    tests = pd.DataFrame(rows).round(4)
    tests.to_csv(out / "I_full_kb_tests.csv", index=False)

    pd.set_option("display.width", 220)
    for fusion in ("original",):
        for variant, corr in (("bs", 1), ("en", 0)):
            s = summary[(summary.fusion == fusion) & (summary.variant == variant) & (summary.correction == corr)]
            print(f"\n=== {fusion} fusion, {variant}, correction={corr}: MRR / Hit@5")
            print(s.pivot_table(index=["rag_type", "model", "kb"], columns="alpha", values=["MRR", "hit_at_5"]))

    print("\n=== Puna baza vs. 6 dokumenata (original fusion)")
    t = tests[(tests.fusion == "original") & ~((tests.variant == "en") & (tests.correction == 1))]
    print(t[["model", "variant", "correction", "rag_type", "alpha", "MRR_kb6", "MRR_full", "ci_low", "ci_high",
             "wilcoxon_p", "hit5_kb6", "hit5_full", "mcnemar_n10", "mcnemar_n01", "mcnemar_p"]].to_string(index=False))
    print("\nModeli:", ", ".join(LABEL[m] for m in sorted(set(full.model), key=MODELS.index)))


if __name__ == "__main__":
    main()
