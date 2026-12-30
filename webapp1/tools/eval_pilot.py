"""
Offline evaluation of the deployed pilot pipeline (RagChatBackend, including the uncertain second pass and
related documents) on chatbot/data/eval_questions.json. Real LLM calls; nothing is written to the database.

Variants per question:
  formal  question_bs as written in the paper's question set
  typo    question_typo (the paper's typo variant)
  plain   question_bs lowercased and without diacritics (how students often type: "sta", "cas", "ispit")

  PYTHONHASHSEED=0 chatbot/venv/bin/python webapp1/tools/eval_pilot.py            # all 50 questions x 3 variants
  PYTHONHASHSEED=0 chatbot/venv/bin/python webapp1/tools/eval_pilot.py --limit 5  # quick check

Also runs webapp1/data/real_questions.json (questions asked in the pilot; no ground truth, refusals only).

Settings come from webapp1/.env and the environment (PILOT_*), exactly as in the app.
Results: webapp1/eval_results/<config_id>.json (per-question rows) and a summary on stdout.
"""

import argparse
import hashlib
import json
import sys
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from webapp1.chat_service import RagChatBackend, resolve_config_id  # noqa: E402
from webapp1.config import WEBAPP_DIR, get_settings  # noqa: E402
from webapp1.research import is_relevant  # noqa: E402

VARIANTS = ("formal", "typo", "plain")


def fold(text: str) -> str:
    """'Što ćemo, đače?' → 'Sto cemo, dace?' (đ has no Unicode decomposition)."""
    text = text.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


PAPER_DOCS = WEBAPP_DIR.parent / "chatbot" / "kb_backup_paper_2026-11-10" / "pravilnici"


def paper_to_kb_names(manifest_path: str) -> dict[str, str]:
    """The question set names files as in the paper's KB; webapp1/kb uses the official titles for the same
    (hash-identical) PDFs, e.g. 'Pravila studiranja za prvi ciklus.pdf' → '… prvi ciklus studija.pdf'."""
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    by_sha = {d["sha256"]: d["filename"] for d in manifest.get("documents", []) + manifest.get("local", [])
              if d.get("sha256")}
    names = {}
    for pdf in PAPER_DOCS.glob("*.pdf"):
        kb_name = by_sha.get(hashlib.sha256(pdf.read_bytes()).hexdigest())
        if kb_name:
            names[unicodedata.normalize("NFC", pdf.name)] = kb_name
    return names


def with_kb_names(q: dict, names: dict[str, str]) -> dict:
    def rename(key: str) -> str:
        name, sep, page = unicodedata.normalize("NFC", key).partition("#")
        return names.get(name, name) + sep + page
    return q | {"relevant_files": [rename(f) for f in q.get("relevant_files", [])],
                "relevant_doc_ids": [rename(d) for d in q.get("relevant_doc_ids", [])]}


def variant_text(q: dict, variant: str) -> str:
    if variant == "formal":
        return q["question_bs"]
    if variant == "typo":
        return q.get("question_typo") or q["question_bs"]
    return fold(q["question_bs"].lower())


def run_one(backend: RagChatBackend, q: dict, variant: str) -> dict:
    text = variant_text(q, variant)
    docs, _, _ = backend.engine.correct_and_retrieve(text)
    hit5 = any(is_relevant(d, q) for d, _ in docs[:5]) if q["answerable"] else None
    start = time.time()
    o = backend.answer(text, None)
    f = o.fields
    answer = (f.get("answer") or "").lower()
    keys = q.get("answer_keyphrases") or []
    return {
        "id": q["id"], "variant": variant, "answerable": q["answerable"], "question": text,
        "corrected_query": f.get("corrected_query"), "corrections": f.get("query_corrections"),
        "hit_at_5": hit5, "initial_refused": f.get("initial_refused"), "uncertain": f.get("uncertain"),
        "refused": f.get("refused"), "error": f.get("error") or f.get("extra_error"),
        "keyphrase_coverage": (sum(fold(k.lower()) in fold(answer) for k in keys) / len(keys)
                               if keys and not f.get("refused") else None),
        "related_docs": o.related, "answer": f.get("answer"), "seconds": round(time.time() - start, 2),
    }


def run_real(backend: RagChatBackend, text: str) -> dict:
    o = backend.answer(text, None)
    f = o.fields
    return {"variant": "real", "question": text, "corrected_query": f.get("corrected_query"),
            "refused": f.get("refused"), "uncertain": f.get("uncertain"), "error": f.get("error") or f.get("extra_error"),
            "sources": o.sources, "related_docs": o.related, "answer": f.get("answer")}


def rate(rows: list[dict], key: str) -> str:
    vals = [r[key] for r in rows if r[key] is not None]
    return f"{sum(map(bool, vals)) / len(vals):.2f}" if vals else "  - "


def mean(rows: list[dict], key: str) -> str:
    vals = [r[key] for r in rows if r[key] is not None]
    return f"{sum(vals) / len(vals):.2f}" if vals else "  - "


def summary(rows: list[dict]) -> None:
    print(f"\n{'variant':8} {'set':12} {'n':>3} {'Hit@5':>6} {'strict refused':>15} {'estimate':>9} "
          f"{'final refused':>14} {'keyphr.':>8} {'corrected':>10}")
    for variant in VARIANTS:
        for label, answerable in (("answerable", True), ("unanswerable", False)):
            rs = [r for r in rows if r["variant"] == variant and r["answerable"] == answerable]
            if not rs:
                continue
            corrected = sum(1 for r in rs if r["corrections"]) / len(rs)
            print(f"{variant:8} {label:12} {len(rs):>3} {rate(rs, 'hit_at_5'):>6} {rate(rs, 'initial_refused'):>15} "
                  f"{rate(rs, 'uncertain'):>9} {rate(rs, 'refused'):>14} {mean(rs, 'keyphrase_coverage'):>8} "
                  f"{corrected:>10.2f}")
    errors = [r for r in rows if r["error"]]
    print(f"\nErrors: {len(errors)}" + (f" (e.g. {errors[0]['id']}: {errors[0]['error'][:120]})" if errors else ""))
    print("Answerable: lower 'final refused' is better. Unanswerable: 'final refused' should stay high;"
          " an estimate there is a risk.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="only the first N answerable and N unanswerable")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    settings = get_settings()
    questions = json.loads(Path(settings.eval_questions_path).read_text(encoding="utf-8"))["questions"]
    if args.limit:
        questions = ([q for q in questions if q["answerable"]][:args.limit]
                     + [q for q in questions if not q["answerable"]][:args.limit])
    names = paper_to_kb_names(settings.kb_manifest_path)
    missing = {f for q in questions for f in q.get("relevant_files", [])
               if unicodedata.normalize("NFC", f) not in names}
    if missing:
        print(f"WARNING: no webapp1/kb document for {sorted(missing)}; Hit@5 is 0 for those questions")
    questions = [with_kb_names(q, names) for q in questions]
    backend = RagChatBackend(settings)
    backend.warm_up()
    config_id = resolve_config_id("auto", backend.config_values(), settings.pilot_uncertain_top_k,
                                  settings.pilot_correction_mode, settings.pilot_bm25_tokenizer,
                                  settings.pilot_query_translate, backend.pipeline_values())
    print(f"Configuration: {config_id} | {len(questions)} questions x {len(VARIANTS)} variants")

    jobs = [(q, v) for q in questions for v in VARIANTS]
    real_path = WEBAPP_DIR / "data" / "real_questions.json"
    real_qs = json.loads(real_path.read_text(encoding="utf-8"))["questions"] if real_path.exists() else []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(lambda job: run_one(backend, *job), jobs))
        real = list(pool.map(lambda text: run_real(backend, text), real_qs))

    out_dir = WEBAPP_DIR / "eval_results"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{config_id}{'-limit' + str(args.limit) if args.limit else ''}.json"
    out.write_text(json.dumps({"config_id": config_id, "rows": rows, "real": real}, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    summary(rows)
    if real:
        print(f"\nReal pilot questions: {sum(1 for r in real if r['refused'])}/{len(real)} refused, "
              f"{sum(1 for r in real if r['uncertain'])} estimates")
        for r in real:
            mark = "REFUSED " if r["refused"] else ("ESTIMATE" if r["uncertain"] else "ANSWER  ")
            print(f"  {mark} {r['question'][:70]}")
    print(f"\nSaved: {out.relative_to(WEBAPP_DIR.parent)}")


if __name__ == "__main__":
    main()
