"""Prenosi ručne ocjene iz results/grading_sheet_blind.csv u results/grading_sheet.csv (po row_id).
Pokretanje:  venv/bin/python scripts/thesis/merge_blind_grades.py [putanja_do_ocijenjenog_csv]"""
import sys
import pandas as pd
VALID = {"correct", "partial", "incorrect", "refused", ""}
main = pd.read_csv("results/grading_sheet.csv", dtype=str, keep_default_na=False)
blind = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else "results/grading_sheet_blind.csv", dtype=str, keep_default_na=False, encoding="utf-8-sig")
blind["grade"] = blind.grade.str.strip().str.lower()
bad = blind[~blind.grade.isin(VALID)]
if len(bad):
    raise SystemExit(f"Neispravne ocjene (dozvoljeno: correct/partial/incorrect/refused):\n{bad[['row_id','grade']]}")
m = blind.set_index("row_id")[["grade", "grader", "notes"]]
for col in ["grade", "grader", "notes"]:
    main[col] = main.row_id.map(m[col]).fillna(main[col])
main.to_csv("results/grading_sheet.csv", index=False)
print(f"Preneseno: {(main.grade != '').sum()}/{len(main)} ocjena")
