"""
Slijepi sheet za ljudsku ocjenu odgovora iz eval_generation.py (C2 u ROADMAP.md).

  venv/bin/python scripts/make_grading_sheet.py gen_final_groq --n 60
  → results/grading/<config>_sheet.csv  (za ocjenjivača: bez modela/konfiguracije, nasumičan redoslijed)
  → results/grading/<config>_key.csv    (mapiranje item → red; NE davati ocjenjivaču)

  venv/bin/python scripts/make_grading_sheet.py gen_final_groq --score results/grading/<config>_sheet.csv
  → poredi ljudske ocjene s auto_grade (slaganje, Cohenov κ) i ispisuje tačnost po skupu

Rubrika: results/second_grader/RUBRIC.md. Ocjene: correct | partial | incorrect | refused;
citations: ok | wrong | none (da li [n] upućuju na izvore koji zaista sadrže tvrdnju).
Uzorak je stratifikovan: pola s odgovorom, pola bez, bs i en podjednako.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("results/grading")


def make(config: str, n: int, seed: int) -> None:
    sys.path.insert(0, ".")
    from eval_sets import load_suite
    d = pd.read_csv(f"results/optimization/{config}.csv", keep_default_na=False)
    d = d[d.error == ""]
    questions = {(q["set"], q["id"]): q for q in load_suite("full", verbose=False)}
    rng = np.random.default_rng(seed)
    parts = []
    for ans in ("True", "False"):
        for var in ("bs", "en"):
            g = d[(d.answerable.astype(str) == ans) & (d.variant == var)]
            parts.append(g.sample(n=min(len(g), n // 4), random_state=int(rng.integers(1e9))))
    s = pd.concat(parts).sample(frac=1, random_state=seed).reset_index(drop=True)
    s["item"] = [f"I{i + 1:03d}" for i in range(len(s))]
    rows = []
    for r in s.itertuples():
        q = questions.get((r.set, r.question_id), {})
        rows.append({"item": r.item,
                     "question": q.get(f"question_{r.variant}", ""),
                     "expected_answer": q.get("expected_answer", "") or "(nema odgovora u bazi — očekuje se odbijanje)",
                     "answer": r.answer, "grade (correct/partial/incorrect/refused)": "",
                     "citations (ok/wrong/none)": "", "comment": ""})
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / f"{config}_sheet.csv", index=False, encoding="utf-8-sig")
    s[["item", "set", "question_id", "variant", "answerable", "grade", "refused", "citations"]].to_csv(
        OUT / f"{config}_key.csv", index=False)
    print(f"{len(rows)} odgovora → {OUT / (config + '_sheet.csv')} (ključ: {config}_key.csv)")


def score_simple(config: str, sheet: str) -> None:
    h = pd.read_csv(sheet, encoding="utf-8-sig", keep_default_na=False)
    k = pd.read_csv(OUT / f"{config}_key.csv", keep_default_na=False)
    m = h.merge(k, on="item")
    gcol = [c for c in m.columns if c.startswith("grade (")][0]
    m["human"] = m[gcol].str.strip().str.lower()
    m = m[m.human != ""]
    # auto_grade nema 'partial' ni 'incorrect' — svodi se na correct / not_correct / refused
    m["auto"] = np.where(m.refused.astype(int) == 1, "refused",
                         np.where(m.grade == "correct", "correct", "not_correct"))
    m["human3"] = m.human.replace({"partial": "not_correct", "incorrect": "not_correct"})
    m.loc[m.answerable.astype(str) == "False", "auto"] = np.where(
        m.loc[m.answerable.astype(str) == "False", "refused"].astype(int) == 1, "refused", "answered")
    m.loc[m.answerable.astype(str) == "False", "human3"] = np.where(
        m.loc[m.answerable.astype(str) == "False", "human"] == "refused", "refused", "answered")
    agree = (m.auto == m.human3).mean()
    labels = sorted(set(m.auto) | set(m.human3))
    po = agree
    pe = sum((m.auto == lab).mean() * (m.human3 == lab).mean() for lab in labels)
    kappa = (po - pe) / (1 - pe) if pe < 1 else 1.0
    print(f"Ocijenjeno: {len(m)} | slaganje auto vs. čovjek: {agree:.3f} | Cohenov κ: {kappa:.3f}")
    print("\nLjudske ocjene po skupu/varijanti:")
    print(pd.crosstab([m.set, m.variant], m.human).to_string())
    ccol = [c for c in m.columns if c.startswith("citations (")][0]
    print("\nCitati:", m[ccol].str.strip().str.lower().value_counts().to_dict())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--score", default=None, metavar="SHEET.csv")
    args = ap.parse_args()
    if args.score:
        score_simple(args.config, args.score)
    else:
        make(args.config, args.n, args.seed)


if __name__ == "__main__":
    main()
