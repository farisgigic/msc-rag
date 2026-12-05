"""
Upareno statističko poređenje dvije eval.py konfiguracije (po pitanju), kao u radu:
  ΔMRR s 95 % bootstrap CI (10.000 uzoraka), Wilcoxon (reciprocal rank),
  egzaktni McNemar (Hit@1, Hit@5), razlika stope odbijanja na pitanjima bez odgovora.

  venv/bin/python scripts/compare_configs.py baseline_minilm final
  venv/bin/python scripts/compare_configs.py baseline_minilm final --out results/tables/OPT_baseline_vs_final.csv

Ulaz: results/optimization/<config>.csv. Porede se samo pitanja prisutna u oba runa.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

B, SEED = 10_000, 42


def mcnemar_exact(a: np.ndarray, b: np.ndarray) -> tuple[int, int, float]:
    n10 = int(((a == 1) & (b == 0)).sum())   # samo stari pogađa
    n01 = int(((a == 0) & (b == 1)).sum())   # samo novi pogađa
    p = stats.binomtest(min(n10, n01), n10 + n01, 0.5).pvalue if n10 + n01 else 1.0
    return n10, n01, p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    old = pd.read_csv(f"results/optimization/{args.old}.csv")
    new = pd.read_csv(f"results/optimization/{args.new}.csv")
    keys = ["rag_type", "variant", "set", "question_id"]
    m = old.merge(new, on=keys, suffixes=("_o", "_n"))
    rng = np.random.default_rng(SEED)
    rows = []
    for (rt, var), g in m.groupby(["rag_type", "variant"], sort=False):
        a = g[g.answerable_o == True]  # noqa: E712
        u = g[g.answerable_o == False]  # noqa: E712
        rr_o, rr_n = a.rr_o.astype(float).to_numpy(), a.rr_n.astype(float).to_numpy()
        diff = rr_n - rr_o
        boots = diff[rng.integers(0, len(diff), (B, len(diff)))].mean(axis=1)
        w_p = stats.wilcoxon(rr_n, rr_o).pvalue if (diff != 0).any() else 1.0
        h1 = mcnemar_exact(a.hit_at_1_o.astype(int).to_numpy(), a.hit_at_1_n.astype(int).to_numpy())
        h5 = mcnemar_exact(a.hit_at_5_o.astype(int).to_numpy(), a.hit_at_5_n.astype(int).to_numpy())
        rows.append({
            "rag_type": rt, "variant": var, "n_ans": len(a),
            "MRR_old": rr_o.mean(), "MRR_new": rr_n.mean(), "dMRR": diff.mean(),
            "ci_low": np.percentile(boots, 2.5), "ci_high": np.percentile(boots, 97.5), "wilcoxon_p": w_p,
            "hit1_old": a.hit_at_1_o.mean(), "hit1_new": a.hit_at_1_n.mean(),
            "hit1_n10": h1[0], "hit1_n01": h1[1], "hit1_mcnemar_p": h1[2],
            "hit5_old": a.hit_at_5_o.mean(), "hit5_new": a.hit_at_5_n.mean(), "hit5_mcnemar_p": h5[2],
            "n_unans": len(u), "refusal_old": u.refused_o.mean() if len(u) else np.nan,
            "refusal_new": u.refused_n.mean() if len(u) else np.nan,
        })
    t = pd.DataFrame(rows).round(4)
    print(t.to_string(index=False))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        t.to_csv(args.out, index=False)
        print(f"→ {args.out}")


if __name__ == "__main__":
    main()
