"""
Generacijski eksperimenti nakon recenzije (indeks sa 6 dokumenata iz rada):

  F  oracle      — 40 odgovorljivih bs pitanja; kontekst = ground-truth chunkovi (bez pretrage)
  G  bgem3       — bs pitanja (50): BGE-M3, Naive RAG, α = 0.5, korekcija uključena (isto kao D, samo drugi embedding)
                   en pitanja (50): BGE-M3, α = 1, bez korekcije (rutiranje po jeziku, post hoc)
  H  hard        — 20 teških pitanja bez odgovora (data/eval_questions_hard_unanswerable.json), bs,
                   Naive RAG, α = 0.5, korekcija uključena, sa MiniLM (konfiguracija D) i BGE-M3

Svaki proces koristi jedan retriever i jedan model i piše u results/generation_v2/<retriever>_<model>.csv
(resume: urađeni redovi se preskaču, dnevni limit API-ja prekida proces).

  venv/bin/python scripts/thesis/run_generation_v2.py --retriever minilm --model groq --experiments F H --kb <kb6>
  venv/bin/python scripts/thesis/run_generation_v2.py --retriever bgem3  --model groq --experiments H G --kb <kb6>
"""
import os
os.environ.setdefault("RAG_PROFILE", "paper")  # ponašanje iz rada (vidi settings.py)
import argparse
import json
import os
import sys
import time
from pathlib import Path

GEN_MODELS = {"groq": "openai/gpt-oss-120b", "gemini": "gemini-3.8-flash"}
COLUMNS = ["experiment", "question_id", "variant", "model", "retriever", "rag_type", "alpha",
           "query_correction", "timestamp", "answerable", "query", "corrected_query", "retrieved_ids",
           "hit_at_5", "latency", "retrieval_time", "generation_time", "prompt_tokens",
           "completion_tokens", "token_source", "tokens_per_second", "keyphrase_coverage", "error", "answer"]
KEY = ["experiment", "question_id", "variant", "model", "retriever"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--retriever", choices=["minilm", "bgem3"], required=True)
    ap.add_argument("--model", choices=GEN_MODELS, required=True)
    ap.add_argument("--experiments", nargs="+", choices=["F", "G", "H"], required=True)
    ap.add_argument("--kb", default=os.getenv("KB6_DIR", "kb6"))
    ap.add_argument("--delay", type=float, default=2.5)
    args = ap.parse_args()
    kb = Path(args.kb)

    from run_multilingual_retrieval import MODELS as EMB, embeddings_factory
    os.environ["CHROMA_PATH"] = str(kb / f"chroma_{args.retriever}")
    os.environ["PARENT_STORE_PATH"] = str(kb / f"store_{args.retriever}")
    os.environ["EMBEDDING_MODEL"] = EMB[args.retriever]["name"]
    sys.path.insert(0, ".")
    import rag_engine
    rag_engine.HuggingFaceEmbeddings = embeddings_factory(EMB[args.retriever], "cpu")
    from run_experiments import (CsvSink, DailyLimitReached, RAGEngine, is_relevant, keyphrase_coverage,
                                 load_questions, now, query_with_retry, question_text, rank_metrics)

    sink = CsvSink(Path("results/generation_v2") / f"{args.retriever}_{args.model}.csv", COLUMNS, KEY)
    engine = RAGEngine(model=args.model, rag_type="naive", alpha=0.5)
    base = load_questions("data/eval_questions.json", None)
    hard = json.load(open("data/eval_questions_hard_unanswerable.json", encoding="utf-8"))["questions"]

    # Retrieval prolazi kroz omotač, da se zapamte vraćeni dokumenti (za Hit@5) ili podmetne oracle kontekst
    original = engine.correct_and_retrieve
    state = {"oracle": None, "last": []}

    def wrapped(question):
        if state["oracle"] is not None:
            res, corrected, corr = [(d, 1.0) for d in state["oracle"]], question, []
        else:
            res, corrected, corr = original(question)
        state["last"] = res
        return res, corrected, corr
    engine.correct_and_retrieve = wrapped

    _, naive_docs = engine._get_bm25_naive()

    plan = []  # (experiment, question, variant, alpha, correction, oracle_docs)
    for exp in args.experiments:
        if exp == "F":
            for q in base:
                if q["answerable"]:
                    gold = [d for d in naive_docs if is_relevant(d, q)][:5]
                    plan.append(("F", q, "bs", None, False, gold))
        elif exp == "G" and args.retriever == "bgem3":
            plan += [("G", q, "bs", 0.5, True, None) for q in base]
            plan += [("G", q, "en", 1.0, False, None) for q in base]
        elif exp == "H":
            plan += [("H", q, "bs", 0.5, True, None) for q in hard]

    retriever_label = "oracle" if args.experiments == ["F"] else args.retriever
    for n, (exp, q, variant, alpha, corr, gold) in enumerate(plan, 1):
        ret = "oracle" if exp == "F" else args.retriever
        key = dict(experiment=exp, question_id=q["id"], variant=variant, model=GEN_MODELS[args.model], retriever=ret)
        if sink.has(**key):
            continue
        engine.alpha = alpha if alpha is not None else 0.5
        engine.use_query_correction = corr
        state["oracle"] = gold
        text = question_text(q, variant)
        try:
            result = query_with_retry(engine, text)
        except DailyLimitReached as e:
            print(f"DNEVNI LIMIT ({args.model}) — prekidam; pokreni ponovo kasnije.\n{e}")
            return
        hit = rank_metrics(state["last"], q)["hit_at_5"] if q["answerable"] else ""
        sink.write({**key, "rag_type": "oracle" if exp == "F" else "naive", "alpha": "" if exp == "F" else alpha,
                    "query_correction": int(corr), "timestamp": now(), "answerable": q["answerable"],
                    "query": text, "corrected_query": result.corrected_query,
                    "retrieved_ids": json.dumps(result.retrieved_ids), "hit_at_5": hit,
                    "latency": result.response_time, "retrieval_time": result.retrieval_time,
                    "generation_time": result.generation_time, "prompt_tokens": result.prompt_tokens,
                    "completion_tokens": result.completion_tokens, "token_source": result.token_source,
                    "tokens_per_second": result.tokens_per_second,
                    "keyphrase_coverage": keyphrase_coverage(result.answer, q), "error": result.error,
                    "answer": result.answer})
        print(f"[{args.retriever}/{args.model}] {exp} {variant} {q['id']} ({n}/{len(plan)}): "
              f"{'GREŠKA ' + result.error[:80] if result.error else f'{result.response_time:.2f}s'}", flush=True)
        time.sleep(args.delay)
    print(f"[{args.retriever}/{args.model}] gotovo ({retriever_label})")


if __name__ == "__main__":
    main()
