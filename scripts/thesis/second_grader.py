"""
Druga, nezavisna ljudska ocjena odgovora (Table VIII u radu) i Cohenov κ.

  venv/bin/python scripts/thesis/second_grader.py make    → results/second_grader/sheet.csv (za drugog ocjenjivača)
                                              + key.csv (mapiranje, NE davati ocjenjivaču)
  venv/bin/python scripts/thesis/second_grader.py kappa [putanja]  → poredi popunjen sheet (podrazumijevano sheet.csv)
                                                     sa ocjenama prvog autora

Sheet sadrži 80 odgovora (40 odgovorljivih bs pitanja × 2 modela, prvo ponavljanje),
izmiješanih, bez naziva modela, bez ocjena prvog autora i bez LLM komentara.
"""
import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

GRADES = ["correct", "partial", "incorrect", "refused"]
OUT = Path("results/second_grader")


def make():
    questions = json.load(open("data/eval_questions.json", encoding="utf-8"))["questions"]
    qmap = {q["id"]: q for q in questions}
    rows = [r for r in csv.DictReader(open("results/grading_sheet.csv", encoding="utf-8"))
            if r["variant"] == "bs" and r["answerable"] == "True"]
    random.Random(2026).shuffle(rows)

    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "sheet.csv", "w", newline="", encoding="utf-8-sig") as f_sheet, \
         open(OUT / "key.csv", "w", newline="", encoding="utf-8") as f_key:
        sheet = csv.writer(f_sheet)
        key = csv.writer(f_key)
        sheet.writerow(["item", "question", "expected_answer", "key_facts", "source",
                        "answer", "grade (correct/partial/incorrect/refused)", "comment"])
        key.writerow(["item", "row_id"])
        for i, r in enumerate(rows, 1):
            q = qmap[r["question_id"]]
            source = f'{q["relevant_files"][0]}, p. {q["source_page"]}'
            sheet.writerow([f"G{i:02d}", r["question"], q["expected_answer"],
                            "; ".join(q["answer_keyphrases"]), source, r["answer"], "", ""])
            key.writerow([f"G{i:02d}", r["row_id"]])
    print(f"{len(rows)} redova → {OUT / 'sheet.csv'} (ključ: {OUT / 'key.csv'})")


def cohen_kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[g] * cb[g] for g in GRADES) / n ** 2
    return (po - pe) / (1 - pe) if pe < 1 else 1.0, po


def kappa(sheet_path=OUT / "sheet.csv"):
    key = {r["item"]: r["row_id"] for r in csv.DictReader(open(OUT / "key.csv", encoding="utf-8"))}
    first = {r["row_id"]: r for r in csv.DictReader(open("results/grading_sheet.csv", encoding="utf-8"))}
    grade_col = "grade (correct/partial/incorrect/refused)"
    pairs = []
    for r in csv.DictReader(open(sheet_path, encoding="utf-8-sig")):
        g2 = r[grade_col].strip().lower()
        if g2 not in GRADES:
            sys.exit(f"Nevažeća ili prazna ocjena za {r['item']}: '{r[grade_col]}'")
        row = first[key[r["item"]]]
        pairs.append((row["grade"].strip().lower(), g2, row["model"], r["item"]))

    k, po = cohen_kappa([p[0] for p in pairs], [p[1] for p in pairs])
    print(f"n = {len(pairs)}, slaganje = {po:.3f}, Cohen κ = {k:.3f}")
    for m in sorted({p[2] for p in pairs}):
        c2 = Counter(p[1] for p in pairs if p[2] == m)
        print(f"  {m} (drugi ocjenjivač): " + ", ".join(f"{g} {c2[g]}" for g in GRADES))
    print("Neslaganja:")
    for g1, g2, m, item in pairs:
        if g1 != g2:
            print(f"  {item} ({m}): prvi = {g1}, drugi = {g2}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "make"
    {"make": make, "kappa": kappa}[cmd](*sys.argv[2:])
