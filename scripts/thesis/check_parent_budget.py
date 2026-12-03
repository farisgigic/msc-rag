"""
Parent-Document vs. Naive RAG pri jednakoj količini teksta (eksperiment A, bs pitanja).

Parent vraća do 5 parent chunkova (≤ 10.000 znakova), Naive 5 chunkova (≤ 4.000 znakova),
pa je poređenje Hit@5 u radu pristrasno u korist Parent. Ova skripta računa:
  naive_hit12  — Naive, prvih 12 chunkova (≈ 9.600 znakova, približno budžet Parent top-5)
  parent_hit5  — Parent, relevantnost na vraćenim parent chunkovima (kao u radu)
  parent_child — Parent, relevantnost na najbolje rangiranom child chunku svakog parenta
                 (≤ 5 × 400 znakova)
uz McNemar test za parove. Glavni kod se ne mijenja.

  CHROMA_PATH=<kb6>/chroma PARENT_STORE_PATH=<kb6>/store venv/bin/python scripts/thesis/check_parent_budget.py
"""
import os
os.environ.setdefault("RAG_PROFILE", "paper")  # ponašanje iz rada (vidi settings.py)
import sys
sys.path.insert(0, ".")
import numpy as np
from scipy.stats import binomtest

import rag_engine
from run_experiments import RAGEngine, is_relevant, question_text, load_questions

ALPHAS = [0.0, 0.25, 0.5, 0.75, 1.0]


def hit(docs, q):
    return int(any(is_relevant(d, q) for d in docs))


def parent_with_children(engine, query):
    """Kao RAGEngine._retrieve_parent, ali vraća i najbolji child za svaki parent."""
    bm25_idx, bm25_docs = engine._get_bm25_child()
    children = rag_engine.hybrid_search(
        query=query, vectorstore=engine._get_child_vs(), bm25_index=bm25_idx,
        bm25_docs=bm25_docs, top_k=engine.top_k * 2, alpha=engine.alpha,
        similarity_threshold=engine.similarity_threshold)
    best_child, order = {}, []
    for doc, _ in children:
        pid = doc.metadata.get("parent_id")
        if pid and pid not in best_child:
            best_child[pid] = doc
            order.append(pid)
            if len(order) >= engine.top_k:
                break
    return [best_child[p] for p in order]


def mcnemar(a, b):
    n01 = int(((a == 0) & (b == 1)).sum())
    n10 = int(((a == 1) & (b == 0)).sum())
    p = binomtest(n10, n01 + n10, 0.5).pvalue if n01 + n10 else 1.0
    return n10, n01, p


def main():
    questions = [q for q in load_questions("data/eval_questions.json", None) if q["answerable"]]
    engine = RAGEngine(rag_type="naive", alpha=0.5)
    engine.use_query_correction = True
    print("alpha,naive_hit5,naive_hit12,parent_hit5,parent_child_hit5,"
          "parent5_vs_naive12(n10;n01;p),child5_vs_naive5(n10;n01;p)")
    for a in ALPHAS:
        engine.alpha = a
        n5, n12, p5, pc = [], [], [], []
        for q in questions:
            query, _ = engine._query_processor.correct(question_text(q, "bs"))
            engine.rag_type, engine.top_k = "naive", 12
            naive = [d for d, _ in engine.retrieve(query)]
            engine.top_k = 5
            n5.append(hit(naive[:5], q))
            n12.append(hit(naive, q))
            engine.rag_type = "parent"
            p5.append(hit([d for d, _ in engine.retrieve(query)], q))
            pc.append(hit(parent_with_children(engine, query), q))
        n5, n12, p5, pc = map(np.array, (n5, n12, p5, pc))
        t1, t2 = mcnemar(p5, n12), mcnemar(pc, n5)
        print(f"{a},{n5.mean():.3f},{n12.mean():.3f},{p5.mean():.3f},{pc.mean():.3f},"
              f"{t1[0]};{t1[1]};{t1[2]:.3f},{t2[0]};{t2[1]};{t2[2]:.3f}")


if __name__ == "__main__":
    main()
