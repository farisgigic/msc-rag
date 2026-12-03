"""Paired MRR differences with 95% percentile bootstrap CIs (10,000 resamples of questions).

Reads results/retrieval_runs.csv (answerable questions only) and writes
results/tables/mrr_diff_bootstrap_ci.csv. Run from chatbot/: venv/bin/python scripts/thesis/bootstrap_mrr_ci.py
"""
import numpy as np
import pandas as pd

B, SEED = 10_000, 42
rng = np.random.default_rng(SEED)

d = pd.read_csv("results/retrieval_runs.csv")
d = d[d.answerable == True]


def boot(diff, label):
    diff = np.asarray(diff, dtype=float)
    idx = rng.integers(0, len(diff), (B, len(diff)))
    means = diff[idx].mean(axis=1)
    return {"comparison": label, "n": len(diff), "mean_diff": diff.mean(),
            "ci_low": np.percentile(means, 2.5), "ci_high": np.percentile(means, 97.5)}


rows = []
A = d[d.experiment == "A"].pivot_table(index="question_id", columns=["rag_type", "alpha"], values="reciprocal_rank")
for s in ["naive", "parent"]:
    for a in [0.0, 0.25, 0.75, 1.0]:
        rows.append(boot(A[(s, a)] - A[(s, 0.5)], f"{s}: alpha={a} minus alpha=0.5"))
for a in [0.0, 0.25, 0.5, 0.75, 1.0]:
    rows.append(boot(A[("parent", a)] - A[("naive", a)], f"parent minus naive at alpha={a}"))
Bx = d[d.experiment == "B"].pivot_table(index="question_id", columns="query_correction", values="reciprocal_rank")
rows.append(boot(Bx[True] - Bx[False], "typo queries: correction on minus off (naive, alpha=0.5)"))
C = d[d.experiment == "C"].pivot_table(index="question_id", columns="variant", values="reciprocal_rank")
rows.append(boot(C["bs"] - C["en"], "Bosnian minus English (naive, alpha=0.5)"))

out = pd.DataFrame(rows).round(3)
out.to_csv("results/tables/mrr_diff_bootstrap_ci.csv", index=False)
print(out.to_string(index=False))
