"""
Automatska provjera ključnih činjenica (pomoćna ocjena; validira se prema ljudskim ocjenama).
Odgovor = 'refused' ako sadrži standardnu poruku odbijanja; 'correct' ako je svaka ključna fraza
(ili njena varijanta: broj ili riječ iz zagrade, npr. "2 (dva) radna dana" → "2 radna dana" / "dva radna dana")
prisutna u odgovoru uz fuzzy podudaranje (RapidFuzz partial_ratio ≥ 85); inače 'not_correct'.
Ne prepoznaje pogrešne dodatne tvrdnje, pa precjenjuje tačnost djelimično tačnih odgovora.
"""
import re
import unicodedata
from rapidfuzz import fuzz

REFUSAL_RE = r"nemam relevantnu informacij|nemam (tu|ovu|te|tih|takv)\w* informacij|nemam podatk|do not have (that|this|the|such) information"


def _norm(s):
    s = unicodedata.normalize("NFKC", s).replace("*", "").lower()
    s = re.sub(r"(\d)\.\s", r"\1 ", s)          # "1. oktobra" → "1 oktobra"
    return " ".join(s.replace("%", " %").split())


def _variants(phrase):
    m = re.match(r"^(.*?)(\S+) \(([^)]+)\)(.*)$", phrase)
    if not m:
        return [phrase]
    pre, a, b, post = m.groups()
    return [f"{pre}{a}{post}", f"{pre}{b}{post}"]


def auto_grade(answer, keyphrases, threshold=85):
    if re.search(REFUSAL_RE, answer, re.I):
        return "refused"
    a = _norm(answer)
    ok = all(max(fuzz.partial_ratio(_norm(v), a) for v in _variants(p)) >= threshold for p in keyphrases)
    return "correct" if ok else "not_correct"
