"""
eval_sets.py — Skupovi evaluacijskih pitanja (zajedničko za eval.py i eval_generation.py).

  paper — tačno skupovi iz rada: eval_questions.json (50) + eval_questions_hard_unanswerable.json (20)
  full  — paper + izmjene oznaka za punu bazu (data/eval_overrides_fullkb.json)
          + pitanja o kurikulumima i dodatna pitanja (provjerena verzija ako postoji, inače _DRAFT)

Svakom pitanju se dodaje polje "set" (ime skupa) i, ako postoji, "answer_keyphrases_en"
iz data/answer_keyphrases_en.json.
"""

import json
from pathlib import Path

DATA = Path("data")
PAPER_SETS = [("base", DATA / "eval_questions.json"),
              ("hard_unanswerable", DATA / "eval_questions_hard_unanswerable.json")]
# (ime skupa, provjerena verzija, nacrt)
EXTRA_SETS = [("kurikulumi", DATA / "eval_questions_kurikulumi.json", DATA / "eval_questions_kurikulumi_DRAFT.json"),
              ("v2", DATA / "eval_questions_v2.json", DATA / "eval_questions_v2_DRAFT.json")]
SUITES = ("paper", "full")


def _load(path: Path, set_name: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [{**q, "set": set_name} for q in json.load(f)["questions"]]


def load_suite(name: str = "paper", files: list[str] | None = None, verbose: bool = True) -> list[dict]:
    """Pitanja za suite (ili za eksplicitne fajlove — ime skupa = ime fajla)."""
    if files:
        questions = [q for p in files for q in _load(Path(p), Path(p).stem)]
    elif name == "paper":
        questions = [q for s, p in PAPER_SETS for q in _load(p, s)]
    elif name == "full":
        questions = [q for s, p in PAPER_SETS for q in _load(p, s)]
        overrides = json.load(open(DATA / "eval_overrides_fullkb.json", encoding="utf-8"))["overrides"]
        questions = [{**q, **overrides[q["id"]]} if q["id"] in overrides else q for q in questions]
        for set_name, verified, draft in EXTRA_SETS:
            path = verified if verified.exists() else draft
            if path.exists():
                if verbose and path == draft:
                    print(f"[eval_sets] UPOZORENJE: {set_name} koristi NACRT {path.name} (nije ručno provjeren)")
                questions += _load(path, set_name)
    else:
        raise ValueError(f"Nepoznat suite: {name} (dozvoljeno: {', '.join(SUITES)})")

    en_path = DATA / "answer_keyphrases_en.json"
    if en_path.exists():
        en = json.load(open(en_path, encoding="utf-8"))["keyphrases"]
        for q in questions:
            if "answer_keyphrases_en" not in q and q["id"] in en:
                q["answer_keyphrases_en"] = en[q["id"]]
    return questions
