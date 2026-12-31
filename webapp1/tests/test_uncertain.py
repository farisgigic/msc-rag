"""Second-pass 'uncertain answer' logic (labelled estimate when the strict prompt refuses)."""

from types import SimpleNamespace

from webapp1.chat_service import (NO_RELATED_INFO, UNCERTAIN_NOTE, ChatOutcome, add_related_docs,
                                 apply_uncertain_response, resolve_config_id, split_sources_line)

REFUSAL = "Nažalost, nemam tu informaciju u bazi. Molim kontaktirajte studentsku službu."


def refused_outcome():
    return ChatOutcome(
        answer=REFUSAL, sources=[],
        fields={"answer": REFUSAL, "refused": True, "initial_refused": True, "uncertain": False, "latency_s": 1.0},
        retrievals=[{"rank": 1, "doc_key": "Pravila studiranja za drugi ciklus.pdf#p7", "source": "x", "score": 0.6,
                     "is_relevant": None}])


def response(text, tin=900, tout=60):
    return SimpleNamespace(content=text, usage_metadata={"input_tokens": tin, "output_tokens": tout})


def test_estimate_replaces_refusal_and_is_labelled():
    o = refused_outcome()
    apply_uncertain_response(o, response("Procjena: za drugi ciklus rok je 15 dana (Pravila, drugi ciklus)."), 0.8)
    assert o.fields["uncertain"] is True and o.fields["refused"] is False and o.fields["initial_refused"] is True
    assert o.fields["initial_answer"] == REFUSAL and o.fields["answer"].startswith("Procjena")
    assert o.answer.startswith(UNCERTAIN_NOTE)
    assert o.sources == ["Pravila studiranja za drugi ciklus, str. 8"]
    assert o.fields["extra_prompt_tokens"] == 900 and o.fields["extra_completion_tokens"] == 60
    assert o.fields["latency_s"] == 1.8


def test_no_related_information_keeps_refusal():
    for text in (NO_RELATED_INFO, f"  {NO_RELATED_INFO}.", "", REFUSAL):
        o = refused_outcome()
        apply_uncertain_response(o, response(text), 0.5)
        assert o.fields["uncertain"] is False and o.fields["refused"] is True and o.answer == REFUSAL
        assert o.fields["extra_time_s"] == 0.5  # the second call is still recorded


def test_thinking_model_list_content():
    o = refused_outcome()
    parts = [{"type": "thinking", "text": "hidden"}, {"type": "text", "text": "Procjena iz konteksta."}]
    apply_uncertain_response(o, response(parts), 0.3)
    assert o.fields["answer"] == "Procjena iz konteksta."


def test_config_id_marks_uncertain_mode():
    v = {"rag_type": "naive", "alpha": 0.5, "model_key": "gemini", "query_correction": True, "kb_version": "81d17a000000"}
    assert resolve_config_id("auto", v) == "naive-a050-gemini-fc-kb81d17a"
    assert resolve_config_id("auto", v | {"uncertain_answers": True}) == "naive-a050-gemini-fc-unc-kb81d17a"
    assert resolve_config_id("auto", v | {"uncertain_answers": True, "top_k": 5}, 12) == "naive-a050-gemini-fc-unc12-kb81d17a"
    assert resolve_config_id("auto", v | {"uncertain_answers": True, "top_k": 5}, 5) == "naive-a050-gemini-fc-unc-kb81d17a"
    assert resolve_config_id("auto", v | {"top_k": 5}, 12) == "naive-a050-gemini-fc-kb81d17a"


WIDE = [{"rank": 1, "doc_key": "Pravila studiranja za drugi ciklus.pdf#p7", "score": 0.6},
        {"rank": 2, "doc_key": "Pravila studiranja za drugi ciklus.pdf#p9", "score": 0.55},
        {"rank": 3, "doc_key": "Pravilnik o stipendijama.pdf#p2", "score": 0.5},
        {"rank": 4, "doc_key": "Pravilnik o biblioteci.pdf#p0", "score": 0.45},
        {"rank": 5, "doc_key": "Kalendar.pdf#p1", "score": 0.4}]


def test_split_sources_line():
    assert split_sources_line("Procjena.\nIZVORI: 2, 7") == ("Procjena.", [2, 7])
    assert split_sources_line("Procjena.\n\n**IZVORI:** 3") == ("Procjena.", [3])
    assert split_sources_line("Procjena.\nizvori: 1;4.") == ("Procjena.", [1, 4])
    assert split_sources_line("Procjena bez izvora.") == ("Procjena bez izvora.", [])


def test_estimate_lists_only_cited_chunks_of_the_wide_list():
    o = refused_outcome()
    o.fields["extra_retrievals"] = WIDE
    apply_uncertain_response(o, response("Procjena iz pravilnika.\nIZVORI: 3"), 0.5)
    assert o.fields["answer"] == "Procjena iz pravilnika." and "IZVORI" not in o.answer
    assert o.sources == ["Pravilnik o stipendijama, str. 3"]


def test_estimate_without_valid_citation_lists_everything_read():
    o = refused_outcome()
    o.fields["extra_retrievals"] = WIDE[:2]
    apply_uncertain_response(o, response("Procjena.\nIZVORI: 9"), 0.5)
    assert o.sources == ["Pravila studiranja za drugi ciklus, str. 10", "Pravila studiranja za drugi ciklus, str. 8"]


def test_related_docs_one_page_per_document():
    o = refused_outcome()
    o.fields["extra_retrievals"] = WIDE
    add_related_docs(o, 3)
    assert o.related == ["Pravila studiranja za drugi ciklus, str. 8", "Pravilnik o stipendijama, str. 3",
                         "Pravilnik o biblioteci, str. 1"]
    assert o.fields["related_docs"] == o.related
    assert o.sources == []  # a refusal never lists sources


def test_related_docs_falls_back_to_main_list_and_can_be_off():
    o = refused_outcome()
    add_related_docs(o, 3)
    assert o.related == ["Pravila studiranja za drugi ciklus, str. 8"]
    o = refused_outcome()
    add_related_docs(o, 0)
    assert o.related == [] and "related_docs" not in o.fields


def test_config_id_marks_conservative_correction():
    v = {"rag_type": "naive", "alpha": 0.5, "model_key": "gemini", "query_correction": True, "top_k": 5,
         "uncertain_answers": True, "kb_version": "5665a9000000"}
    assert resolve_config_id("auto", v, 12) == "naive-a050-gemini-fc-unc12-kb5665a9"
    assert resolve_config_id("auto", v, 12, "conservative") == "naive-a050-gemini-fcc-unc12-kb5665a9"
    assert resolve_config_id("auto", v | {"query_correction": False}, 12, "conservative") == \
        "naive-a050-gemini-nofc-unc12-kb5665a9"


def test_config_id_marks_stemming_and_translation():
    v = {"rag_type": "naive", "alpha": 0.5, "model_key": "gemini", "query_correction": True, "top_k": 5,
         "uncertain_answers": True, "kb_version": "5665a9000000"}
    base = "naive-a050-gemini-fcc-unc12"
    assert resolve_config_id("auto", v, 12, "conservative") == f"{base}-kb5665a9"
    assert resolve_config_id("auto", v, 12, "conservative", "stemmed") == f"{base}-stem-kb5665a9"
    assert resolve_config_id("auto", v, 12, "conservative", "whitespace", True) == f"{base}-tr-kb5665a9"
    assert resolve_config_id("auto", v, 12, "conservative", "stemmed", True) == f"{base}-stem-tr-kb5665a9"


def test_config_id_names_the_pipeline():
    v = {"rag_type": "naive", "alpha": 0.5, "model_key": "gemini", "query_correction": True, "top_k": 5,
         "uncertain_answers": True, "kb_version": "5665a9ffffff"}
    base = "naive-a050-gemini-fcc-unc12-stem"
    cur = {"profile": "current", "embedding": "BAAI/bge-m3", "reranker": "bge-v2-m3"}
    assert resolve_config_id("auto", v, 12, "conservative", "stemmed", False, cur) == f"{base}-bgem3-rr-kb5665a9"
    assert resolve_config_id("auto", v, 12, "conservative", "stemmed", False, cur | {"reranker": "none"}) == \
        f"{base}-bgem3-kb5665a9"
    assert resolve_config_id("auto", v, 12, "conservative", "stemmed", False,
                             cur | {"reranker": "none", "glossary": "abc123"}) == f"{base}-bgem3-gl-kb5665a9"
    # the paper's profile keeps its earlier ids
    assert resolve_config_id("auto", v, 12, "conservative", "stemmed", False, {"profile": "paper"}) == \
        f"{base}-kb5665a9"
