"""
The research helpers copied into webapp1/research.py must stay identical to the originals
used for the paper, and the metric helpers must compute what the paper computes.
"""

import ast
from pathlib import Path
from types import SimpleNamespace

from webapp1 import research
from webapp1.questionnaire import parse_answers, sus_score

CHATBOT = Path(__file__).resolve().parents[2] / "chatbot"


def _function_source(path: Path, name: str) -> str:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            if ast.get_docstring(node):
                node.body = node.body[1:]  # docstrings may differ; code may not
            node.returns = None  # type hints may differ (Document is not imported here)
            for arg in node.args.args:
                arg.annotation = None
            return ast.unparse(node)
    raise AssertionError(f"{name} not found in {path}")


def _assign_value(path: Path, name: str):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(name)


WEB = Path(research.__file__)


def test_refusal_regex_identical():
    assert research.REFUSAL_RE == _assign_value(CHATBOT / "scripts" / "thesis" / "analyze_experiments.py", "REFUSAL_RE")


def test_is_relevant_identical():
    assert _function_source(WEB, "is_relevant") == _function_source(CHATBOT / "run_experiments.py", "is_relevant")
    assert _function_source(WEB, "_norm") == _function_source(CHATBOT / "run_experiments.py", "_norm")


def test_doc_key_identical():
    assert _function_source(WEB, "doc_key") == _function_source(CHATBOT / "rag_engine.py", "doc_key")


def test_refusal_detection():
    assert research.is_refusal("Nažalost, nemam tu informaciju u bazi. Molim kontaktirajte ...")
    assert research.is_refusal("I do not have that information in the database.")
    assert not research.is_refusal("Čas traje 45 minuta.")
    assert not research.is_refusal(None)


def test_rank_metrics():
    assert research.rank_metrics([False, True, False]) == {
        "hit_at_1": False, "hit_at_3": True, "hit_at_5": True, "reciprocal_rank": 0.5}
    assert research.rank_metrics([False] * 5)["reciprocal_rank"] == 0.0
    assert research.rank_metrics([])["hit_at_5"] is False


def test_is_relevant_behaviour():
    q = {"relevant_files": ["Pravila studiranja za prvi ciklus.pdf"], "relevant_contains": ["pauza u trajanju od 15 minuta"]}
    hit = SimpleNamespace(page_content="Između časova je pauza\n u trajanju od 15 minuta.",
                          metadata={"filename": "Pravila studiranja za prvi ciklus.pdf", "page": 5})
    wrong_file = SimpleNamespace(page_content=hit.page_content,
                                 metadata={"filename": "Pravila studiranja za drugi ciklus.pdf", "page": 5})
    assert research.is_relevant(hit, q)
    assert not research.is_relevant(wrong_file, q)


def test_scrub_pii():
    text = "Moj mail je ime.prezime@stu.ibu.edu.ba, tel +387 61 123 456, indeks 20231234."
    out = research.scrub_pii(text)
    assert "@" not in out and "387" not in out and "20231234" not in out
    assert "[EMAIL]" in out and "[PHONE]" in out


def test_sus_scoring():
    assert sus_score([5, 1] * 5) == 100.0
    assert sus_score([1, 5] * 5) == 0.0
    assert sus_score([3] * 10) == 50.0


def test_questionnaire_validation():
    form = {f"sus{i}": "3" for i in range(1, 11)} | {"satisfaction": "4", "trust": "2", "would_use": "yes", "comment": " ok "}
    # v1 research items are required
    _, errors = parse_answers(form)
    assert len(errors) == 4 and any("ciklusu" in e for e in errors)
    form |= {"study_cycle": "master", "ss_frequency": "never", "ss_wait": "unknown", "preferred_lang": "en"}
    answers, errors = parse_answers(form)
    assert not errors and answers["sus_score"] == 50.0 and answers["comment"] == "ok"
    assert (answers["trust"], answers["study_cycle"], answers["preferred_lang"], answers["would_use"]) == (2, "master", "en", "yes")
    _, errors = parse_answers(form | {"would_use": None})
    assert errors
    _, errors = parse_answers({"sus1": "9"})
    assert errors


def test_scenario_tasks_cover_eval_set():
    import json
    qs = json.loads((CHATBOT / "data" / "eval_questions.json").read_text(encoding="utf-8"))["questions"]
    tasks = json.loads((WEB.parent / "data" / "scenario_tasks.json").read_text(encoding="utf-8"))["tasks"]
    assert {q["id"] for q in qs} == set(tasks)
    # Tasks must not simply repeat the evaluation question
    for q in qs:
        assert tasks[q["id"]].strip().lower() != q["question_bs"].strip().lower(), q["id"]



def test_auto_config_id_follows_knowledge_base():
    from webapp1.chat_service import resolve_config_id
    v = {"rag_type": "naive", "alpha": 0.5, "model_key": "groq", "query_correction": True, "kb_version": "544029772aec"}
    assert resolve_config_id("auto", v) == "naive-a050-groq-fc-kb544029"
    assert resolve_config_id("auto", v | {"kb_version": "abcdef123456"}) == "naive-a050-groq-fc-kbabcdef"
    assert resolve_config_id("auto", v | {"rag_type": "parent", "alpha": 0.25, "query_correction": False}) == \
        "parent-a025-groq-nofc-kb544029"
    assert resolve_config_id("my-fixed-id", v) == "my-fixed-id"
