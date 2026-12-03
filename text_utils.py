"""
text_utils.py — Tokenizacija za BM25 (ista funkcija u ingest.py i rag_engine.py).

Režimi (BM25_TOKENIZER):
  whitespace — text.lower().split()  (ponašanje iz rada)
  normalized — NFKC, lowercase, bez interpunkcije, bez dijakritika (š→s, č/ć→c, ž→z, đ→dj)
  stemmed    — normalized + stop-riječi (bs, en) + lagani sufiksni stemmer za bosanski
"""

import re
import unicodedata

TOKENIZERS = ("whitespace", "normalized", "stemmed")

_WORD_RE = re.compile(r"[a-z0-9]+")

STOPWORDS = {
    # bosanski (bez dijakritika, jer se poredi nakon normalizacije)
    "a", "ako", "ali", "bi", "bih", "bio", "biti", "da", "do", "dok", "ga", "gdje", "i", "ih", "ili",
    "iz", "ja", "je", "jesu", "joj", "ju", "k", "kad", "kada", "kako", "kao", "ko", "koja", "koje",
    "koji", "kojih", "kojim", "kojima", "koju", "kroz", "li", "me", "mi", "mogu", "moze", "na", "nad",
    "nakon", "ne", "nego", "ni", "nije", "o", "od", "ova", "ove", "ovi", "ovo", "pa", "po", "pod",
    "pri", "s", "sa", "se", "si", "sta", "sto", "su", "sve", "svi", "ta", "te", "ti", "to", "u", "uz",
    "vi", "za", "ce", "cu", "sam", "smo", "ste", "taj", "tog", "toga", "tom", "tome",
    # engleski
    "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for", "from", "how", "i", "if",
    "in", "is", "it", "my", "of", "on", "or", "the", "to", "what", "when", "where", "which", "who",
    "with", "there", "this", "that", "will", "should", "have", "has",
}

# Padežni, pridjevski i glagolski nastavci (bez dijakritika), najduži prvi.
_SUFFIXES = sorted({
    "ovima", "evima", "anja", "enja", "anje", "enje", "anju", "enju", "anjem", "enjem",
    "ijem", "ijih", "ijim", "skog", "skom", "skim", "skih", "ska", "ske", "ski", "sku",
    "oga", "ome", "omu", "ega", "emu", "ama", "ima", "ova", "ove", "ovi", "ata", "uje", "ujem",
    "ost", "osti", "og", "om", "em", "ih", "im", "oj", "ov", "ev", "a", "e", "i", "o", "u",
}, key=len, reverse=True)
_MIN_STEM = 3


def fold_diacritics(text: str) -> str:
    text = text.replace("đ", "dj").replace("Đ", "Dj")
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def stem(word: str) -> str:
    """Odsijeca najduži nastavak tako da ostane bar _MIN_STEM znakova; brojevi se ne diraju."""
    if word.isdigit() or len(word) <= _MIN_STEM + 1:
        return word
    for suf in _SUFFIXES:
        if word.endswith(suf) and len(word) - len(suf) >= _MIN_STEM:
            return word[: -len(suf)]
    return word


def tokenize(text: str, mode: str = "whitespace") -> list[str]:
    if mode == "whitespace":
        return text.lower().split()
    if mode not in TOKENIZERS:
        raise ValueError(f"Nepoznat BM25_TOKENIZER: {mode} (dozvoljeno: {', '.join(TOKENIZERS)})")
    norm = fold_diacritics(unicodedata.normalize("NFKC", text).lower())
    # spoji riječi prelomljene crticom na kraju reda (PDF)
    norm = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", norm)
    tokens = _WORD_RE.findall(norm)
    if mode == "normalized":
        return tokens
    return [stem(t) for t in tokens if t not in STOPWORDS]


# ── Detekcija jezika upita (bs / en) ─────────────────────────────────────────

_EN_MARKERS = {
    "the", "is", "are", "what", "how", "do", "does", "can", "my", "for", "of", "to", "in", "an",
    "when", "where", "which", "there", "should", "will", "if", "need", "have", "get", "much", "many",
    "long", "who", "be", "am", "with", "after", "before", "allowed",
}
_BS_MARKERS = {
    "je", "li", "se", "da", "koliko", "kako", "sta", "koji", "koja", "koje", "na", "za", "od", "mogu",
    "moram", "ako", "ima", "kada", "gdje", "nakon", "prije", "treba", "kod", "su", "sam", "mi",
}


def detect_language(text: str) -> str:
    """Gruba detekcija jezika upita po funkcijskim riječima; dijakritici → bs. Neodlučno → bs."""
    if re.search(r"[čćšžđČĆŠŽĐ]", text):
        return "bs"
    words = _WORD_RE.findall(fold_diacritics(text.lower()))
    en = sum(w in _EN_MARKERS for w in words)
    bs = sum(w in _BS_MARKERS for w in words)
    return "en" if en > bs else "bs"
