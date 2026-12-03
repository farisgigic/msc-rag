"""
logger.py — Logovanje interakcija chatbota u JSON format + CSV za tezu

Svaka interakcija se loguje u:
  - Dnevni JSONL fajl: logs/YYYY-MM-DD.jsonl
  - Agregatni dnevni summary: logs/summaries/YYYY-MM-DD_summary.json
  - thesis_data.csv (via ThesisLogger) za naučnu evaluaciju
"""

import json
import os
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from rag_engine import RAGResult
from thesis_logger import ThesisLogger

LOG_PATH = os.getenv("LOG_PATH", "./logs")


class InteractionLogger:
    """Loguje chatbot interakcije u strukturirani JSON format i CSV za tezu."""

    def __init__(self, log_path: str = LOG_PATH):
        self.log_path = Path(log_path)
        self.log_path.mkdir(parents=True, exist_ok=True)
        (self.log_path / "summaries").mkdir(exist_ok=True)
        self.thesis_logger = ThesisLogger()

    def _daily_log_file(self) -> Path:
        today = date.today().isoformat()
        return self.log_path / f"{today}.jsonl"

    def log(
        self,
        question: str,
        result: RAGResult,
        session_id: str,
        user_rating: Optional[int] = None,
        user_feedback: Optional[str] = None,
        resolved: Optional[bool] = None,
        user_group: str = "",
        escalated: bool = False,
    ) -> str:
        """
        Loguje jednu interakciju. Vraća interaction_id.
        Automatski bilježi i u thesis_data.csv.
        """
        interaction_id = str(uuid.uuid4())
        timestamp = datetime.utcnow().isoformat() + "Z"

        if resolved is None:
            resolved = not result.fallback_used

        entry = {
            "interaction_id": interaction_id,
            "session_id": session_id,
            "timestamp": timestamp,
            "question": question,
            "response": result.answer,
            "response_time_seconds": result.response_time,
            "resolved": resolved,
            "user_rating": user_rating,
            "user_feedback_text": user_feedback,
            "escalated_to_human": escalated,
            "user_group": user_group,
            "rag_metadata": {
                "retrieved_chunks": result.retrieved_chunks,
                "top_similarity_score": result.top_similarity_score,
                "fallback_used": result.fallback_used,
                "source_documents": result.source_documents,
                "rag_type": result.rag_type,
                "alpha": result.alpha,
            },
            "llm_metadata": {
                "model_name": result.model_name,
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.completion_tokens,
                "total_tokens": result.prompt_tokens + result.completion_tokens,
                "tokens_per_second": result.tokens_per_second,
            },
        }

        with open(self._daily_log_file(), "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

        # Bilježi i u thesis CSV
        self.thesis_logger.log(question=question, result=result)

        return interaction_id

    def load_today(self) -> list[dict]:
        log_file = self._daily_log_file()
        if not log_file.exists():
            return []
        entries = []
        with open(log_file, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    entries.append(json.loads(line))
        return entries

    def load_all(self) -> list[dict]:
        all_entries = []
        for jsonl_file in sorted(self.log_path.glob("*.jsonl")):
            with open(jsonl_file, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        all_entries.append(json.loads(line))
        return all_entries

    def daily_summary(self) -> dict:
        entries = self.load_today()
        if not entries:
            return {}

        ratings = [e["user_rating"] for e in entries if e.get("user_rating")]
        response_times = [e["response_time_seconds"] for e in entries]

        category_counts: dict[str, int] = {}
        for e in entries:
            for doc in e.get("rag_metadata", {}).get("source_documents", []):
                cat = doc.get("category", "ostalo")
                category_counts[cat] = category_counts.get(cat, 0) + 1

        resolved_count = sum(1 for e in entries if e.get("resolved"))
        fallback_count = sum(
            1 for e in entries if e.get("rag_metadata", {}).get("fallback_used")
        )

        summary = {
            "date": date.today().isoformat(),
            "total_interactions": len(entries),
            "avg_response_time_seconds": round(
                sum(response_times) / len(response_times), 3
            ),
            "resolved_rate": round(resolved_count / len(entries), 3),
            "avg_user_rating": (
                round(sum(ratings) / len(ratings), 2) if ratings else None
            ),
            "fallback_rate": round(fallback_count / len(entries), 3),
            "escalation_rate": round(
                sum(1 for e in entries if e.get("escalated_to_human")) / len(entries),
                3,
            ),
            "top_categories": sorted(
                [{"category": k, "count": v} for k, v in category_counts.items()],
                key=lambda x: x["count"],
                reverse=True,
            )[:5],
        }

        summary_path = (
            self.log_path / "summaries" / f"{date.today().isoformat()}_summary.json"
        )
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)

        return summary
