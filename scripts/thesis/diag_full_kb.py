"""
Dijagnostika eksperimenta skaliranja: iz kojih dokumenata dolaze top-5 rezultati na punoj bazi
(originalnih 6 dokumenata, ostali pravilnici, kurikulumi PDF/HTML) i koliko je relevantnih chunkova
istisnuto novim dokumentima. Original fusion; zadano Naive RAG, bs pitanja s korekcijom.

  venv/bin/python scripts/thesis/diag_full_kb.py --model minilm --alpha 0.5
Izlaz: results/full_kb/diag_<model>_<rag_type>_a<alpha>_<variant>.csv (jedan red po pitanju) i sažetak u ispisu.
"""
import os
os.environ.setdefault("RAG_PROFILE", "paper")  # ponašanje iz rada (vidi settings.py)
import argparse
import csv
import os
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from run_multilingual_retrieval import MODELS, embeddings_factory

KB6 = {unicodedata.normalize("NFC", f) for f in (
    "IBU_Studentski_vodic_61ce6fbfba.pdf", "Pravila studiranja za prvi ciklus.pdf",
    "Pravila studiranja za drugi ciklus.pdf", "Pravila studiranja za treći ciklus.pdf",
    "Pravilnik o izboru u akademska zvanja- IBU  update pdf.pdf",
    "Pravilnik o stipendiranju studenata IBU - 29.09.2025..pdf")}


def group(filename):
    f = unicodedata.normalize("NFC", filename)
    if f in KB6:
        return "kb6"
    if f.startswith("Kurikulum"):
        return "curriculum_html" if f.endswith(".html") else "curriculum_pdf"
    return "other_rulebook"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=MODELS, required=True)
    ap.add_argument("--alpha", type=float, default=0.5)
    ap.add_argument("--rag-type", default="naive", choices=["naive", "parent"])
    ap.add_argument("--kb", default="kb_full")
    ap.add_argument("--variant", default="bs", choices=["bs", "en"])
    ap.add_argument("--no-correction", action="store_true")
    args = ap.parse_args()

    cfg = MODELS[args.model]
    kb = Path(args.kb)
    os.environ["CHROMA_PATH"] = str(kb / f"chroma_{args.model}")
    os.environ["PARENT_STORE_PATH"] = str(kb / f"store_{args.model}")
    os.environ["EMBEDDING_MODEL"] = cfg["name"]
    sys.path.insert(0, ".")
    import rag_engine
    rag_engine.HuggingFaceEmbeddings = embeddings_factory(cfg, "cpu")
    from run_experiments import RAGEngine, is_relevant, load_questions, question_text

    questions = [q for q in load_questions("data/eval_questions.json", None) if q["answerable"]]
    engine = RAGEngine(rag_type=args.rag_type, alpha=args.alpha)
    engine.use_query_correction = not args.no_correction

    tag = f"{args.variant}{'' if engine.use_query_correction else '_nocorr'}"
    out = Path("results/full_kb") / f"diag_{args.model}_{args.rag_type}_a{args.alpha}_{tag}.csv"
    totals, first_wrong = Counter(), Counter()
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["question_id", "hit_at_5", "n_kb6", "n_other_rulebook", "n_curriculum_pdf",
                    "n_curriculum_html", "top1_group", "top5_files"])
        for q in questions:
            res, _, _ = engine.correct_and_retrieve(question_text(q, args.variant))
            groups = [group(d.metadata.get("filename", "")) for d, _ in res]
            hit = int(any(is_relevant(d, q) for d, _ in res))
            c = Counter(groups)
            totals.update(groups)
            if not hit and groups:
                first_wrong[groups[0]] += 1
            w.writerow([q["id"], hit, c["kb6"], c["other_rulebook"], c["curriculum_pdf"], c["curriculum_html"],
                        groups[0] if groups else "",
                        " | ".join(unicodedata.normalize("NFC", d.metadata.get("filename", "")) for d, _ in res)])
    n = sum(totals.values())
    print(f"[{args.model} {args.rag_type} α={args.alpha} {tag}] udio top-5 rezultata po grupi (n={n}):")
    for g in ("kb6", "other_rulebook", "curriculum_pdf", "curriculum_html"):
        print(f"  {g:16s} {totals[g]:4d}  {totals[g] / n:.1%}")
    print("  top-1 grupa kod promašaja (Hit@5 = 0):", dict(first_wrong))
    print(f"→ {out}")


if __name__ == "__main__":
    main()
