"""
Analiza eksperimenta E (višejezični embedding modeli). Ulaz: results/multilingual/<model>.csv.
Izlaz: results/tables/E_multilingual_summary.csv, E_multilingual_tests.csv i ispis.
Testovi su upareni po pitanju: Wilcoxon (RR), egzaktni McNemar (Hit@5), bootstrap 95% CI za razliku MRR.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

MODELS = ["minilm", "e5", "bgem3"]
LABEL = {"minilm": "all-MiniLM-L6-v2", "e5": "multilingual-e5-base", "bgem3": "BGE-M3"}
rng = np.random.default_rng(2026)


def boot_ci(diff, n=10000):
    idx = rng.integers(0, len(diff), (n, len(diff)))
    means = diff[idx].mean(axis=1)
    return np.percentile(means, 2.5), np.percentile(means, 97.5)


def wilcoxon(x, y):
    return stats.wilcoxon(x, y).pvalue if (x != y).any() else 1.0


def mcnemar(x, y):
    n10, n01 = int(((x == 1) & (y == 0)).sum()), int(((x == 0) & (y == 1)).sum())
    return n10, n01, (stats.binomtest(n10, n10 + n01, 0.5).pvalue if n10 + n01 else 1.0)


def main():
    frames = [pd.read_csv(f"results/multilingual/{m}.csv") for m in MODELS
              if Path(f"results/multilingual/{m}.csv").exists()]
    d = pd.concat(frames)
    d = d.sort_values("question_id")
    keys = ["fusion", "variant", "correction", "rag_type", "alpha"]

    summary = (d.groupby(["model"] + keys)
               .agg(MRR=("reciprocal_rank", "mean"), hit_at_1=("hit_at_1", "mean"), hit_at_5=("hit_at_5", "mean"))
               .round(3).reset_index())
    out = Path("results/tables")
    summary.to_csv(out / "E_multilingual_summary.csv", index=False)

    rows = []
    base = d[d.model == "minilm"].set_index(keys + ["question_id"])
    for m in [x for x in MODELS if x != "minilm" and x in set(d.model)]:
        other = d[d.model == m].set_index(keys + ["question_id"])
        for k, g in other.groupby(level=keys):
            b = base.loc[k]
            g = g.loc[k].loc[b.index]
            x, y = g.reciprocal_rank.to_numpy(float), b.reciprocal_rank.to_numpy(float)
            lo, hi = boot_ci(x - y)
            n10, n01, p_mc = mcnemar(g.hit_at_5.to_numpy(), b.hit_at_5.to_numpy())
            rows.append(dict(zip(keys, k), model=m, MRR=x.mean(), MRR_minilm=y.mean(), diff=x.mean() - y.mean(),
                             ci_low=lo, ci_high=hi, wilcoxon_p=wilcoxon(x, y),
                             hit5=g.hit_at_5.mean(), hit5_minilm=b.hit_at_5.mean(),
                             mcnemar_n10=n10, mcnemar_n01=n01, mcnemar_p=p_mc))
    tests = pd.DataFrame(rows).round(4)
    tests.to_csv(out / "E_multilingual_tests.csv", index=False)

    pd.set_option("display.width", 200)
    for fusion in ("original", "matched"):
        for variant, corr in (("bs", 1), ("en", 1), ("en", 0)):
            s = summary[(summary.fusion == fusion) & (summary.variant == variant) & (summary.correction == corr)]
            print(f"\n=== {fusion} fusion, {variant}, correction={corr}: MRR / Hit@5")
            print(s.pivot_table(index=["rag_type", "model"], columns="alpha", values=["MRR", "hit_at_5"]))

    print("\n=== Friedman across α (bs, correction on), per model and fusion")
    for (m, fusion, rt), g in d[(d.variant == "bs") & (d.correction == 1)].groupby(["model", "fusion", "rag_type"]):
        rr = [g[g.alpha == a].sort_values("question_id").reciprocal_rank.to_numpy() for a in sorted(g.alpha.unique())]
        print(f"  {m:7s} {fusion:8s} {rt:6s} p = {stats.friedmanchisquare(*rr).pvalue:.4f}")

    print("\n=== vs. MiniLM (original fusion)")
    t = tests[tests.fusion == "original"]
    print(t[["model", "variant", "correction", "rag_type", "alpha", "MRR", "MRR_minilm", "ci_low", "ci_high",
             "wilcoxon_p", "hit5", "hit5_minilm", "mcnemar_p"]].to_string(index=False))


if __name__ == "__main__":
    main()
