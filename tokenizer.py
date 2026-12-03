"""
tokenizer.py — Lokalna procjena broja tokena za Groq (gpt-oss) i Gemini modele.

Koristi tiktoken:
  - o200k_base   za Groq openai/gpt-oss-120b (isti tokenizer, bez harmony
                 specijalnih tokena)
  - cl100k_base  kao aproksimaciju za Gemini (Gemini tokenizer nije javan)

Napomena: ovo su LOKALNE procjene. Za tezu su mjerodavni brojevi tokena koje
vraća sam API (usage_metadata) — rag_engine.py ih koristi kad su dostupni, a
ove funkcije služe samo kao rezerva.
"""

from __future__ import annotations

import threading

import tiktoken

_ENCODINGS = {"groq": "o200k_base", "gemini": "cl100k_base"}
_cache: dict[str, tiktoken.Encoding] = {}
_lock = threading.Lock()


def _get_encoding(model: str) -> tiktoken.Encoding:
    name = _ENCODINGS.get(model.lower(), "cl100k_base")
    if name not in _cache:
        with _lock:
            if name not in _cache:
                _cache[name] = tiktoken.get_encoding(name)
    return _cache[name]


# ── Javni API ─────────────────────────────────────────────────────────────────

def count_tokens(text: str, model: str) -> int:
    """
    Broji tokene teksta za dati model.

    Args:
        text:  Tekst za tokenizaciju
        model: 'groq' ili 'gemini'
    """
    return len(_get_encoding(model).encode(text))


def estimate_tokens_per_second(token_count: int, latency_seconds: float) -> float:
    """Računa brzinu generisanja tokena."""
    if latency_seconds <= 0:
        return 0.0
    return round(token_count / latency_seconds, 2)
