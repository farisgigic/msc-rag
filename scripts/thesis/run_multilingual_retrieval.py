"""
Eksperiment E: višejezični embedding modeli umjesto all-MiniLM-L6-v2 (samo retrieval, bez LLM poziva).

Ponavlja eksperimente A (bs pitanja, naive/parent × α) i C (en pitanja) na indeksu sa 6 dokumenata iz rada,
za svaki embedding model u zasebnom ChromaDB direktoriju. BM25, chunking i parent store su identični.
Pored originalne fuzije računa i fuziju sa usklađenom normalizacijom (vidi check_fusion_normalization.py).

  venv/bin/python scripts/thesis/run_multilingual_retrieval.py --model e5 --build     # indeks + retrieval
  venv/bin/python scripts/thesis/run_multilingual_retrieval.py --model minilm         # samo retrieval
Rezultati: results/multilingual/<model>.csv (jedan red po pitanju i konfiguraciji).

Eksperiment skaliranja (puna baza: 44 PDF-a + 123 HTML stranice kurikuluma):
  venv/bin/python scripts/thesis/run_multilingual_retrieval.py --model bgem3 --build --kb kb_full --html --out results/full_kb \
      --fusion original
"""
import os
os.environ.setdefault("RAG_PROFILE", "paper")  # ponašanje iz rada (vidi settings.py)
import argparse
import csv
import os
import sys
from pathlib import Path

MODELS = {
    "minilm": {"name": "sentence-transformers/all-MiniLM-L6-v2", "query": "", "passage": ""},
    # E5 zahtijeva prefikse "query: " / "passage: " (model card)
    "e5": {"name": "intfloat/multilingual-e5-base", "query": "query: ", "passage": "passage: "},
    "bgem3": {"name": "BAAI/bge-m3", "query": "", "passage": ""},
}
ALPHAS = [0.0, 0.25, 0.5, 0.75, 1.0]
SCRATCH_KB = os.getenv("KB6_DIR", "kb6")  # direktorij sa data/pravilnici (6 PDF-ova iz rada) i njihovim indeksima


def embeddings_factory(cfg, device):
    from langchain_huggingface import HuggingFaceEmbeddings

    def make(**_ignored):
        enc = {"normalize_embeddings": True}
        return HuggingFaceEmbeddings(
            model_name=cfg["name"],
            model_kwargs={"device": device},
            encode_kwargs={**enc, **({"prompt": cfg["passage"]} if cfg["passage"] else {})},
            query_encode_kwargs={**enc, **({"prompt": cfg["query"]} if cfg["query"] else {})},
        )
    return make


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=MODELS, required=True)
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--kb", default=SCRATCH_KB, help="direktorij sa data/pravilnici (6 PDF-ova iz rada)")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--html", action="store_true", help="indeksiraj i <kb>/data/faq_html")
    ap.add_argument("--out", default="results/multilingual")
    ap.add_argument("--fusion", choices=["original", "matched"], nargs="+", default=["original", "matched"])
    args = ap.parse_args()
    if not args.kb:
        sys.exit("Navedi --kb (direktorij sa data/pravilnici).")

    cfg = MODELS[args.model]
    kb = Path(args.kb)
    chroma_path = kb / f"chroma_{args.model}"
    store_path = kb / f"store_{args.model}"
    os.environ["CHROMA_PATH"] = str(chroma_path)
    os.environ["PARENT_STORE_PATH"] = str(store_path)
    os.environ["EMBEDDING_MODEL"] = cfg["name"]
    factory = embeddings_factory(cfg, args.device)

    sys.path.insert(0, ".")
    if args.build:
        import ingest
        ingest.HuggingFaceEmbeddings = factory
        ingest.EMBEDDING_MODEL = cfg["name"]
        docs = ingest.load_pdfs(str(kb / "data" / "pravilnici"))
        if args.html:
            docs += ingest.load_html_files(str(kb / "data" / "faq_html"))
        ingest.build_all(docs, str(chroma_path), str(store_path))

    import numpy as np  # noqa: F401
    import rag_engine
    rag_engine.HuggingFaceEmbeddings = factory
    from check_fusion_normalization import matched_search
    from run_experiments import RAGEngine, rank_metrics, question_text, load_questions

    original_search = rag_engine.hybrid_search
    questions = [q for q in load_questions("data/eval_questions.json", None) if q["answerable"]]
    engine = RAGEngine(rag_type="naive", alpha=0.5)

    configs = [("bs", True), ("en", True), ("en", False)]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"{args.model}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["model", "fusion", "variant", "correction", "rag_type", "alpha",
                    "question_id", "reciprocal_rank", "hit_at_1", "hit_at_5"])
        for fusion, fn in [f for f in (("original", original_search), ("matched", matched_search))
                           if f[0] in args.fusion]:
            rag_engine.hybrid_search = fn
            for variant, corr in configs:
                for rt in ("naive", "parent"):
                    for a in ALPHAS:
                        engine.rag_type, engine.alpha, engine.use_query_correction = rt, a, corr
                        for q in questions:
                            res, _, _ = engine.correct_and_retrieve(question_text(q, variant))
                            m = rank_metrics(res, q)
                            w.writerow([args.model, fusion, variant, int(corr), rt, a, q["id"],
                                        m["reciprocal_rank"], m["hit_at_1"], m["hit_at_5"]])
                print(f"[{args.model}] {fusion} {variant} correction={corr}: gotovo", flush=True)
    rag_engine.hybrid_search = original_search
    print(f"→ {out / (args.model + '.csv')}")


if __name__ == "__main__":
    main()
