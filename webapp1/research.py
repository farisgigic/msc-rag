"""
Research helpers shared by the chat service and the exports.

REFUSAL_RE and is_relevant() are copies of chatbot/analyze_experiments.py:REFUSAL_RE and
chatbot/run_experiments.py:is_relevant(), so live data is scored exactly like the paper.
tests/test_research.py checks that the copies stay identical to the originals.
"""

import hashlib
import re
import unicodedata
from pathlib import Path

# ── Copied verbatim (behavior must match the paper's analysis) ──
REFUSAL_RE = (r"nemam (tu|ovu|te|tih|takv)\w* informacij|nemam podatk|"
              r"do not have (that|this|the|such) information")
_REFUSAL = re.compile(REFUSAL_RE, re.IGNORECASE)


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def doc_key(doc) -> str:
    md = doc.metadata
    if md.get("doc_id"):
        return str(md["doc_id"])
    if md.get("filename") or md.get("source"):
        page = md.get("page")
        base = md.get("filename") or md.get("source")
        return f"{base}#p{page}" if page is not None else str(base)
    return str(md.get("parent_id", ""))


def is_relevant(doc, q: dict) -> bool:
    if doc_key(doc) in q.get("relevant_doc_ids", []):
        return True
    files = {unicodedata.normalize("NFC", f) for f in q.get("relevant_files", [])}
    if files and unicodedata.normalize("NFC", doc.metadata.get("filename", "")) not in files:
        return False
    content = _norm(doc.page_content)
    return any(_norm(p) in content for p in q.get("relevant_contains", []))
# ── end of copies ──


def is_refusal(answer: str | None) -> bool:
    return bool(answer) and bool(_REFUSAL.search(answer))


def rank_metrics(relevance: list[bool]) -> dict:
    """Hit@1/3/5 and reciprocal rank from a ranked list of relevance flags."""
    first = next((i + 1 for i, r in enumerate(relevance) if r), None)
    return {
        "hit_at_1": first is not None and first <= 1,
        "hit_at_3": first is not None and first <= 3,
        "hit_at_5": first is not None and first <= 5,
        "reciprocal_rank": (1.0 / first) if first else 0.0,
    }


# ── Student feedback form v2: every answer maps to a research question ──
FEEDBACK_FORM_VERSION = "v2"
FEEDBACK_RESOLVED = ("yes", "partly", "no")                 # support efficiency (first-contact resolution)
FEEDBACK_CORRECT = ("yes", "partly", "no", "dont_know")     # RQ2 correctness; RQ3 split by question_lang
FEEDBACK_ISSUES = (                                         # failure taxonomy
    "wrong_info",      # RQ2: the model stated something false (hallucination)
    "incomplete",      # RQ1/RQ2: part of the answer missing (chunking / context size)
    "off_topic",       # RQ1: retrieval brought the wrong passage
    "false_refusal",   # RQ1/RQ2: refused although the student believes the rule exists
    "unclear",         # RQ2: answer hard to understand
)
FEEDBACK_ALTERNATIVES = ("student_services", "professor", "website_docs", "colleague", "none")  # deflection

_BS_WORDS = {"je", "li", "da", "se", "na", "u", "koliko", "kako", "sta", "koji", "koja", "koje", "kada",
             "gdje", "mogu", "moze", "za", "od", "ili", "ima", "treba", "nakon", "prije", "ispit", "studij"}
_EN_WORDS = {"the", "what", "which", "how", "is", "are", "in", "of", "do", "does", "can", "when", "where",
             "for", "and", "to", "my", "courses", "course", "semester", "there", "many"}


def question_lang(text: str | None) -> str:
    """Heuristic language of a question: bs | en | unknown (for RQ3; check a sample by hand)."""
    if not text:
        return "unknown"
    low = text.lower()
    if re.search(r"[čćšđž]", low):
        return "bs"
    words = re.findall(r"[a-z]+", low)
    bs, en = sum(w in _BS_WORDS for w in words), sum(w in _EN_WORDS for w in words)
    if bs == en:
        return "unknown"
    return "bs" if bs > en else "en"


# ── Personal-data scrubbing for exports (roadmap Section 15.1) ──
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_PHONE = re.compile(r"(?<!\d)(\+?\d[\d\s/().-]{6,}\d)(?!\d)")
_LONG_NUMBER = re.compile(r"\b\d{6,}\b")  # student or ID numbers


def scrub_pii(text: str | None) -> str | None:
    if not text:
        return text
    text = _EMAIL.sub("[EMAIL]", text)
    text = _PHONE.sub("[PHONE]", text)
    return _LONG_NUMBER.sub("[NUMBER]", text)


# ── Version fingerprints recorded with every configuration ──
def short_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def kb_fingerprint(*dirs: str) -> str:
    """Hash of the given index files (names and contents) so pilot data can be tied to one KB build."""
    h = hashlib.sha256()
    for d in dirs:
        root = Path(d)
        if not root.exists():
            h.update(f"missing:{d}".encode())
            continue
        for path in sorted(p for p in root.rglob("*") if p.is_file()):
            h.update(str(path.relative_to(root)).encode())
            h.update(path.read_bytes())
    return h.hexdigest()[:12]
