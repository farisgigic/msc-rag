"""
Baseline retrieval evaluacija PRIJE optimizacije (samo retrieval, bez LLM poziva).

Ne dira results/retrieval_runs.csv — koristi funkcije iz run_experiments.py, ali
piše u results/baseline_before_optimization/<kb>.csv.

Konfiguracije:
  live   — trenutni .env (CHROMA_PATH=./chroma_db, all-MiniLM-L6-v2, puna baza)
  bgem3  — kb_full/chroma_bgem3 + kb_full/store_bgem3 (BAAI/bge-m3, puna baza)

Pitanja: data/eval_questions.json (40 s odgovorom + 10 bez) i
data/eval_questions_hard_unanswerable.json (20 teških bez odgovora).
Odbijanje = retrieval ne vrati nijedan chunk iznad RAG_SIMILARITY_THRESHOLD
(isti uslov kao fallback u RAGEngine.query).

  venv/bin/python results/baseline_before_optimization/run_baseline.py --kb live
  venv/bin/python results/baseline_before_optimization/run_baseline.py --kb bgem3
"""
import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
ALPHAS = [0.0, 0.25, 0.5, 0.75, 1.0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kb", choices=["live", "bgem3"], required=True)
    args = ap.parse_args()
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))

    if args.kb == "bgem3":
        os.environ["CHROMA_PATH"] = "kb_full/chroma_bgem3"
        os.environ["PARENT_STORE_PATH"] = "kb_full/store_bgem3"
        os.environ["EMBEDDING_MODEL"] = "BAAI/bge-m3"
        import rag_engine
        sys.path.insert(0, str(ROOT / "scripts" / "thesis"))
        from run_multilingual_retrieval import MODELS, embeddings_factory
        rag_engine.HuggingFaceEmbeddings = embeddings_factory(MODELS["bgem3"], "cpu")

    from run_experiments import RAGEngine, doc_key, load_questions, question_text, rank_metrics
    import rag_engine

    base = load_questions("data/eval_questions.json", None)
    hard = json.load(open("data/eval_questions_hard_unanswerable.json", encoding="utf-8"))["questions"]
    for q in hard:
        q["set"] = "hard_unanswerable"
    for q in base:
        q["set"] = "base"

    engine = RAGEngine(rag_type="naive", alpha=0.5)
    print(f"kb={args.kb} CHROMA_PATH={rag_engine.CHROMA_PATH} EMBEDDING={os.getenv('EMBEDDING_MODEL')} "
          f"top_k={engine.top_k} threshold={engine.similarity_threshold}", flush=True)

    out_csv = OUT / f"{args.kb}.csv"
    cols = ["kb", "set", "question_id", "answerable", "difficulty", "variant", "correction", "rag_type",
            "alpha", "retrieved_ids", "n_retrieved", "top_score", "first_relevant_rank", "hit_at_1",
            "hit_at_3", "hit_at_5", "reciprocal_rank", "fallback", "retrieval_time"]
    configs = [("bs", True), ("en", True), ("en", False), ("typo", True), ("typo", False)]
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for variant, corr in configs:
            for rt in ("naive", "parent"):
                for a in ALPHAS:
                    engine.rag_type, engine.alpha, engine.use_query_correction = rt, a, corr
                    for q in base + hard:
                        if variant == "typo" and q["set"] == "hard_unanswerable":
                            continue  # nema typo varijante
                        t0 = time.time()
                        res, _, _ = engine.correct_and_retrieve(question_text(q, variant))
                        dt = round(time.time() - t0, 4)
                        w.writerow({
                            "kb": args.kb, "set": q["set"], "question_id": q["id"],
                            "answerable": q["answerable"], "difficulty": q["difficulty"],
                            "variant": variant, "correction": int(corr), "rag_type": rt, "alpha": a,
                            "retrieved_ids": json.dumps([doc_key(d) for d, _ in res], ensure_ascii=False),
                            "n_retrieved": len(res),
                            "top_score": round(float(res[0][1]), 4) if res else 0.0,
                            **rank_metrics(res, q),
                            "fallback": int(len(res) == 0), "retrieval_time": dt,
                        })
                print(f"  {variant} corr={corr} {rt}: gotovo", flush=True)
    print(f"→ {out_csv}")


if __name__ == "__main__":
    main()
