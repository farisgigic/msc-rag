"""
eval.py — Jedinstvena retrieval evaluacija za bilo koju konfiguraciju (bez LLM poziva).

Konfiguracija se zadaje env varijablama (iste kao u .env), pa se svaka optimizacija
uključuje/isključuje bez izmjene koda:

    venv/bin/python eval.py --config baseline_minilm
    venv/bin/python eval.py --config bgem3 --set EMBEDDING_MODEL=BAAI/bge-m3 \
        --set CHROMA_PATH=kb_full/chroma_bgem3 --set PARENT_STORE_PATH=kb_full/store_bgem3 \
        --compare baseline_minilm --log

Skupovi pitanja: --suite paper (rad, podrazumijevano) | full (vidi eval_sets.py) | --questions fajl.json

Metrike (po rag_type × varijanta pitanja):
  Hit@1/3/5, MRR@5, nDCG@5, Recall@5, stopa odbijanja na pitanjima bez odgovora
  (10 iz eval_questions.json + 20 teških), stopa lažnog odbijanja na pitanjima s
  odgovorom, p50/p95 latencija pretrage. Odbijanje = pretraga ne vrati nijedan chunk
  (isti uslov kao fallback u RAGEngine.query).

Relevantnost je ista kao u radu (run_experiments.is_relevant), pa su brojke uporedive.
  nDCG@5   — binarna relevantnost; idealni DCG pretpostavlja onoliko relevantnih chunkova
             koliko pitanje ima fraza u `relevant_contains` (najviše 5).
  Recall@5 — udio fraza iz `relevant_contains` koje se nalaze u nekom od top-5 chunkova
             iz `relevant_files`. Napomena: u trenutnom setu fraze su uglavnom alternativne
             oznake istog odlomka (27/40 pitanja ima jednu frazu), pa je Recall@5 ≈ Hit@5;
             informativan postaje tek za multi-hop pitanja s više odlomaka.

Izlaz: results/optimization/<config>.csv (red po pitanju) i <config>_summary.csv;
--log dodaje redove u results/optimization_log.md (s deltom i 95 % bootstrap CI vs --compare).
"""

import argparse
import json
import math
import os
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

OUT_DIR = Path("results/optimization")
LOG_MD = Path("results/optimization_log.md")
# Varijable koje opisuju konfiguraciju (upisuju se u log)
CONFIG_KEYS = [
    "CHROMA_PATH", "PARENT_STORE_PATH", "EMBEDDING_MODEL", "BM25_TOKENIZER", "FUSION", "LANG_ROUTING",
    "RERANKER", "RERANK_CANDIDATES", "PARENT_SCORE", "REFUSAL_MODE", "REFUSAL_THRESHOLD",
]


def _norm(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).lower().split())


def recall_at_k(results, q: dict) -> float:
    """Udio fraza iz relevant_contains pokrivenih top-k chunkovima iz relevant_files."""
    phrases = q.get("relevant_contains", [])
    if not phrases:
        return float("nan")
    files = {unicodedata.normalize("NFC", f) for f in q.get("relevant_files", [])}
    text = " ".join(
        _norm(doc.page_content) for doc, _ in results
        if not files or unicodedata.normalize("NFC", doc.metadata.get("filename", "")) in files
    )
    return sum(_norm(p) in text for p in phrases) / len(phrases)


def ndcg_at_k(rels: list[int], n_ideal: int, k: int = 5) -> float:
    dcg = sum(r / math.log2(i + 2) for i, r in enumerate(rels[:k]))
    idcg = sum(1 / math.log2(i + 2) for i in range(min(max(n_ideal, 1), k)))
    return dcg / idcg


def bootstrap_ci(diff, b: int = 10_000, seed: int = 42):
    import numpy as np
    rng = np.random.default_rng(seed)
    diff = np.asarray(diff, dtype=float)
    idx = rng.integers(0, len(diff), size=(b, len(diff)))
    means = diff[idx].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def main():
    ap = argparse.ArgumentParser(description="IBU RAG — retrieval evaluacija")
    ap.add_argument("--config", required=True, help="ime konfiguracije (ime izlaznog fajla)")
    ap.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                    help="postavi env varijablu prije učitavanja rag_engine (može više puta)")
    ap.add_argument("--rag-types", nargs="+", default=["naive", "parent"])
    ap.add_argument("--alpha", type=float, default=0.5)
    ap.add_argument("--variants", nargs="+", default=["bs", "en", "typo"])
    ap.add_argument("--no-correction", action="store_true", help="isključi fuzzy korekciju upita")
    ap.add_argument("--suite", default="paper", choices=["paper", "full"],
                    help="paper = skupovi iz rada; full = + izmjene za punu bazu + kurikulumi + dodatna pitanja")
    ap.add_argument("--questions", nargs="+", default=None, metavar="JSON",
                    help="drugi skup(ovi) pitanja umjesto podrazumijevanih (ime skupa = ime fajla)")
    ap.add_argument("--compare", default=None, help="config s kojim se računa delta (npr. baseline_minilm)")
    ap.add_argument("--log", action="store_true", help="dodaj red(ove) u results/optimization_log.md")
    ap.add_argument("--note", default="", help="kratka napomena za log")
    args = ap.parse_args()

    for kv in args.set:
        k, v = kv.split("=", 1)
        os.environ[k] = v
    # run_experiments.py podrazumijeva profil rada; eval mjeri trenutni pipeline
    os.environ.setdefault("RAG_PROFILE", "current")
    sys.path.insert(0, ".")
    from run_experiments import doc_key, is_relevant, question_text
    from rag_engine import RAGEngine

    from eval_sets import load_suite
    questions = load_suite(args.suite, args.questions)

    import rag_engine
    from embeddings import read_index_meta
    engine = RAGEngine(alpha=args.alpha, use_query_correction=not args.no_correction)
    # Efektivne vrijednosti (nakon .env, defaulta i RAG_PROFILE)
    config = {"RAG_PROFILE": os.getenv("RAG_PROFILE", "current"),
              **{k: str(getattr(rag_engine, k, os.getenv(k, ""))) for k in CONFIG_KEYS},
              "QUERY_CORRECTION_MODE": __import__("query_processor").CORRECTION_MODE,
              "CHUNKING (indeks)": read_index_meta(rag_engine.PARENT_STORE_PATH).get("chunking", "?"),
              "top_k": str(engine.top_k)}
    print(f"[eval] {args.config}: " + ", ".join(f"{k}={v}" for k, v in config.items() if v), flush=True)

    rows = []
    for rag_type in args.rag_types:
        engine.rag_type = rag_type
        for variant in args.variants:
            for q in questions:
                if variant == "typo" and q["set"] == "hard_unanswerable":
                    continue
                t0 = time.time()
                text = question_text(q, variant)
                if q.get("history"):  # follow-up: prepisivanje u samostalno pitanje (ako je uključeno)
                    text = engine.contextualize(text, q["history"])
                results, corrected, _ = engine.correct_and_retrieve(text)
                dt = time.time() - t0
                rels = [int(is_relevant(doc, q)) for doc, _ in results[:5]] if q["answerable"] else []
                rank = next((i for i, r in enumerate(rels, 1) if r), None)
                rows.append({
                    "config": args.config, "rag_type": rag_type, "variant": variant,
                    "set": q["set"], "question_id": q["id"], "answerable": q["answerable"],
                    "difficulty": q["difficulty"], "corrected_query": corrected,
                    "retrieved_ids": json.dumps([doc_key(d) for d, _ in results], ensure_ascii=False),
                    "n_retrieved": len(results),
                    "top_score": round(float(results[0][1]), 4) if results else 0.0,
                    "refused": int(len(results) == 0),
                    "first_relevant_rank": rank or "",
                    "hit_at_1": int(bool(rank) and rank <= 1) if q["answerable"] else "",
                    "hit_at_3": int(bool(rank) and rank <= 3) if q["answerable"] else "",
                    "hit_at_5": int(bool(rank) and rank <= 5) if q["answerable"] else "",
                    "rr": round(1 / rank, 4) if rank else (0.0 if q["answerable"] else ""),
                    "ndcg_at_5": round(ndcg_at_k(rels, len(q.get("relevant_contains", []))), 4)
                    if q["answerable"] else "",
                    "recall_at_5": round(recall_at_k(results[:5], q), 4) if q["answerable"] else "",
                    "retrieval_ms": round(dt * 1000, 1),
                })
            print(f"  {rag_type} {variant}: gotovo", flush=True)

    import pandas as pd
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    d = pd.DataFrame(rows)
    d.to_csv(OUT_DIR / f"{args.config}.csv", index=False)
    s = summarize(d)
    s.to_csv(OUT_DIR / f"{args.config}_summary.csv", index=False)

    base = None
    if args.compare:
        p = OUT_DIR / f"{args.compare}.csv"
        if p.exists():
            base = pd.read_csv(p)
        else:
            print(f"[eval] UPOZORENJE: {p} ne postoji — delta se ne računa")
    s = add_deltas(s, d, base)
    print(s.to_string(index=False))
    if args.log:
        append_log(args, config, s)


def summarize(d):
    import pandas as pd
    out = []
    for (rt, var), g in d.groupby(["rag_type", "variant"], sort=False):
        a = g[g.answerable == True]  # noqa: E712
        u = g[g.answerable == False]  # noqa: E712
        out.append({
            "rag_type": rt, "variant": var, "n_ans": len(a),
            "hit1": a.hit_at_1.astype(float).mean(), "hit3": a.hit_at_3.astype(float).mean(),
            "hit5": a.hit_at_5.astype(float).mean(), "mrr": a.rr.astype(float).mean(),
            "ndcg5": a.ndcg_at_5.astype(float).mean(), "recall5": a.recall_at_5.astype(float).mean(),
            "n_unans": len(u), "refusal_unans": u.refused.mean() if len(u) else float("nan"),
            "false_refusal": a.refused.mean(),
            "p50_ms": g.retrieval_ms.median(), "p95_ms": g.retrieval_ms.quantile(0.95),
        })
    return pd.DataFrame(out).round(3)


def add_deltas(s, d, base):
    s = s.copy()
    s["d_mrr"], s["d_mrr_ci"], s["d_hit1"], s["d_refusal"] = "", "", "", ""
    if base is None:
        return s
    for i, r in s.iterrows():
        cur = d[(d.rag_type == r.rag_type) & (d.variant == r.variant) & (d.answerable == True)]  # noqa: E712
        old = base[(base.rag_type == r.rag_type) & (base.variant == r.variant) & (base.answerable == True)]  # noqa: E712
        m = cur.merge(old, on=["set", "question_id"], suffixes=("", "_b"))
        if m.empty:
            continue
        diff = m.rr.astype(float) - m.rr_b.astype(float)
        lo, hi = bootstrap_ci(diff)
        s.at[i, "d_mrr"] = round(diff.mean(), 3)
        s.at[i, "d_mrr_ci"] = f"[{lo:+.3f}, {hi:+.3f}]"
        s.at[i, "d_hit1"] = round(m.hit_at_1.astype(float).mean() - m.hit_at_1_b.astype(float).mean(), 3)
        ou = base[(base.rag_type == r.rag_type) & (base.variant == r.variant) & (base.answerable == False)]  # noqa: E712
        if len(ou):
            s.at[i, "d_refusal"] = round(r.refusal_unans - ou.refused.mean(), 3)
    return s


def append_log(args, config, s):
    new = not LOG_MD.exists()
    with open(LOG_MD, "a", encoding="utf-8") as f:
        if new:
            f.write("# Optimizacijski log\n\n"
                    "Generiše `eval.py --log`. Samo retrieval (bez LLM-a); 40 pitanja s odgovorom, "
                    "30 bez odgovora (10 + 20 teških; za `typo` samo 10). α = 0.5 ako nije navedeno. "
                    "ΔMRR: upareno po pitanju, 95 % bootstrap CI (10.000 uzoraka).\n\n")
        settings = ", ".join(f"`{k}={v}`" for k, v in config.items() if v)
        f.write(f"\n## {args.config} — {datetime.now():%Y-%m-%d %H:%M}\n\n")
        f.write(f"Postavke: {settings}, α={args.alpha}, korekcija={'off' if args.no_correction else 'on'}"
                + (f", poređenje: `{args.compare}`" if args.compare else "") + "\n\n")
        if args.note:
            f.write(f"{args.note}\n\n")
        f.write("| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. "
                "| p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |\n")
        f.write("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|\n")
        for r in s.itertuples(index=False):
            f.write(f"| {r.rag_type} | {r.variant} | {r.hit1:.3f} | {r.hit3:.3f} | {r.hit5:.3f} | {r.mrr:.3f} "
                    f"| {r.ndcg5:.3f} | {r.recall5:.3f} | {r.refusal_unans:.3f} ({r.n_unans}) | {r.false_refusal:.3f} "
                    f"| {r.p50_ms:.0f} | {r.d_mrr} {r.d_mrr_ci} | {r.d_hit1} | {r.d_refusal} |\n")


if __name__ == "__main__":
    main()
