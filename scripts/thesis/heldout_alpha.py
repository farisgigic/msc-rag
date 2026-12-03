"""
Odabir α na izdvojenim pitanjima (odgovor na prigovor o podešavanju na testnom skupu).

Za svaki embedding model i strategiju: 2.000 nasumičnih podjela 40 pitanja na 20 za odabir i 20 za test;
α s najvećim MRR na prvoj polovini procjenjuje se na drugoj. Poredi se sa (a) unaprijed fiksiranim α = 0.5
i (b) maksimumom unutar uzorka (optimistična procjena iz Tabele XI).
Ulaz: results/multilingual/*.csv. Izlaz: results/tables/E_heldout_alpha.csv
"""
import numpy as np
import pandas as pd

rng = np.random.default_rng(2026)
ALPHAS = [0.0, 0.25, 0.5, 0.75, 1.0]
rows = []
d = pd.concat(pd.read_csv(f"results/multilingual/{m}.csv") for m in ("minilm", "e5", "bgem3"))
d = d[d.fusion == "original"]
configs = [("bs", 1), ("en", 0)]
for variant, corr in configs:
    for (model, rt), g in d[(d.variant == variant) & (d.correction == corr)].groupby(["model", "rag_type"]):
        rr = np.stack([g[g.alpha == a].sort_values("question_id").reciprocal_rank.to_numpy(float) for a in ALPHAS])
        h5 = np.stack([g[g.alpha == a].sort_values("question_id").hit_at_5.to_numpy(float) for a in ALPHAS])
        n = rr.shape[1]
        test_mrr, test_h5, fixed_mrr, chosen = [], [], [], []
        for _ in range(2000):
            perm = rng.permutation(n)
            tr, te = perm[: n // 2], perm[n // 2:]
            best = int(np.argmax(rr[:, tr].mean(axis=1)))
            chosen.append(ALPHAS[best])
            test_mrr.append(rr[best, te].mean())
            test_h5.append(h5[best, te].mean())
            fixed_mrr.append(rr[ALPHAS.index(0.5), te].mean())
        test_mrr, fixed_mrr = np.array(test_mrr), np.array(fixed_mrr)
        rows.append(dict(variant=variant, model=model, rag_type=rt,
                         insample_best_alpha=ALPHAS[int(np.argmax(rr.mean(axis=1)))],
                         insample_best_mrr=rr.mean(axis=1).max(),
                         heldout_mrr=test_mrr.mean(), heldout_mrr_p2_5=np.percentile(test_mrr, 2.5),
                         heldout_mrr_p97_5=np.percentile(test_mrr, 97.5), heldout_hit5=np.mean(test_h5),
                         fixed05_mrr=fixed_mrr.mean(),
                         most_chosen_alpha=pd.Series(chosen).mode()[0],
                         share_most_chosen=pd.Series(chosen).value_counts(normalize=True).iloc[0]))
out = pd.DataFrame(rows).round(3)
out.to_csv("results/tables/E_heldout_alpha.csv", index=False)
pd.set_option("display.width", 220)
print(out.to_string(index=False))
