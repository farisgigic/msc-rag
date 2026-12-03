"""
run_experiments.py — Automatsko izvođenje eksperimenata za magistarski rad

Eksperimenti:
  A  Retrieval (RQ1): pitanja (BS) × α × {naive, parent}            — bez LLM-a
  B  Fuzzy korekcija: pitanja s tipfelerima × korekcija {on, off}    — bez LLM-a
  C  Jezik (RQ3):     pitanja BS i EN × najbolja konfiguracija       — bez LLM-a
  D  Modeli (RQ2):    pitanja × {groq, gemini} × ponavljanja (BS)
                      + 1 prolaz na engleskom                        — LLM pozivi

Rezultati se upisuju red po red (prekid ne gubi podatke), a ponovno pokretanje
preskače već urađene redove (resume).

Primjeri:
    python run_experiments.py                       # A, B, C (lokalno, besplatno)
    python run_experiments.py --experiments D --limit 2      # probni LLM prolaz
    python run_experiments.py --experiments D --repeats 3 --delay 3
"""

import argparse
import csv
import json
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from rag_engine import MODEL_NAMES, RAGEngine, doc_key
from tokenizer import llama_tokenizer_available

QUESTIONS_PATH = "./data/eval_questions.json"
RESULTS_DIR = Path("./results")
RETRIEVAL_CSV = RESULTS_DIR / "retrieval_runs.csv"
GENERATION_CSV = RESULTS_DIR / "generation_runs.csv"
GRADING_CSV = RESULTS_DIR / "grading_sheet.csv"

RETRIEVAL_COLUMNS = [
    "timestamp", "experiment", "question_id", "variant", "answerable", "difficulty",
    "rag_type", "alpha", "query_correction", "query", "corrected_query", "corrections",
    "retrieved_ids", "n_retrieved", "top_score", "first_relevant_rank",
    "hit_at_1", "hit_at_3", "hit_at_5", "reciprocal_rank", "fallback", "retrieval_time",
]
GENERATION_COLUMNS = [
    "timestamp", "experiment", "question_id", "variant", "answerable", "difficulty",
    "model", "repeat", "rag_type", "alpha", "query", "corrected_query",
    "retrieved_ids", "hit_at_5", "fallback", "latency", "retrieval_time", "generation_time",
    "prompt_tokens", "completion_tokens", "token_source", "tokens_per_second",
    "keyphrase_coverage", "error", "answer",
]

MODELS = MODEL_NAMES


# ── Pomoćne funkcije ──────────────────────────────────────────────────────────

def load_questions(path: str, limit: int | None) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        questions = json.load(f)["questions"]
    return questions[:limit] if limit else questions


def question_text(q: dict, variant: str) -> str:
    return {"bs": q["question_bs"], "en": q["question_en"], "typo": q["question_typo"]}[variant]


def _norm(text: str) -> str:
    """Lowercase + sažimanje razmaka/prelaza reda (PDF tekst ima prelome usred rečenica)."""
    return " ".join(text.lower().split())


def is_relevant(doc, q: dict) -> bool:
    """
    Chunk je relevantan ako mu doc_id odgovara ground truthu, ili ako sadrži
    neku od fraza iz `relevant_contains` I potiče iz jednog od `relevant_files`
    (pravila za 1., 2. i 3. ciklus dijele mnogo identičnih rečenica).
    """
    if doc_key(doc) in q.get("relevant_doc_ids", []):
        return True
    # NFC: imena fajlova na macOS-u su u NFD obliku ("treći" = c + kvačica)
    files = {unicodedata.normalize("NFC", f) for f in q.get("relevant_files", [])}
    if files and unicodedata.normalize("NFC", doc.metadata.get("filename", "")) not in files:
        return False
    content = _norm(doc.page_content)
    return any(_norm(p) in content for p in q.get("relevant_contains", []))


def rank_metrics(results, q: dict) -> dict:
    """Hit@k i reciprocal rank. Za pitanja bez odgovora vraća prazne vrijednosti."""
    if not q["answerable"]:
        return {"first_relevant_rank": "", "hit_at_1": "", "hit_at_3": "",
                "hit_at_5": "", "reciprocal_rank": ""}
    rank = next((i for i, (doc, _) in enumerate(results, 1) if is_relevant(doc, q)), None)
    return {
        "first_relevant_rank": rank or "",
        "hit_at_1": int(rank is not None and rank <= 1),
        "hit_at_3": int(rank is not None and rank <= 3),
        "hit_at_5": int(rank is not None and rank <= 5),
        "reciprocal_rank": round(1.0 / rank, 4) if rank else 0.0,
    }


def keyphrase_coverage(answer: str, q: dict) -> str:
    """Udio ključnih fraza prisutnih u odgovoru — samo POMOĆ pri ručnom ocjenjivanju."""
    phrases = q.get("answer_keyphrases", [])
    if not phrases:
        return ""
    # Normalizacija: Groq koristi uske neprelomne razmake (U+202F) između broja i
    # jedinice ("15 minuta"), a modeli ubacuju markdown (**); bez ovoga
    # tačni odgovori dobijaju pokrivenost 0.
    def norm(s: str) -> str:
        s = unicodedata.normalize("NFKC", s).replace("*", "").lower()
        return " ".join(s.replace("%", " %").split())
    a = norm(answer)
    return round(sum(norm(p) in a for p in phrases) / len(phrases), 2)


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class CsvSink:
    """Upisuje redove odmah na disk i pamti ključeve već urađenih redova (resume)."""

    def __init__(self, path: Path, columns: list[str], key_fields: list[str]):
        self.path, self.columns, self.key_fields = path, columns, key_fields
        self.done: set[tuple] = set()
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            with open(path, encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    # Neuspjeli pozivi (npr. dnevni limit API-ja) se ponavljaju pri nastavku
                    if not row.get("error"):
                        self.done.add(self._key(row))
        else:
            with open(path, "w", newline="", encoding="utf-8") as f:
                csv.DictWriter(f, fieldnames=columns).writeheader()

    def _key(self, row: dict) -> tuple:
        return tuple(str(row[k]) for k in self.key_fields)

    def has(self, **key) -> bool:
        return self._key(key) in self.done

    def write(self, row: dict) -> None:
        with open(self.path, "a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=self.columns).writerow(row)
        self.done.add(self._key(row))


# ── Retrieval eksperimenti (A, B, C) ─────────────────────────────────────────

RETRIEVAL_KEY = ["experiment", "question_id", "variant", "rag_type", "alpha", "query_correction"]


def run_retrieval(engine: RAGEngine, sink: CsvSink, experiment: str, q: dict,
                  variant: str, rag_type: str, alpha: float, correction: bool) -> None:
    key = dict(experiment=experiment, question_id=q["id"], variant=variant,
               rag_type=rag_type, alpha=alpha, query_correction=correction)
    if sink.has(**key):
        return
    engine.rag_type, engine.alpha, engine.use_query_correction = rag_type, alpha, correction
    text = question_text(q, variant)

    start = time.time()
    results, corrected, corrections = engine.correct_and_retrieve(text)
    elapsed = round(time.time() - start, 4)

    sink.write({
        **key,
        "timestamp": now(),
        "answerable": q["answerable"],
        "difficulty": q["difficulty"],
        "query": text,
        "corrected_query": corrected,
        "corrections": json.dumps(corrections, ensure_ascii=False),
        "retrieved_ids": json.dumps([doc_key(d) for d, _ in results]),
        "n_retrieved": len(results),
        "top_score": round(float(results[0][1]), 4) if results else 0.0,
        **rank_metrics(results, q),
        "fallback": int(len(results) == 0),
        "retrieval_time": elapsed,
    })


def experiment_a(engine, sink, questions, alphas, rag_types):
    for rag_type in rag_types:
        for alpha in alphas:
            for q in questions:
                run_retrieval(engine, sink, "A", q, "bs", rag_type, alpha, True)
        print(f"  [A] {rag_type}: gotovo za α ∈ {alphas}")


def experiment_b(engine, sink, questions, alpha, rag_type):
    for correction in (True, False):
        for q in questions:
            run_retrieval(engine, sink, "B", q, "typo", rag_type, alpha, correction)
    print(f"  [B] tipfeleri, korekcija on/off (α={alpha}, {rag_type})")


def experiment_c(engine, sink, questions, alpha, rag_type):
    for variant in ("bs", "en"):
        for q in questions:
            run_retrieval(engine, sink, "C", q, variant, rag_type, alpha, True)
    print(f"  [C] BS vs EN (α={alpha}, {rag_type})")


# ── Generacijski eksperiment (D) ─────────────────────────────────────────────

GENERATION_KEY = ["experiment", "question_id", "variant", "model", "repeat"]


class DailyLimitReached(Exception):
    """Dnevni limit API-ja (npr. Groq 'tokens per day') — čekanje od par minuta ne pomaže."""


def query_with_retry(engine: RAGEngine, text: str, max_retries: int = 3):
    """LLM upit; kod privremenih grešaka (429/503) čeka i pokušava ponovo.
    Upisuje se samo posljednji pokušaj, pa latencija uvijek odgovara jednom pozivu."""
    for attempt in range(max_retries + 1):
        result = engine.query(text)
        if not result.error:
            return result
        if "per day" in result.error or "TPD" in result.error or "RPD" in result.error:
            raise DailyLimitReached(result.error[:200])
        transient = any(code in result.error for code in
                        ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE", "overloaded", "timed out"))
        if transient and attempt < max_retries:
            wait = 30 * (attempt + 1)
            print(f"    privremena greška API-ja — čekam {wait}s (pokušaj {attempt + 1}/{max_retries})")
            time.sleep(wait)
            continue
        return result
    return result


def experiment_d(engine, sink, questions, models, repeats, alpha, rag_type, delay):
    engine.rag_type, engine.alpha, engine.use_query_correction = rag_type, alpha, True
    plan = [(v, r) for v in ("bs",) for r in range(1, repeats + 1)] + [("en", 1)]
    total = len(plan) * len(models) * len(questions)
    n = 0
    for variant, repeat in plan:
        for model in models:
            engine.model, engine._llm = model, None
            for q in questions:
                n += 1
                key = dict(experiment="D", question_id=q["id"], variant=variant,
                           model=MODELS[model], repeat=repeat)
                if sink.has(**key):
                    continue
                text = question_text(q, variant)
                try:
                    result = query_with_retry(engine, text)
                except DailyLimitReached as e:
                    print(f"\n  DNEVNI LIMIT dostignut za {model} — prekidam.\n  {e}\n"
                          "  Pokreni istu komandu ponovo sutra; urađeni redovi se preskaču.")
                    return
                retrieved = engine.retrieve(result.corrected_query or text) if q["answerable"] else []
                sink.write({
                    **key,
                    "timestamp": now(),
                    "answerable": q["answerable"],
                    "difficulty": q["difficulty"],
                    "rag_type": rag_type,
                    "alpha": alpha,
                    "query": text,
                    "corrected_query": result.corrected_query,
                    "retrieved_ids": json.dumps(result.retrieved_ids),
                    "hit_at_5": rank_metrics(retrieved, q)["hit_at_5"],
                    "fallback": int(result.fallback_used),
                    "latency": result.response_time,
                    "retrieval_time": result.retrieval_time,
                    "generation_time": result.generation_time,
                    "prompt_tokens": result.prompt_tokens,
                    "completion_tokens": result.completion_tokens,
                    "token_source": result.token_source,
                    "tokens_per_second": result.tokens_per_second,
                    "keyphrase_coverage": keyphrase_coverage(result.answer, q),
                    "error": result.error,
                    "answer": result.answer,
                })
                status = "GREŠKA" if result.error else f"{result.response_time:.2f}s"
                print(f"  [D {n}/{total}] {model} {variant} r{repeat} {q['id']}: {status}")
                time.sleep(delay)


def write_grading_sheet(questions: list[dict]) -> None:
    """Tabela za ručno ocjenjivanje: prvo ponavljanje (BS) + engleski prolaz."""
    if not GENERATION_CSV.exists():
        return
    by_id = {q["id"]: q for q in questions}
    existing = {}
    if GRADING_CSV.exists():
        with open(GRADING_CSV, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                existing[(row["question_id"], row["model"], row["variant"])] = row
    rows = []
    with open(GENERATION_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["repeat"] != "1" or row["error"] or row["question_id"] not in by_id:
                continue
            q = by_id[row["question_id"]]
            key = (row["question_id"], row["model"], row["variant"])
            old = existing.get(key, {})
            rows.append({
                "question_id": row["question_id"],
                "model": row["model"],
                "variant": row["variant"],
                "answerable": row["answerable"],
                "question": row["query"],
                "expected_keyphrases": "; ".join(q.get("answer_keyphrases", [])),
                "keyphrase_coverage": row["keyphrase_coverage"],
                "answer": row["answer"],
                # correct | partial | incorrect | refused  (za answerable=False: correct = pravilno odbijanje)
                "grade": old.get("grade", ""),
                "grader": old.get("grader", ""),
                "grade_2": old.get("grade_2", ""),     # drugi ocjenjivač (Cohen's kappa)
                "grader_2": old.get("grader_2", ""),
                "notes": old.get("notes", ""),
            })
    with open(GRADING_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["question_id"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"  Tabela za ocjenjivanje: {GRADING_CSV} ({len(rows)} odgovora; postojeće ocjene sačuvane)")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="IBU RAG — eksperimenti za tezu")
    parser.add_argument("--experiments", nargs="+", default=["A", "B", "C"],
                        choices=["A", "B", "C", "D"])
    parser.add_argument("--questions", default=QUESTIONS_PATH)
    parser.add_argument("--limit", type=int, default=None, help="samo prvih N pitanja (probni prolaz)")
    parser.add_argument("--alphas", nargs="+", type=float, default=[0.0, 0.25, 0.5, 0.75, 1.0])
    parser.add_argument("--rag-types", nargs="+", default=["naive", "parent"])
    parser.add_argument("--best-alpha", type=float, default=0.5,
                        help="α za B, C i D (postavi na najbolju vrijednost iz A)")
    parser.add_argument("--best-rag", default="naive", choices=["naive", "parent"],
                        help="RAG strategija za B, C i D (najbolja iz A)")
    parser.add_argument("--models", nargs="+", default=["groq", "gemini"], choices=list(MODELS))
    parser.add_argument("--repeats", type=int, default=3, help="ponavljanja po pitanju u D")
    parser.add_argument("--delay", type=float, default=2.5, help="pauza (s) između LLM poziva")
    args = parser.parse_args()

    questions = load_questions(args.questions, args.limit)
    print(f"Učitano {len(questions)} pitanja ({sum(q['answerable'] for q in questions)} s odgovorom u bazi).")

    engine = RAGEngine(rag_type=args.best_rag, alpha=args.best_alpha)

    if {"A", "B", "C"} & set(args.experiments):
        sink = CsvSink(RETRIEVAL_CSV, RETRIEVAL_COLUMNS, RETRIEVAL_KEY)
        if "A" in args.experiments:
            experiment_a(engine, sink, questions, args.alphas, args.rag_types)
        if "B" in args.experiments:
            experiment_b(engine, sink, questions, args.best_alpha, args.best_rag)
        if "C" in args.experiments:
            experiment_c(engine, sink, questions, args.best_alpha, args.best_rag)
        print(f"Retrieval rezultati: {RETRIEVAL_CSV}")

    if "D" in args.experiments:
        if not llama_tokenizer_available():
            print("UPOZORENJE: Llama tokenizer nije dostupan (koristi se samo ako API ne vrati usage).")
        sink = CsvSink(GENERATION_CSV, GENERATION_COLUMNS, GENERATION_KEY)
        experiment_d(engine, sink, questions, args.models, args.repeats,
                     args.best_alpha, args.best_rag, args.delay)
        print(f"Generacijski rezultati: {GENERATION_CSV}")
        write_grading_sheet(load_questions(args.questions, None))

    print("\nGotovo. Analiza: python analyze_experiments.py")


if __name__ == "__main__":
    main()
