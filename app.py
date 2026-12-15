"""
app.py — Gradio GUI za IBU RAG Chatbot (Master Teza verzija)

Pokreni:
    python app.py

Research Panel omogućava:
  - Odabir LLM modela (Groq / Gemini — imena modela iz .env-a)
  - Odabir RAG strategije (Naive / Parent Document)
  - Hybrid Alpha slider (BM25 ↔ Vector Search)
  - Prikaz tokenizacije i brzine po odgovoru
"""

import os
import re
import uuid
from pathlib import Path

import gradio as gr
from dotenv import load_dotenv

from logger import InteractionLogger
from rag_engine import GEMINI_MODEL, GROQ_MODEL, REFUSAL_RE, RAGEngine

load_dotenv()

# ── Inicijalizacija ───────────────────────────────────────────────────────────

SESSION_ID = str(uuid.uuid4())
logger = InteractionLogger()

# Globalni engine — mijenja se dinamički prema Research Panel odabiru
_current_engine: RAGEngine | None = None


def get_engine(model: str, rag_type: str, alpha: float) -> RAGEngine:
    """Vraća (ili kreira) RAGEngine prema trenutnim Research Panel postavkama."""
    global _current_engine
    model_key = "groq" if model.startswith("Groq") else "gemini"
    rag_key = "naive" if rag_type == "Naive RAG" else "parent"

    if (
        _current_engine is None
        or _current_engine.model != model_key
        or _current_engine.rag_type != rag_key
        or _current_engine.alpha != alpha
    ):
        _current_engine = RAGEngine(model=model_key, rag_type=rag_key, alpha=alpha)

    return _current_engine


CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_db")
if not Path(CHROMA_PATH).exists():
    print(
        "\n[UPOZORENJE] ChromaDB baza nije pronađena!\n"
        "Prvo pokrenite: python ingest.py\n"
    )


# ── Chatbot funkcija ──────────────────────────────────────────────────────────

def respond(
    message: str,
    history: list,
    model_choice: str,
    rag_choice: str,
    alpha: float,
) -> tuple:
    """Obrađuje korisničku poruku i vraća odgovor + token info."""
    if not message.strip():
        return "", history, ""

    engine = get_engine(model_choice, rag_choice, alpha)
    # Historija za follow-up pitanja (QUERY_REWRITE): bez izvora i meta-reda dodanih ispod odgovora
    convo = [
        {"role": m["role"], "content": re.split(r"\n\n\*\*Izvori:\*\*|\n\n---\n", str(m["content"]))[0]}
        for m in history[-4:] if isinstance(m, dict) and m.get("role") in ("user", "assistant")
    ]
    result = engine.query(message, history=convo)

    # Izvori: numerisani kao citati [n] u odgovoru (prompt v2)
    source_list = ""
    refused = result.fallback_used or re.search(REFUSAL_RE, result.answer, re.I)
    if result.source_documents and not refused:
        source_list = "\n\n**Izvori:**\n" + "\n".join(
            f"[{i}] {d.get('label') or d['source']}" for i, d in enumerate(result.source_documents, 1)
        )
    meta = (
        f"\n\n---\n"
        f"*Chunks: {result.retrieved_chunks} | "
        f"Score: {result.top_similarity_score:.2f} | "
        f"Trajanje: {result.response_time:.2f}s*"
    )
    rewrite_note = f"\n\n🔁 *Pitanje u kontekstu: {result.rewritten_query}*" if result.rewritten_query else ""
    correction_note = ""
    if result.query_corrections:
        pairs = ", ".join(f"*{o}* → **{c}**" for o, c in result.query_corrections)
        correction_note = f"\n\n🔤 *Automatska korekcija upita: {pairs}*"
    display_answer = result.answer + source_list + meta + correction_note + rewrite_note

    # Token info za Research Panel
    token_info = (
        f"**Input tokens:** {result.prompt_tokens}  |  "
        f"**Output tokens:** {result.completion_tokens}  |  "
        f"**Brzina:** {result.tokens_per_second} tok/s  |  "
        f"**Latency:** {result.response_time:.2f}s"
    )

    logger.log(
        question=message,
        result=result,
        session_id=SESSION_ID,
    )

    history.append({"role": "user", "content": message})
    history.append({"role": "assistant", "content": display_answer})
    return "", history, token_info


def rate_last(rating: int, history: list) -> str:
    entries = logger.load_today()
    if entries:
        import json
        last = entries[-1]
        last["user_rating"] = rating
        log_file = logger._daily_log_file()
        with open(log_file, "w", encoding="utf-8") as f:
            for entry in entries[:-1]:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            f.write(json.dumps(last, ensure_ascii=False) + "\n")
    return f"Hvala! Ocjena {rating}/5 je sačuvana."


def get_summary() -> str:
    summary = logger.daily_summary()
    if not summary:
        return "Nema podataka za danas."
    lines = [
        f"**Dnevni summary — {summary['date']}**",
        f"- Ukupno interakcija: {summary['total_interactions']}",
        f"- Prosj. vrijeme odgovora: {summary['avg_response_time_seconds']}s",
        f"- Resolution rate: {summary['resolved_rate']*100:.1f}%",
        f"- Fallback rate: {summary['fallback_rate']*100:.1f}%",
        f"- Prosj. ocjena: {summary.get('avg_user_rating') or 'N/A'}",
        "",
        "**Top kategorije:**",
    ]
    for cat in summary.get("top_categories", []):
        lines.append(f"  - {cat['category']}: {cat['count']} upita")
    return "\n".join(lines)


def get_thesis_stats() -> str:
    stats = logger.thesis_logger.stats_summary()
    if not stats:
        return "Još nema podataka u thesis_data.csv."
    return (
        f"**Thesis Data Stats ({stats['total_queries']} upita)**\n\n"
        f"- Avg latency: {stats['avg_latency']}s\n"
        f"- Avg input tokens: {stats['avg_input_tokens']}\n"
        f"- Avg output tokens: {stats['avg_output_tokens']}\n"
        f"- Avg tok/s: {stats['avg_tokens_per_second']}"
    )


# ── Gradio sučelje ────────────────────────────────────────────────────────────

DESCRIPTION = """
## IBU AI Chatbot Asistent — Master Teza
**Evaluacija i optimizacija RAG arhitekture** | Hybrid Search · Groq vs Gemini · Naive vs Parent-Document
"""

with gr.Blocks(title="IBU Chatbot — Master Teza") as demo:
    gr.Markdown(DESCRIPTION)

    with gr.Row():

        # ── Research Panel (lijevo) ───────────────────────────────────────
        with gr.Column(scale=1, min_width=260):
            gr.Markdown("### Research Panel")

            model_choice = gr.Radio(
                choices=[f"Groq · {GROQ_MODEL}", f"Gemini · {GEMINI_MODEL}"],
                value=f"Groq · {GROQ_MODEL}",
                label="LLM Model",
                info="Modeli se mijenjaju u .env (GROQ_MODEL, GEMINI_MODEL)",
            )
            rag_choice = gr.Radio(
                choices=["Naive RAG", "Parent Document"],
                value="Naive RAG",
                label="RAG Strategija",
                info="Naive = direktni chunkovi | Parent = mali child → veliki parent",
            )
            alpha_slider = gr.Slider(
                minimum=0.0,
                maximum=1.0,
                step=0.05,
                value=0.5,
                label="Hybrid Alpha (BM25 ↔ Vector)",
                info="0.0 = čisti BM25 | 1.0 = čisti vektorski | 0.5 = hibrid",
            )

            gr.Markdown("---")
            token_display = gr.Markdown(
                value="*Tokenizacija će biti prikazana nakon upita.*",
                label="Tokenizacija",
            )

            gr.Markdown("---")
            summary_btn = gr.Button("Dnevne statistike")
            thesis_btn = gr.Button("Thesis CSV stats")
            summary_output = gr.Markdown()

        # ── Chat sučelje (desno) ──────────────────────────────────────────
        with gr.Column(scale=3):
            chatbot_ui = gr.Chatbot(
                label="Razgovor",
                height=520,
            )
            with gr.Row():
                msg_input = gr.Textbox(
                    placeholder="Upiši pitanje (npr. Kako prijaviti ispit?)...",
                    label="Tvoje pitanje",
                    scale=5,
                    lines=2,
                )
                send_btn = gr.Button("Pošalji", variant="primary", scale=1)

            with gr.Row():
                gr.Markdown("**Ocijeni odgovor:**")
                rating_slider = gr.Slider(1, 5, step=1, label="Ocjena (1–5)", value=3)
                rate_btn = gr.Button("Ocijeni", scale=1)
                rating_status = gr.Textbox(
                    label="Status ocjene", interactive=False, scale=2
                )

    gr.Examples(
        examples=[
            "Kako prijaviti ispit?",
            "Kolika je školarina na IBU?",
            "Kako aplicirati za Erasmus program?",
            "Zaboravio/la sam lozinku za eStudent, šta da radim?",
            "Koji su rokovi za plaćanje školarine?",
            "Kako prijaviti završni rad?",
            "Kakav je sistem ocjenjivanja na IBU?",
        ],
        inputs=msg_input,
        label="Primjeri pitanja",
    )

    # ── Event handlers ────────────────────────────────────────────────────
    send_btn.click(
        respond,
        inputs=[msg_input, chatbot_ui, model_choice, rag_choice, alpha_slider],
        outputs=[msg_input, chatbot_ui, token_display],
    )
    msg_input.submit(
        respond,
        inputs=[msg_input, chatbot_ui, model_choice, rag_choice, alpha_slider],
        outputs=[msg_input, chatbot_ui, token_display],
    )
    rate_btn.click(
        rate_last,
        inputs=[rating_slider, chatbot_ui],
        outputs=[rating_status],
    )
    summary_btn.click(get_summary, outputs=[summary_output])
    thesis_btn.click(get_thesis_stats, outputs=[summary_output])


if __name__ == "__main__":
    import threading

    # Učitaj modele u pozadini dok se UI pokreće (default postavke Research Panela)
    threading.Thread(
        target=lambda: get_engine(f"Groq · {GROQ_MODEL}", "Naive RAG", 0.5).warmup(), daemon=True
    ).start()
    demo.launch(
        server_name="127.0.0.1",
        server_port=7860,
        share=False,
        show_error=True,
        theme=gr.themes.Soft(),
    )
