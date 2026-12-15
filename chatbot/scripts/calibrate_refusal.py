"""
Kalibracija praga odbijanja (REFUSAL_THRESHOLD) na skoru rerankera.

Ulaz: results/optimization/<config>.csv iz eval.py, pokrenutog s REFUSAL_MODE=none
(top_score = sigmoid skor najboljeg chunka po rerankeru).

Prag se ne bira na istim pitanjima na kojima se prijavljuje: 2-fold unakrsna validacija
po pitanju (ista podjela za sve varijante bs/en/typo istog pitanja), ponovljena 200 puta
s različitim podjelama. Kriterij: balansirana tačnost = (recall odbijanja na pitanjima
bez odgovora + 1 − stopa lažnog odbijanja na pitanjima s odgovorom) / 2.
Konačni prag (za .env) = medijan pragova izabranih na trening polovinama.
Uz --max-false-refusal X kriterij je: najveći recall odbijanja uz lažno odbijanje ≤ X (trening polovina).

  venv/bin/python scripts/calibrate_refusal.py --config step5_rerank --rag-type naive
"""
import argparse

import numpy as np
import pandas as pd


def best_threshold(g: pd.DataFrame, grid: np.ndarray, max_false: float | None = None) -> float:
    """Najbolja balansirana tačnost; uz max_false: najveći recall odbijanja uz lažno odbijanje ≤ max_false."""
    ans, un = g[g.answerable].top_score.to_numpy(), g[~g.answerable].top_score.to_numpy()
    if max_false is not None:
        ok = [t for t in grid if (ans < t).mean() <= max_false]
        return float(max(ok)) if ok else 0.0
    scores = [((un < t).mean() + (ans >= t).mean()) / 2 for t in grid]
    return float(grid[int(np.argmax(scores))])


def evaluate(g: pd.DataFrame, t: float) -> dict:
    ans, un = g[g.answerable], g[~g.answerable]
    refused_un = (un.top_score < t).mean()
    false_ref = (ans.top_score < t).mean()
    # precision odbijanja: od svih odbijenih, koliko je zaista bez odgovora
    n_ref = (un.top_score < t).sum() + (ans.top_score < t).sum()
    precision = (un.top_score < t).sum() / n_ref if n_ref else float("nan")
    return {"refusal_recall": refused_un, "false_refusal": false_ref, "refusal_precision": precision,
            "balanced_acc": (refused_un + 1 - false_ref) / 2}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--rag-type", default="naive")
    ap.add_argument("--repeats", type=int, default=200)
    ap.add_argument("--max-false-refusal", type=float, default=None,
                    help="ograničenje lažnog odbijanja na trening polovini (npr. 0.05)")
    args = ap.parse_args()

    d = pd.read_csv(f"results/optimization/{args.config}.csv")
    d = d[d.rag_type == args.rag_type].copy()
    d["answerable"] = d.answerable.astype(bool)
    d["qkey"] = d["set"] + ":" + d.question_id
    grid = np.round(np.concatenate([np.arange(0.0, 0.05, 0.001), np.arange(0.05, 1.0001, 0.005)]), 3)
    keys = d.qkey.unique()
    rng = np.random.default_rng(42)

    chosen, test_rows = [], []
    for _ in range(args.repeats):
        perm = rng.permutation(keys)
        halves = [set(perm[: len(perm) // 2]), set(perm[len(perm) // 2:])]
        for tr, te in [(0, 1), (1, 0)]:
            t = best_threshold(d[d.qkey.isin(halves[tr])], grid, args.max_false_refusal)
            chosen.append(t)
            for var, g in d[d.qkey.isin(halves[te])].groupby("variant"):
                test_rows.append({"variant": var, **evaluate(g, t)})

    t_final = float(np.median(chosen))
    cv = pd.DataFrame(test_rows).groupby("variant").mean().round(3)
    full = pd.DataFrame([{"variant": v, **evaluate(g, t_final)} for v, g in d.groupby("variant")]).set_index("variant").round(3)
    print(f"[{args.config} / {args.rag_type}] izabrani pragovi: medijan {t_final:.3f}, "
          f"IQR [{np.percentile(chosen, 25):.3f}, {np.percentile(chosen, 75):.3f}]")
    print("\n2-fold CV (test polovine, prosjek):\n" + cv.to_string())
    print(f"\nCijeli skup uz prag {t_final:.3f} (optimistično — prag biran i na ovim pitanjima):\n" + full.to_string())
    print("\nDistribucija top_score (medijan): s odgovorom",
          round(d[d.answerable].top_score.median(), 3), "| bez odgovora", round(d[~d.answerable].top_score.median(), 3))


if __name__ == "__main__":
    main()
