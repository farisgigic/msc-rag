"""
cli.py — Terminal/CLI verzija IBU chatbota

Koristi se ako ne želiš Gradio sučelje.
Svaka interakcija se loguje u JSON.

Pokretanje:
    python cli.py
    python cli.py --user-group control
"""

import argparse
import re
import uuid

from dotenv import load_dotenv

from logger import InteractionLogger
from rag_engine import REFUSAL_RE, RAGEngine

load_dotenv()


def run_cli(user_group: str = "test_group_b"):
    engine = RAGEngine()
    logger = InteractionLogger()
    session_id = str(uuid.uuid4())

    print("\n" + "=" * 60)
    print("  IBU AI Chatbot Asistent (CLI)")
    print("  Magistarski rad — RAG arhitektura")
    print("  Upiši 'exit' ili 'quit' za kraj")
    print("  Upiši 'stats' za dnevne statistike")
    print("=" * 60 + "\n")

    while True:
        try:
            question = input("Ti: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nDovidienja!")
            break

        if not question:
            continue

        if question.lower() in ("exit", "quit", "kraj"):
            print("Dovidienja!")
            break

        if question.lower() == "stats":
            summary = logger.daily_summary()
            if summary:
                print(f"\n--- Dnevni summary ({summary['date']}) ---")
                print(f"Ukupno interakcija: {summary['total_interactions']}")
                print(f"Prosj. response time: {summary['avg_response_time_seconds']}s")
                print(f"Resolution rate: {summary['resolved_rate']*100:.1f}%")
                print(f"Fallback rate: {summary['fallback_rate']*100:.1f}%")
                if summary.get("avg_user_rating"):
                    print(f"Prosj. ocjena: {summary['avg_user_rating']}/5")
            else:
                print("Nema podataka za danas.")
            print()
            continue

        # RAG query
        print("\nChatbot: ...", end="\r")
        result = engine.query(question)

        print(f"Chatbot: {result.answer}")
        if result.source_documents and not result.fallback_used and not re.search(REFUSAL_RE, result.answer, re.I):
            print("\n  Izvori:")
            for i, d in enumerate(result.source_documents, 1):
                print(f"   [{i}] {d.get('label') or d['source']}")
        print(
            f"\n  [Chunks: {result.retrieved_chunks} | "
            f"Score: {result.top_similarity_score:.2f} | "
            f"Trajanje: {result.response_time:.2f}s | "
            f"Model: {result.model_name}]"
        )

        # Ocjena korisnika
        rating_input = input("  Ocijeni odgovor (1–5, Enter za preskočiti): ").strip()
        rating = int(rating_input) if rating_input.isdigit() and 1 <= int(rating_input) <= 5 else None

        feedback_input = input("  Komentar (Enter za preskočiti): ").strip() or None

        # Loguj
        interaction_id = logger.log(
            question=question,
            result=result,
            session_id=session_id,
            user_rating=rating,
            user_feedback=feedback_input,
            user_group=user_group,
        )
        print(f"  [Logovano: {interaction_id[:8]}...]\n")


def main():
    parser = argparse.ArgumentParser(description="IBU Chatbot CLI")
    parser.add_argument(
        "--user-group",
        default="test_group_b",
        choices=["test_group_a", "test_group_b", "control"],
        help="A/B testna grupa",
    )
    args = parser.parse_args()
    run_cli(user_group=args.user_group)


if __name__ == "__main__":
    main()
