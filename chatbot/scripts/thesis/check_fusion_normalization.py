"""
Provjera osjetljivosti eksperimenta A na normalizaciju hibridnog skora.

U rag_engine.hybrid_search vektorski skor (Chroma relevance iz L2 udaljenosti)
se računa samo za max(4k, 20) najbližih chunkova i NIJE normalizovan, dok se BM25
min-max normalizuje preko cijelog korpusa. Ova skripta ponavlja eksperiment A
(bs pitanja, korekcija uključena) u dvije varijante:
  original — postojeći kod (treba reprodukovati results/tables/A_retrieval_by_alpha.csv)
  matched  — oba signala za SVE chunkove, oba min-max normalizovana preko korpusa
Glavni kod se ne mijenja.

Upotreba (indeks sa 6 dokumenata iz rada, ne trenutni chroma_db):
  CHROMA_PATH=<kb6>/chroma PARENT_STORE_PATH=<kb6>/store venv/bin/python scripts/thesis/check_fusion_normalization.py
"""
import os
os.environ.setdefault("RAG_PROFILE", "paper")  # ponašanje iz rada (vidi settings.py)
import sys
sys.path.insert(0, ".")
import numpy as np
from scipy import stats

import rag_engine
from run_experiments import RAGEngine, rank_metrics, question_text, load_questions

ALPHAS = [0.0, 0.25, 0.5, 0.75, 1.0]
original_search = rag_engine.hybrid_search


def matched_search(query, vectorstore, bm25_index, bm25_docs, top_k, alpha, similarity_threshold):
    n = len(bm25_docs)
    vec = {d.page_content: max(0.0, float(s))
           for d, s in vectorstore.similarity_search_with_relevance_scores(query, k=n)}
    docs = {d.page_content: d for d in bm25_docs}
    contents = list(docs)
    v_norm = rag_engine._normalize([vec.get(c, 0.0) for c in contents])
    # BM25 skor se veže za tekst chunka, ne za poziciju: `contents` nema duplikata,
    # a bm25_docs ih ima (identični chunkovi imaju i identičan BM25 skor).
    b_all = rag_engine._normalize(list(bm25_index.get_scores(query.lower().split())))
    b_by_content = {d.page_content: b for d, b in zip(bm25_docs, b_all)}
    b_norm = [b_by_content[c] for c in contents]
    combined = sorted(((docs[c], alpha * v + (1 - alpha) * b)
                       for c, v, b in zip(contents, v_norm, b_norm)),
                      key=lambda x: x[1], reverse=True)
    return [(d, s) for d, s in combined if s >= similarity_threshold][:top_k]


def run(engine, questions, rag_type, alpha):
    engine.rag_type, engine.alpha, engine.use_query_correction = rag_type, alpha, True
    rr, h5 = [], []
    for q in questions:
        results, _, _ = engine.correct_and_retrieve(question_text(q, "bs"))
        m = rank_metrics(results, q)
        rr.append(m["reciprocal_rank"])
        h5.append(m["hit_at_5"])
    return np.array(rr, dtype=float), np.array(h5, dtype=float)


def holm(pvals):
    order = np.argsort(pvals)
    adj, running = np.empty(len(pvals)), 0.0
    for i, idx in enumerate(order):
        running = max(running, (len(pvals) - i) * pvals[idx])
        adj[idx] = min(1.0, running)
    return adj


def main():
    questions = [q for q in load_questions("data/eval_questions.json", None) if q["answerable"]]
    engine = RAGEngine(rag_type="naive", alpha=0.5)
    out = {}
    for variant, fn in (("original", original_search), ("matched", matched_search)):
        rag_engine.hybrid_search = fn
        for rt in ("naive", "parent"):
            for a in ALPHAS:
                out[(variant, rt, a)] = run(engine, questions, rt, a)
    rag_engine.hybrid_search = original_search

    print("variant,rag_type,alpha,MRR,hit_at_5")
    for (variant, rt, a), (rr, h5) in out.items():
        print(f"{variant},{rt},{a},{rr.mean():.3f},{h5.mean():.3f}")

    for rt in ("naive", "parent"):
        rrs = [out[("matched", rt, a)][0] for a in ALPHAS]
        print(f"\n[matched/{rt}] Friedman p = {stats.friedmanchisquare(*rrs).pvalue:.4f}")
        others = [a for a in ALPHAS if a != 0.5]
        ps = []
        for a in others:
            x, y = out[("matched", rt, a)][0], out[("matched", rt, 0.5)][0]
            ps.append(stats.wilcoxon(x, y).pvalue if (x != y).any() else 1.0)
        for a, p, pa in zip(others, ps, holm(np.array(ps))):
            print(f"  alpha={a} vs 0.5: p={p:.4f}, Holm={pa:.4f}")
        for a in ALPHAS:
            x, y = out[("matched", rt, a)][0], out[("original", rt, a)][0]
            p = stats.wilcoxon(x, y).pvalue if (x != y).any() else 1.0
            print(f"  matched vs original at alpha={a}: diff={x.mean() - y.mean():+.3f}, p={p:.4f}")


if __name__ == "__main__":
    main()
