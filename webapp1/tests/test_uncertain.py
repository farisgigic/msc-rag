"""Second-pass 'uncertain answer' logic (labelled estimate when the strict prompt refuses)."""

from types import SimpleNamespace

from webapp1.chat_service import (NO_RELATED_INFO, UNCERTAIN_NOTE, ChatOutcome, apply_uncertain_response,
                                 resolve_config_id)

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
