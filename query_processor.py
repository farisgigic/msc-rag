"""
query_processor.py — Fuzzy korekcija upita prije RAG retrieval-a

Kako radi:
  1. Pri prvom pozivu učitava sve dokumente iz ChromaDB i gradi vokabular
     ključnih riječi (jedinstven skup tokena duljine >= 4 znaka)
  2. Za svaku riječ u korisničkom upitu provjerava sličnost s vokabularom
  3. Ako je sličnost >= threshold (default 82%), zamjenjuje pogrešno napisanu
     riječ ispravnom
  4. Vraća korigiran upit koji ide u retrieval

Primjeri:
  "skolarnia"   → "školarina"
  "erazmuss"    → "erasmus"
  "priaviti"    → "prijaviti"
  "ispt"        → "ispit"
"""

import re
import unicodedata
from pathlib import Path

from rapidfuzz import process, fuzz

# Minimalna dužina riječi za fuzzy matching (kratke riječi se ne mijenjaju)
MIN_WORD_LEN = 4
# Minimalni score sličnosti (0-100) za Levenshtein poređenje
SIMILARITY_THRESHOLD = 82
# Minimalni score za sorted-char poređenje (hvata scrambled riječi)
SORTED_CHAR_THRESHOLD = 85


def _strip_diacritics(text: str) -> str:
    """Uklanja dijakritike za poređenje (š→s, č→c, ć→c, đ→d, ž→z)."""
    return "".join(
        c for c in unicodedata.normalize("NFD", text)
        if unicodedata.category(c) != "Mn"
    )


def build_vocabulary(chroma_path: str, collection_name: str) -> set[str]:
    """
    Gradi vokabular iz ChromaDB kolekcije.
    Vraća skup jedinstvenih tokena (originalni oblik, ne normaliziran).
    """
    try:
        from langchain_chroma import Chroma
        from langchain_huggingface import HuggingFaceEmbeddings
        import os
        from dotenv import load_dotenv
        load_dotenv()

        embeddings = HuggingFaceEmbeddings(
            model_name=os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )
        vs = Chroma(
            persist_directory=chroma_path,
            collection_name=collection_name,
            embedding_function=embeddings,
        )
        # Dohvati sve dokumente
        raw = vs._collection.get(include=["documents"])
        vocab: set[str] = set()
        for text in raw.get("documents", []):
            tokens = re.findall(r"[a-zA-ZšđčćžŠĐČĆŽ]{%d,}" % MIN_WORD_LEN, text)
            for tok in tokens:
                vocab.add(tok.lower())
        return vocab
    except Exception as e:
        print(f"[QueryProcessor] Greška pri izgradnji vokabulara: {e}")
        return set()


class QueryProcessor:
    """
    Fuzzy korekcija upita na osnovu vokabulara iz baze znanja.

    Inicijalizira se jednom pri pokretanju aplikacije i kešira vokabular.
    """

    def __init__(self, chroma_path: str, collection_name: str = "ibu_naive"):
        self.chroma_path = chroma_path
        self.collection_name = collection_name
        self._vocab: list[str] = []
        self._vocab_normalized: list[str] = []

    def _ensure_vocab(self):
        if not self._vocab:
            raw_vocab = build_vocabulary(self.chroma_path, self.collection_name)
            self._vocab = sorted(raw_vocab)
            # Normalizirana verzija za poređenje (bez dijakritika, lowercase)
            self._vocab_normalized = [_strip_diacritics(w) for w in self._vocab]

    def correct(self, query: str) -> tuple[str, list[tuple[str, str]]]:
        """
        Korigira tipfelerske greške u upitu.

        Returns:
            corrected_query: Korigiran upit
            corrections:     Lista (original, zamjena) za transparentnost
        """
        self._ensure_vocab()
        if not self._vocab:
            return query, []

        tokens = re.findall(r"[a-zA-ZšđčćžŠĐČĆŽ]+|[^a-zA-ZšđčćžŠĐČĆŽ]+", query)
        corrections: list[tuple[str, str]] = []
        result_tokens = []

        for token in tokens:
            # Preskoči kratke riječi, brojeve i interpunkciju
            if len(token) < MIN_WORD_LEN or not token[0].isalpha():
                result_tokens.append(token)
                continue

            token_normalized = _strip_diacritics(token.lower())

            # Provjeri je li već u vokabularu (tačno podudaranje)
            if token.lower() in self._vocab:
                result_tokens.append(token)
                continue

            # Scorer 1: Levenshtein ratio (standardne greške)
            match = process.extractOne(
                token_normalized,
                self._vocab_normalized,
                scorer=fuzz.ratio,
                score_cutoff=SIMILARITY_THRESHOLD,
            )

            # Scorer 2: Sorted-char ratio (scrambled/permuted slova)
            # "rpjiavm" → sort → "aijmprv", "prijavim" → sort → "aiijmprv"
            if not match:
                token_sorted = "".join(sorted(token_normalized))
                vocab_sorted = ["".join(sorted(w)) for w in self._vocab_normalized]
                sorted_match = process.extractOne(
                    token_sorted,
                    vocab_sorted,
                    scorer=fuzz.ratio,
                    score_cutoff=SORTED_CHAR_THRESHOLD,
                )
                if sorted_match:
                    # Pronađi originalni indeks
                    idx = vocab_sorted.index(sorted_match[0])
                    match = (self._vocab_normalized[idx], sorted_match[1], idx)

            if match:
                matched_idx = self._vocab_normalized.index(match[0])
                replacement = self._vocab[matched_idx]
                if replacement.lower() != token.lower():
                    corrections.append((token, replacement))
                    # Čuvaj originalni case (veliko slovo na početku)
                    if token[0].isupper():
                        replacement = replacement.capitalize()
                    result_tokens.append(replacement)
                else:
                    result_tokens.append(token)
            else:
                result_tokens.append(token)

        corrected = "".join(result_tokens)
        return corrected, corrections
