"""
Analiza eksperimenata F (oracle), G (BGE-M3 generacija) i H (teška pitanja bez odgovora).
Tačnost se procjenjuje automatski (auto_grade.py), uz validaciju prema ljudskim ocjenama iz eksperimenta D.
Izlaz: results/tables/FGH_*.csv, results/second_grader/sheet_v2.csv (+ key_v2.csv) za ljudsko ocjenjivanje.
"""
import csv
import json
import random
import re
from collections import Counter
from pathlib import Path

import pandas as pd
from scipy import stats

from auto_grade import REFUSAL_RE, auto_grade

Q = {q["id"]: q for q in json.load(open("data/eval_questions.json", encoding="utf-8"))["questions"]}
Q.update({q["id"]: q for q in json.load(open("data/eval_questions_hard_unanswerable.json", encoding="utf-8"))["questions"]})
OUT = Path("results/tables")


def grade(row):
    q = Q[row["question_id"]]
    if not q["answerable"]:
        return "refused" if re.search(REFUSAL_RE, row["answer"], re.I) else "answered"
    return auto_grade(row["answer"], q["answer_keyphrases"])


def mcnemar(a, b):
    n10 = sum(x and not y for x, y in zip(a, b))
    n01 = sum(y and not x for x, y in zip(a, b))
    return n10, n01, (stats.binomtest(n10, n10 + n01, 0.5).pvalue if n10 + n01 else 1.0)


def cp(k, n):
    ci = stats.binomtest(k, n).proportion_ci(method="exact")
    return round(ci.low, 3), round(ci.high, 3)


def main():
    # --- validacija automatske ocjene na D (prvo ponavljanje, odgovorljiva bs pitanja)
    g = [r for r in csv.DictReader(open("results/grading_sheet.csv", encoding="utf-8"))
         if r["variant"] == "bs" and r["answerable"] == "True"]
    hum = ["correct" if r["grade"] == "correct" else "refused" if r["grade"] == "refused" else "not_correct" for r in g]
    aut = [auto_grade(r["answer"], Q[r["question_id"]]["answer_keyphrases"]) for r in g]
    agree = sum(h == a for h, a in zip(hum, aut)) / len(g)
    hb, ab = [h == "correct" for h in hum], [a == "correct" for a in aut]
    po = sum(x == y for x, y in zip(hb, ab)) / len(g)
    pe = (sum(hb) * sum(ab) + (len(g) - sum(hb)) * (len(g) - sum(ab))) / len(g) ** 2
    print(f"Validation (n={len(g)}): 3-class agreement {agree:.3f}; correct-vs-not agreement {po:.3f}, "
          f"kappa {(po - pe) / (1 - pe):.3f}; human correct {sum(hb)}, auto correct {sum(ab)}")

    # --- D (prvo ponavljanje) sa automatskom ocjenom, kao referenca
    d = pd.read_csv("results/generation_runs.csv")
    d = d[d.error.isna() & (d.repeat == 1)].copy()
    d["grade"] = [grade(r) for r in d.to_dict("records")]
    d["model_short"] = d.model.map(lambda m: "gpt-oss-120b" if "gpt" in m else "Gemini")

    v2 = pd.concat(pd.read_csv(f) for f in Path("results/generation_v2").glob("*.csv"))
    v2 = v2[v2.error.isna()].copy()
    v2["grade"] = [grade(r) for r in v2.to_dict("records")]
    v2["model_short"] = v2.model.map(lambda m: "gpt-oss-120b" if "gpt" in m else "Gemini")
    print("rows per experiment/retriever/model:\n", v2.groupby(["experiment", "retriever", "variant", "model_short"]).size())

    rows = []
    for m in ("gpt-oss-120b", "Gemini"):
        dd = d[(d.model_short == m) & (d.variant == "bs") & d.answerable].set_index("question_id")
        for label, sel in (("D: MiniLM, α=0.5 (bs)", None),
                           ("F: oracle context (bs)", (v2.experiment == "F")),
                           ("G: BGE-M3, α=0.5 (bs)", (v2.experiment == "G") & (v2.variant == "bs")),
                           ("G: BGE-M3, α=1, no correction (en)", (v2.experiment == "G") & (v2.variant == "en"))):
            if sel is None:
                x = dd
            else:
                x = v2[sel & (v2.model_short == m) & v2.answerable.astype(bool)].set_index("question_id")
            if x.empty:
                continue
            x = x.loc[[i for i in dd.index if i in x.index]]
            c = Counter(x.grade)
            ref = dd.loc[x.index]
            n10, n01, p = mcnemar(list(x.grade == "correct"), list(ref.grade == "correct"))
            hit = pd.to_numeric(x.get("hit_at_5"), errors="coerce").mean() if "hit_at_5" in x else float("nan")
            fail = ref[pd.to_numeric(ref.hit_at_5, errors="coerce") == 0].index
            rows.append(dict(model=m, condition=label, n=len(x), hit_at_5=round(hit, 3),
                             correct=c["correct"], not_correct=c["not_correct"], refused=c["refused"],
                             vs_D_n10=n10, vs_D_n01=n01, vs_D_p=round(p, 4),
                             correct_on_D_failures=int((x.loc[fail].grade == "correct").sum()), D_failures=len(fail)))
    t = pd.DataFrame(rows)
    t.to_csv(OUT / "FG_answer_correctness_auto.csv", index=False)
    pd.set_option("display.width", 220)
    print("\n", t.to_string(index=False))

    # --- odbijanje na pitanjima bez odgovora
    rows = []
    for m in ("gpt-oss-120b", "Gemini"):
        for label, x in (("D: original 10 (bs, MiniLM)", d[(d.model_short == m) & (d.variant == "bs") & ~d.answerable]),
                         ("G: original 10 (bs, BGE-M3)", v2[(v2.experiment == "G") & (v2.variant == "bs") & (v2.model_short == m) & ~v2.answerable.astype(bool)]),
                         ("G: original 10 (en, BGE-M3)", v2[(v2.experiment == "G") & (v2.variant == "en") & (v2.model_short == m) & ~v2.answerable.astype(bool)]),
                         ("H: hard 20 (bs, MiniLM)", v2[(v2.experiment == "H") & (v2.retriever == "minilm") & (v2.model_short == m)]),
                         ("H: hard 20 (bs, BGE-M3)", v2[(v2.experiment == "H") & (v2.retriever == "bgem3") & (v2.model_short == m)])):
            if x.empty:
                continue
            k = int((x.grade == "refused").sum())
            rows.append(dict(model=m, questions=label, n=len(x), refused=k, rate=round(k / len(x), 3),
                             ci_low=cp(k, len(x))[0], ci_high=cp(k, len(x))[1]))
    r = pd.DataFrame(rows)
    r.to_csv(OUT / "GH_refusal_unanswerable.csv", index=False)
    print("\n", r.to_string(index=False))
    h = v2[(v2.experiment == "H") & (v2.grade == "answered")]
    print("\nHard questions answered instead of refused:")
    for _, x in h.iterrows():
        print(f"  {x.question_id} {x.retriever} {x.model_short}: {x.answer[:160]!r}")

    # --- latencija/tokeni za G (bs)
    lat = v2[v2.experiment.isin(["F", "G"])].groupby(["experiment", "variant", "model_short"]).agg(
        latency_median=("latency", "median"), retrieval_median=("retrieval_time", "median"),
        prompt_tokens_mean=("prompt_tokens", "mean")).round(3)
    lat.to_csv(OUT / "FG_latency.csv")
    print("\n", lat)

    # --- list za ljudsko ocjenjivanje (slijepo)
    sheet = v2[v2.experiment.isin(["F", "G"]) & v2.answerable.astype(bool)].to_dict("records")
    random.Random(2027).shuffle(sheet)
    sg = Path("results/second_grader")
    with open(sg / "sheet_v2.csv", "w", newline="", encoding="utf-8-sig") as f1, \
         open(sg / "key_v2.csv", "w", newline="", encoding="utf-8") as f2:
        w1, w2 = csv.writer(f1), csv.writer(f2)
        w1.writerow(["item", "question", "expected_answer", "key_facts", "source", "answer",
                     "grade (correct/partial/incorrect/refused)", "comment"])
        w2.writerow(["item", "experiment", "variant", "model", "question_id"])
        for i, x in enumerate(sheet, 1):
            q = Q[x["question_id"]]
            w1.writerow([f"N{i:03d}", x["query"], q["expected_answer"], "; ".join(q["answer_keyphrases"]),
                         f'{q["relevant_files"][0]}, p. {q["source_page"]}', x["answer"], "", ""])
            w2.writerow([f"N{i:03d}", x["experiment"], x["variant"], x["model"], x["question_id"]])
    print(f"\nHuman grading sheet: {len(sheet)} rows → results/second_grader/sheet_v2.csv")


if __name__ == "__main__":
    main()
