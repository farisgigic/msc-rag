"""
eval_generation.py — Evaluacija generisanih odgovora (LLM pozivi; troši Groq/Gemini kvotu).

Za istu konfiguraciju kao eval.py (env varijable / --set) postavlja pitanja kroz RAGEngine.query:
  bs  — 40 pitanja s odgovorom + 10 bez odgovora (eval_questions.json) + 20 teških bez odgovora
  en  — ista pitanja na engleskom (--variants bs en)

Metrike (automatske; validacija prema ljudskim ocjenama postoji samo za konfiguracije iz rada):
  correct        — auto_grade iz scripts/thesis/auto_grade.py (sve ključne fraze prisutne, fuzzy ≥ 85)
  refusal_unans  — udio pravilnih odbijanja na pitanjima bez odgovora (REFUSAL_RE ili fallback)
  false_refusal  — udio odbijanja na pitanjima s odgovorom
  cited          — udio odgovorenih (ne-odbijenih) odgovora s bar jednim citatom [n]
  bad_citation   — udio odgovora s citatom [n] većim od broja izvora
  lang_match     — jezik odgovora = jezik pitanja (text_utils.detect_language)
  latency p50    — ukupno vrijeme upita (s)

  venv/bin/python eval_generation.py --config gen_v2 --model groq --log
  venv/bin/python eval_generation.py --config gen_v1 --set PROMPT_VERSION=v1 --model groq --log
"""

import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

OUT_DIR = Path("results/optimization")
LOG_MD = Path("results/optimization_log.md")
COLUMNS = ["config", "model", "variant", "set", "question_id", "answerable", "refused", "grade", "n_sources",
           "citations", "bad_citation", "answer_lang", "latency", "retrieval_time", "generation_time",
           "prompt_tokens", "completion_tokens", "error", "answer"]


def main():
    ap = argparse.ArgumentParser(description="IBU RAG — evaluacija generisanja (LLM pozivi)")
    ap.add_argument("--config", required=True)
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE")
    ap.add_argument("--model", default="groq", choices=["groq", "gemini"])
    ap.add_argument("--rag-type", default="naive")
    ap.add_argument("--variants", nargs="+", default=["bs", "en"])
    ap.add_argument("--suite", default="paper", choices=["paper", "full"])
    ap.add_argument("--questions", nargs="+", default=None, metavar="JSON")
    ap.add_argument("--limit", type=int, default=None, help="samo prvih N pitanja po skupu (probni prolaz)")
    ap.add_argument("--delay", type=float, default=2.0, help="pauza (s) između LLM poziva")
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--note", default="")
    args = ap.parse_args()

    for kv in args.set:
        k, v = kv.split("=", 1)
        os.environ[k] = v
    os.environ.setdefault("RAG_PROFILE", "current")
    sys.path.insert(0, ".")
    sys.path.insert(0, "scripts/thesis")
    from auto_grade import REFUSAL_RE, auto_grade
    from rag_engine import RAGEngine
    from run_experiments import DailyLimitReached, query_with_retry, question_text
    from text_utils import detect_language

    from eval_sets import load_suite
    questions, per_set = [], {}
    for q in load_suite(args.suite, args.questions):
        per_set[q["set"]] = per_set.get(q["set"], 0) + 1
        if not args.limit or per_set[q["set"]] <= args.limit:
            questions.append(q)

    engine = RAGEngine(model=args.model, rag_type=args.rag_type)
    out = OUT_DIR / f"{args.config}.csv"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():  # nastavak prekinutog runa
        with open(out, encoding="utf-8") as f:
            done = {(r["variant"], r["set"], r["question_id"]) for r in csv.DictReader(f) if not r["error"]}
    else:
        with open(out, "w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=COLUMNS).writeheader()

    for variant in args.variants:
        for q in questions:
            if (variant, q["set"], q["id"]) in done:
                continue
            text = question_text(q, variant)
            try:
                r = query_with_retry(engine, text, history=q.get("history"))
            except DailyLimitReached as e:
                print(f"DNEVNI LIMIT — prekidam (nastavak istom komandom): {e}")
                break
            refused = bool(r.fallback_used or re.search(REFUSAL_RE, r.answer, re.I))
            cites = [int(c) for c in re.findall(r"\[(\d{1,2})\]", r.answer)]
            row = {
                "config": args.config, "model": r.model_name, "variant": variant, "set": q["set"],
                "question_id": q["id"], "answerable": q["answerable"], "refused": int(refused),
                # EN odgovor se ocjenjuje engleskim ključnim frazama (ako postoje), inače bosanskim
                "grade": auto_grade(r.answer, (q.get("answer_keyphrases_en") if variant == "en" else None)
                                    or q.get("answer_keyphrases", [])) if q["answerable"] else "",
                "n_sources": r.retrieved_chunks, "citations": json.dumps(sorted(set(cites))),
                "bad_citation": int(any(c < 1 or c > r.retrieved_chunks for c in cites)),
                "answer_lang": detect_language(r.answer), "latency": r.response_time,
                "retrieval_time": r.retrieval_time, "generation_time": r.generation_time,
                "prompt_tokens": r.prompt_tokens, "completion_tokens": r.completion_tokens,
                "error": r.error, "answer": r.answer,
            }
            with open(out, "a", newline="", encoding="utf-8") as f:
                csv.DictWriter(f, fieldnames=COLUMNS).writerow(row)
            print(f"  {variant} {q['id']}: {'ODBIJENO' if refused else row['grade'] or 'odgovoreno'} "
                  f"({r.response_time:.1f}s){' GREŠKA' if r.error else ''}", flush=True)
            time.sleep(args.delay)

    s = summarize(out)
    print(s.to_string(index=False))
    if args.log:
        append_log(args, s)


def summarize(path: Path):
    import pandas as pd
    d = pd.read_csv(path, keep_default_na=False)
    d = d[d.error == ""]
    d["answerable"] = d.answerable.astype(str) == "True"
    rows = []
    for var, g in d.groupby("variant", sort=False):
        a, u = g[g.answerable], g[~g.answerable]
        answered = g[g.refused == 0]
        rows.append({
            "variant": var, "n_ans": len(a), "correct": (a.grade == "correct").mean(),
            "false_refusal": a.refused.mean(), "n_unans": len(u), "refusal_unans": u.refused.mean(),
            "cited": answered.citations.ne("[]").mean() if len(answered) else float("nan"),
            "bad_citation": g.bad_citation.mean(),
            "lang_match": (g.answer_lang == ("en" if var == "en" else "bs")).mean(),
            "latency_p50": g.latency.astype(float).median(),
        })
    return pd.DataFrame(rows).round(3)


def append_log(args, s):
    settings = ", ".join(f"`{kv}`" for kv in args.set) or "default (.env)"
    with open(LOG_MD, "a", encoding="utf-8") as f:
        f.write(f"\n## {args.config} (generisanje) — {datetime.now():%Y-%m-%d %H:%M}\n\n")
        f.write(f"Model: {args.model}, rag: {args.rag_type}, postavke: {settings}\n\n")
        if args.note:
            f.write(f"{args.note}\n\n")
        f.write("| var | n s odg. | tačno (auto) | lažno odbij. | n bez odg. | odbij. (bez odg.) | citat [n] "
                "| neisprav. citat | jezik OK | latencija p50 s |\n|---|---|---|---|---|---|---|---|---|---|\n")
        for r in s.itertuples(index=False):
            f.write(f"| {r.variant} | {r.n_ans} | {r.correct:.3f} | {r.false_refusal:.3f} | {r.n_unans} "
                    f"| {r.refusal_unans:.3f} | {r.cited:.3f} | {r.bad_citation:.3f} | {r.lang_match:.3f} "
                    f"| {r.latency_p50:.2f} |\n")


if __name__ == "__main__":
    main()
