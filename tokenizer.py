"""
tokenizer.py — Modul za brojanje tokena za Groq (Llama) i Gemini modele.

Koristi:
  - tiktoken (cl100k_base) za aproksimaciju Gemini tokena
  - transformers AutoTokenizer (Llama 3 tokenizer) za Groq Llama tokene

Napomena: ovo su LOKALNE procjene. Za tezu su mjerodavni brojevi tokena koje
vraća sam API (usage_metadata) — rag_engine.py ih koristi kad su dostupni, a
ove funkcije služe samo kao rezerva.
"""

from __future__ import annotations

import threading
from typing import Optional

import tiktoken


# ── Groq / Llama tokenizer (lijeni load) ─────────────────────────────────────

_llama_tokenizer = None
_llama_lock = threading.Lock()

# meta-llama/* repozitoriji su zaključani (gated) i bez HF tokena se ne mogu
# preuzeti. NousResearch mirror sadrži identičan Llama 3 tokenizer (128k vokabular),
# koji koristi i Llama 3.3 70B.
LLAMA_HF_MODEL = "NousResearch/Meta-Llama-3-8B"


def _get_llama_tokenizer():
    """Lijenо učitava Llama tokenizer iz transformers."""
    global _llama_tokenizer
    if _llama_tokenizer is None:
        with _llama_lock:
            if _llama_tokenizer is None:
                try:
                    from transformers import AutoTokenizer
                    _llama_tokenizer = AutoTokenizer.from_pretrained(
                        LLAMA_HF_MODEL, use_fast=True
                    )
                except Exception as e:
                    # Fallback: koristi tiktoken ako transformers model nije dostupan
                    print(
                        f"[tokenizer] UPOZORENJE: Llama tokenizer nije učitan ({e}). "
                        "Groq tokeni se procjenjuju preko tiktoken cl100k_base."
                    )
                    _llama_tokenizer = "tiktoken_fallback"
    return _llama_tokenizer


# ── Gemini tokenizer (tiktoken aproksimacija) ─────────────────────────────────

_tiktoken_enc = None
_tiktoken_lock = threading.Lock()


def _get_tiktoken():
    global _tiktoken_enc
    if _tiktoken_enc is None:
        with _tiktoken_lock:
            if _tiktoken_enc is None:
                _tiktoken_enc = tiktoken.get_encoding("cl100k_base")
    return _tiktoken_enc


# ── Javni API ─────────────────────────────────────────────────────────────────

def count_tokens_gemini(text: str) -> int:
    """Broji tokene za Gemini model (tiktoken cl100k_base aproksimacija)."""
    enc = _get_tiktoken()
    return len(enc.encode(text))


def count_tokens_groq(text: str) -> int:
    """Broji tokene za Groq Llama model."""
    tok = _get_llama_tokenizer()
    if tok == "tiktoken_fallback":
        # Fallback na tiktoken ako Llama tokenizer nije dostupan
        return count_tokens_gemini(text)
    tokens = tok.encode(text, add_special_tokens=False)
    return len(tokens)


def count_tokens(text: str, model: str) -> int:
    """
    Dispatch funkcija — bira tokenizer prema modelu.

    Args:
        text:  Tekst za tokenizaciju
        model: 'groq' ili 'gemini'
    """
    if model.lower() == "groq":
        return count_tokens_groq(text)
    return count_tokens_gemini(text)


def llama_tokenizer_available() -> bool:
    """True ako se Groq tokeni broje pravim Llama tokenizerom (ne tiktoken fallbackom)."""
    return _get_llama_tokenizer() != "tiktoken_fallback"


def estimate_tokens_per_second(token_count: int, latency_seconds: float) -> float:
    """Računa brzinu generisanja tokena."""
    if latency_seconds <= 0:
        return 0.0
    return round(token_count / latency_seconds, 2)
