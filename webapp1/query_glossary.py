"""
Student wording → the terms the rulebooks use, added to the search query only (the LLM still sees the
student's question).

Example: "Kako se ponavlja midterm" searches as "Kako se ponavlja midterm (parcijalni ispit)". Without it,
"midterm" matches only the English curricula's assessment tables (2,206 chunks) and the rule in
"Pravila studiranja" ("parcijalni ispit") is never retrieved.

Every target term was checked to occur in the non-curriculum documents of webapp1/kb. Targets are written
without diacritics so that text_utils.detect_language() does not turn an English question into a Bosnian one
(the stemmed BM25 tokenizer folds diacritics anyway).
"""

import re
import unicodedata


def fold(text: str) -> str:
    """'Međuispit, završni' → 'Meduispit, zavrsni'."""
    text = text.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


# (pattern on the lowercased, diacritic-free question, rulebook term)
GLOSSARY: list[tuple[str, str]] = [
    (r"\bmid-?term\w*|\bkolokvij\w*|\bmeduispit\w*", "parcijalni ispit"),
    (r"\bfinal(e|a|u|om|ni|nog|nom|na|ne)?\b(?! (grade|ocjen))", "zavrsni ispit"),
    (r"\bmake-?up\b|\bpopravak\w*|\bpopravc\w*", "popravni ispit"),
    (r"\bc?gpa\b", "prosjek ocjena"),
    (r"\bthesis\b|\bteza\b|\btezu\b|\bdiplomsk\w*|\bmaster rad\w*", "zavrsni rad"),
    (r"\bkredit\w*|\bcredits?\b", "ECTS"),
    (r"\bizostan\w*|\babsen\w*|\battendance\b|\bdolaz\w* na (nastav|predavanj)\w*", "prisustvo nastavi"),
    (r"\bprebac\w*|\btransfer\w*", "prelazak"),
    (r"\bzamrz\w*|\bpauzir\w* (studij|godin)\w*|\bfreez\w*", "mirovanje"),
]
_COMPILED = [(re.compile(p), term) for p, term in GLOSSARY]


def expand_query(question: str) -> str:
    """Append the rulebook terms for any student wording found in the question (each term once)."""
    text = fold(question.lower())
    terms = []
    for pattern, term in _COMPILED:
        if pattern.search(text) and term not in text and term not in terms:
            terms.append(term)
    return f"{question} ({', '.join(terms)})" if terms else question
