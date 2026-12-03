"""
validate_questions.py — Provjera evaluacijskog skupa pitanja prije eksperimenata

Za svako pitanje s odgovorom provjerava:
  1. da svaka fraza iz `relevant_contains` postoji na navedenoj stranici PDF-a;
  2. da bar jedan Naive chunk i bar jedan Parent chunk iz `relevant_files`
     sadrži neku frazu (inače granica chunka čini pogodak nemogućim);
  3. obavezna polja i jedinstvene ID-jeve.

Pokretanje (nakon `python ingest.py`):
    python validate_questions.py
"""

import json
import pickle
import sys
import unicodedata
from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader

QUESTIONS = Path("./data/eval_questions.json")
PDF_DIR = Path("./data/pravilnici")
STORE = Path("./parent_docs_store")
REQUIRED = ["id", "question_bs", "question_en", "question_typo", "answerable", "difficulty"]


def norm(text: str) -> str:
    return " ".join(text.lower().split())


def nfc(name: str) -> str:
    """Imena fajlova na macOS-u su u NFD obliku ("treći" = c + kvačica)."""
    return unicodedata.normalize("NFC", name)


def main() -> int:
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))["questions"]

    pages: dict[tuple[str, int], str] = {}
    for pdf in PDF_DIR.glob("*.pdf"):
        for page in PyPDFLoader(str(pdf)).load():
            pages[(nfc(pdf.name), page.metadata["page"])] = norm(page.page_content)

    naive = pickle.load(open(STORE / "bm25_naive.pkl", "rb"))["docs"]
    parents = json.loads((STORE / "parents.json").read_text(encoding="utf-8"))

    problems: list[str] = []
    ids = [q.get("id") for q in questions]
    if len(ids) != len(set(ids)):
        problems.append("Duplikati ID-jeva")

    for q in questions:
        qid = q.get("id", "?")
        missing = [f for f in REQUIRED if f not in q]
        if missing:
            problems.append(f"{qid}: nedostaju polja {missing}")
        if not q.get("answerable"):
            continue
        files = [nfc(f) for f in q.get("relevant_files", [])]
        phrases, page = q.get("relevant_contains", []), q.get("source_page")
        if not files or not phrases:
            problems.append(f"{qid}: nema relevant_files ili relevant_contains")
            continue
        for ph in phrases:
            if not any(norm(ph) in pages.get((f, page), "") for f in files):
                problems.append(f"{qid}: fraza nije na str. {page}: «{ph}»")
        in_naive = any(nfc(d.metadata.get("filename", "")) in files and any(norm(ph) in norm(d.page_content) for ph in phrases)
                       for d in naive)
        in_parent = any(nfc(p["metadata"].get("filename", "")) in files and any(norm(ph) in norm(p["content"]) for ph in phrases)
                        for p in parents)
        if not in_naive:
            problems.append(f"{qid}: nijedan Naive chunk ne sadrži cijelu frazu (presječena granicom chunka)")
        if not in_parent:
            problems.append(f"{qid}: nijedan Parent chunk ne sadrži cijelu frazu")

    answerable = sum(bool(q.get("answerable")) for q in questions)
    print(f"Pitanja: {len(questions)} ({answerable} s odgovorom, {len(questions) - answerable} bez)")
    if problems:
        print(f"\n{len(problems)} problem(a):")
        for p in problems:
            print("  -", p)
        return 1
    print("Sve provjere prošle.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
