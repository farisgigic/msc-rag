"""
Behavior preservation (roadmap Section 17): through the web adapter, the real RAG engine must
retrieve exactly the chunks recorded in the paper's Experiment A for the same configuration.
Retrieval only — no LLM call, no tokens. Skipped when the indexes are not built.

Known engine behaviour: hybrid_search() orders chunks with *identical* combined scores by Python set
iteration order, which depends on PYTHONHASHSEED. Across seeds this changes only the order of tied
chunks (Hit@5 never changes; of the paper's ten configurations only Parent α = 0 MRR moves, 0.449 vs
0.461). The test therefore requires the paper's per-question Hit@5 and reciprocal rank for every answerable
question (verified stable across seeds for these configurations); tied chunks may swap, even at rank 5.
Deployments set PYTHONHASHSEED=0 so ordering is reproducible.

The live knowledge base may since have been extended with new documents, so the test runs against a
temporary copy of the paper's backed-up indexes (chatbot/kb_backup_paper_2026-11-10). A copy is used
because ChromaDB rewrites its files when it opens them, and the backup must stay untouched.

Run:  chatbot/venv/bin/python -m pytest webapp1/tests/test_rag_preservation.py -q
"""

import csv
import json
from pathlib import Path

import pytest

from webapp1.config import CHATBOT_DIR, Settings

RUNS = CHATBOT_DIR / "results" / "retrieval_runs.csv"
PAPER_KB = CHATBOT_DIR / "kb_backup_paper_2026-11-10"
QUESTIONS = CHATBOT_DIR / "data" / "eval_questions.json"

pytestmark = pytest.mark.skipif(
    not (PAPER_KB / "chroma_db").exists() or not RUNS.exists(),
    reason="Backup of the paper's knowledge base or experiment results not available")


def _paper_rows(rag_type: str, alpha: float) -> dict[str, dict]:
    rows = {}
    with open(RUNS, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if (r["experiment"] == "A" and r["variant"] == "bs" and r["rag_type"] == rag_type
                    and float(r["alpha"]) == alpha and r["query_correction"] == "True"):
                rows[r["question_id"]] = r
    return rows


@pytest.fixture(scope="module")
def paper_kb(tmp_path_factory):
    import shutil
    import sys
    # rag_engine fixes CHROMA_PATH at import time; it must be imported for the first time here
    assert "rag_engine" not in sys.modules, "run this test in its own pytest process"
    dst = tmp_path_factory.mktemp("paper_kb")
    for name in ("chroma_db", "parent_docs_store"):
        shutil.copytree(PAPER_KB / name, dst / name)
    return dst


@pytest.fixture(scope="module")
def questions():
    return {q["id"]: q for q in json.loads(Path(QUESTIONS).read_text(encoding="utf-8"))["questions"]}


@pytest.mark.parametrize("rag_type,alpha", [("naive", 0.5), ("parent", 0.25)])
def test_retrieval_matches_paper(rag_type, alpha, questions, paper_kb):
    from webapp1.chat_service import RagChatBackend
    from webapp1.research import is_relevant, rank_metrics

    backend = RagChatBackend(Settings(pilot_rag_type=rag_type, pilot_alpha=alpha, pilot_query_correction=True,
                                      pilot_correction_mode="legacy",  # the paper's correction
                                      pilot_bm25_tokenizer="whitespace", rag_profile="paper", pilot_query_glossary=False,
                                      embedding_model="sentence-transformers/all-MiniLM-L6-v2",
                                      chroma_path=str(paper_kb / "chroma_db"),
                                      parent_store_path=str(paper_kb / "parent_docs_store")))
    expected = _paper_rows(rag_type, alpha)
    assert len(expected) == 50, "expected 50 Bosnian questions in Experiment A"
    mismatches = []
    for qid, row in expected.items():
        q = questions[qid]
        docs, _, _ = backend.engine.correct_and_retrieve(q["question_bs"])
        if q["answerable"]:
            m = rank_metrics([is_relevant(d, q) for d, _ in docs])
            paper = (row["hit_at_5"] in ("1", "True"), round(float(row["reciprocal_rank"]), 4))
            if (m["hit_at_5"], round(m["reciprocal_rank"], 4)) != paper:
                mismatches.append((qid, paper, m))
    assert not mismatches, f"{len(mismatches)} of 50 questions retrieve differently, e.g. {mismatches[:2]}"
