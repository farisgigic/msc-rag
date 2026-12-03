"""
thesis_logger.py — CSV logger za prikupljanje podataka za Master Tezu

Svaki upit se automatski bilježi u thesis_data.csv sa kolonama:
  Timestamp, Question, Model, RAG_Type, Alpha,
  Input_Tokens, Output_Tokens, Latency, Similarity_Score
"""

import csv
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from rag_engine import RAGResult

THESIS_CSV_PATH = os.getenv("THESIS_CSV_PATH", "./thesis_data.csv")

CSV_COLUMNS = [
    "Timestamp",
    "Question",
    "Model",
    "RAG_Type",
    "Alpha",
    "Input_Tokens",
    "Output_Tokens",
    "Latency",
    "Similarity_Score",
    "Tokens_Per_Second",
    "Retrieved_Chunks",
    "Fallback_Used",
]


class ThesisLogger:
    """Bilježi RAG interakcije u CSV fajl za naučnu evaluaciju."""

    def __init__(self, csv_path: str = THESIS_CSV_PATH):
        self.csv_path = Path(csv_path)
        self._ensure_csv()

    def _ensure_csv(self):
        """Kreira CSV fajl s headerom ako ne postoji."""
        if not self.csv_path.exists():
            with open(self.csv_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
                writer.writeheader()

    def log(self, question: str, result: RAGResult) -> None:
        """Dodaje jedan red u thesis_data.csv."""
        row = {
            "Timestamp": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "Question": question,
            "Model": result.model_name,
            "RAG_Type": result.rag_type,
            "Alpha": result.alpha,
            "Input_Tokens": result.prompt_tokens,
            "Output_Tokens": result.completion_tokens,
            "Latency": result.response_time,
            "Similarity_Score": result.top_similarity_score,
            "Tokens_Per_Second": result.tokens_per_second,
            "Retrieved_Chunks": result.retrieved_chunks,
            "Fallback_Used": result.fallback_used,
        }
        with open(self.csv_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
            writer.writerow(row)

    def load(self):
        """Učitava sve zapise iz CSV-a kao listu rječnika."""
        if not self.csv_path.exists():
            return []
        with open(self.csv_path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            return list(reader)

    def stats_summary(self) -> dict:
        """Vraća osnovne agregatne statistike za prikaz u UI-u."""
        rows = self.load()
        if not rows:
            return {}
        total = len(rows)
        try:
            avg_latency = sum(float(r["Latency"]) for r in rows) / total
            avg_input = sum(int(r["Input_Tokens"]) for r in rows) / total
            avg_output = sum(int(r["Output_Tokens"]) for r in rows) / total
            avg_tps = sum(float(r["Tokens_Per_Second"]) for r in rows) / total
        except (ValueError, ZeroDivisionError):
            avg_latency = avg_input = avg_output = avg_tps = 0.0

        return {
            "total_queries": total,
            "avg_latency": round(avg_latency, 3),
            "avg_input_tokens": round(avg_input, 1),
            "avg_output_tokens": round(avg_output, 1),
            "avg_tokens_per_second": round(avg_tps, 2),
        }
