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

from rapidfuzz import process, fuzz

from settings import setting
from text_utils import fold_diacritics, stem

# Minimalna dužina riječi za fuzzy matching (kratke riječi se ne mijenjaju)
MIN_WORD_LEN = 4
# Minimalni score sličnosti (0-100) za Levenshtein poređenje
SIMILARITY_THRESHOLD = 82
# Minimalni score za sorted-char poređenje (hvata scrambled riječi)
SORTED_CHAR_THRESHOLD = 85
# legacy       = rad
# conservative = bez permutacijskog scorera ("zakasnim" → "snimaka"), zamjena ne smije biti kraća
#                od riječi ("moram" → "mora", "košta" → "kosa") i ne dira riječ čija osnova (BM25
#                stemmer) postoji u vokabularu. Tipfeleri su uglavnom ispuštena slova/dijakritici.
CORRECTION_MODE = setting("QUERY_CORRECTION_MODE", "conservative", paper="legacy")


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
        import chromadb

        # Samo čitanje teksta — embedding model nije potreban
        client = chromadb.PersistentClient(path=chroma_path)
        raw = client.get_collection(collection_name).get(include=["documents"])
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
        self._vocab_set: set[str] = set()
        self._vocab_normalized: list[str] = []
        self._vocab_sorted: list[str] = []
        self._normalized_index: dict[str, int] = {}
        self._sorted_index: dict[str, int] = {}
        self._vocab_stems: set[str] = set()

    def _ensure_vocab(self):
        if not self._vocab:
            raw_vocab = build_vocabulary(self.chroma_path, self.collection_name)
            self._vocab = sorted(raw_vocab)
            # Normalizirana verzija za poređenje (bez dijakritika, lowercase)
            self._vocab_normalized = [_strip_diacritics(w) for w in self._vocab]
            # Sortirana slova po riječi (hvata permutovana slova) — računa se jednom
            self._vocab_sorted = ["".join(sorted(w)) for w in self._vocab_normalized]
            self._vocab_set = set(self._vocab)
            # Prvo pojavljivanje (isto kao list.index u ranijoj verziji)
            for i, w in enumerate(self._vocab_normalized):
                self._normalized_index.setdefault(w, i)
            for i, w in enumerate(self._vocab_sorted):
                self._sorted_index.setdefault(w, i)
            self._vocab_stems = {stem(fold_diacritics(w)) for w in self._vocab}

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
            if token.lower() in self._vocab_set:
                result_tokens.append(token)
                continue

            # Drugi oblik riječi iz vokabulara (ista osnova) — nije tipfeler
            if CORRECTION_MODE == "conservative" and stem(fold_diacritics(token.lower())) in self._vocab_stems:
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
            if not match and CORRECTION_MODE == "legacy":
                token_sorted = "".join(sorted(token_normalized))
                sorted_match = process.extractOne(
                    token_sorted,
                    self._vocab_sorted,
                    scorer=fuzz.ratio,
                    score_cutoff=SORTED_CHAR_THRESHOLD,
                )
                if sorted_match:
                    # Pronađi originalni indeks
                    idx = self._sorted_index[sorted_match[0]]
                    match = (self._vocab_normalized[idx], sorted_match[1], idx)

            if match and CORRECTION_MODE == "conservative" and len(match[0]) < len(token_normalized):
                match = None  # skraćivanje → vjerovatno ispravan drugi oblik, ne tipfeler
            if match:
                matched_idx = self._normalized_index[match[0]]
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
