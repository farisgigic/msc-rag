"""
chunking.py — Strukturni chunking za CHUNKING=structural (ingest.py).

Za razliku od CHUNKING=fixed (rad: 800/2000/400 znakova po PDF stranici):
  1. Čišćenje PDF teksta: broj stranice na početku stranice, zaglavlja/podnožja koja se
     ponavljaju na ≥ 50 % stranica, stranice sadržaja (TOC), riječi prelomljene crticom,
     lažni razmaci unutar riječi koje PyPDF ubacuje ("ocje njivanja" → "ocjenjivanja",
     samo kad je spojeni oblik čest u korpusu, a bar jedan dio nije stvarna riječ).
  2. Pravilnici se cijepaju po članovima ("Član N" / "Article N"); član nikad ne prelazi
     granicu chunka osim ako je duži od NAIVE_MAX (tada po stavovima, uz isto zaglavlje).
     Dokumenti bez članova (vodiči, kurikulumi) cijepaju se rekurzivno na nivou cijelog
     dokumenta (ne po stranici).
  3. Svaki chunk počinje kontekstualnim zaglavljem, npr.
     "[Pravila studiranja za drugi ciklus › Član 21 (Trajanje studija)]".
  4. Metapodaci: doc_title, doc_type, cycle, program, article, article_title, section,
     page (početna, 0-based kao PyPDF), page_end, lang, chunk_id (stabilan hash).
  5. Deduplikacija identičnih chunkova unutar istog fajla. Između fajlova se NE radi:
     isti tekst u pravilima 1. i 2. ciklusa važi za različite studente (zaglavlje ih razlikuje).
"""

import hashlib
import os
import re
import unicodedata
from collections import Counter
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from text_utils import detect_language

NAIVE_MAX = 1200          # najveći naive chunk (bez zaglavlja)
PARENT_MAX = 3000         # najveći parent (cijeli član, ako stane)
CHILD_SIZE, CHILD_OVERLAP = 400, 50

_SEPARATORS = ["\n(", "\n\n", "\n", ". ", " ", ""]
NAIVE_SPLITTER = RecursiveCharacterTextSplitter(chunk_size=NAIVE_MAX, chunk_overlap=150, separators=_SEPARATORS)
PARENT_SPLITTER = RecursiveCharacterTextSplitter(chunk_size=2000, chunk_overlap=200, separators=_SEPARATORS)
CHILD_SPLITTER = RecursiveCharacterTextSplitter(chunk_size=CHILD_SIZE, chunk_overlap=CHILD_OVERLAP,
                                                separators=_SEPARATORS)

_ARTICLE_RE = re.compile(r"^[ \t]*(?:Član|Članak|ČLAN|Clan|Article|ARTICLE)[ \t]*(\d+)[a-z]?[ \t]*\.?[ \t]*(.*)$",
                         re.MULTILINE)
# PDF_CLEANUP=v1 (default, indeks kb_v2) | v2 (indeks kb_v3: sekcije sa zagradama, TOC bez tabela
# predmeta, spajanje rastavljenih riječi preko bigrama). v2 je izmjeren kao lošiji na EN pitanjima
# (step9_kbv3_full: en MRR −0,027, CI [−0,060, −0,001]) pa NIJE podrazumijevan — vidi optimization_log.md.
PDF_CLEANUP = os.getenv("PDF_CLEANUP", "v1")
if PDF_CLEANUP == "v2":
    _SECTION_RE = re.compile(r"^[ \t]*([IVXL]{1,5})\.?[ \t]+([A-ZČĆŠŽĐ][A-ZČĆŠŽĐ ,\-–()]{3,})[ \t]*$", re.MULTILINE)
    # Red sadržaja: tekst pa broj stranice ("1.8. Internships 5"); red tabele predmeta završava
    # s više brojeva ("IBU 502 Master's thesis 0 0 30") i ne smije se računati kao sadržaj
    _TOC_LINE_RE = re.compile(r"\S.*[A-Za-zČĆŠŽĐčćšžđ)\.][ \t.]*\s\d{1,3}\s*$")
else:
    _SECTION_RE = re.compile(r"^[ \t]*([IVXL]{1,5})\.?[ \t]+([A-ZČĆŠŽĐ][A-ZČĆŠŽĐ ,\-–]{3,})[ \t]*$", re.MULTILINE)
    _TOC_LINE_RE = re.compile(r"\S.*\s\d{1,3}\s*$")
_WORD_RE = re.compile(r"[A-Za-zČĆŠŽĐčćšžđ]+")
PAGE_BREAK = "\x0c"  # granica stranice u spojenom tekstu dokumenta


# ── Pomoćne funkcije ──────────────────────────────────────────────────────────

def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def doc_info(filename: str) -> dict:
    """Metapodaci iz naziva fajla (naziv, tip, ciklus, program)."""
    stem = _nfc(Path(filename).stem)
    low = stem.lower()
    cycle = next((c for c in ("prvi", "drugi", "treći", "integrisani") if c in low), "")
    program = ""
    m = re.match(r"Kurikulum - (.+?) \(", stem)
    if m:
        program = m.group(1)
    if low.startswith("kurikulum"):
        doc_type = "kurikulum"
    elif "vodic" in low or "vodič" in low:
        doc_type = "vodic"
    elif "pravil" in low or "rulebook" in low:
        doc_type = "pravilnik"
    else:
        doc_type = "politika"
    title = re.sub(r"\s+", " ", re.sub(r"_IBU$|_[0-9a-f]{8,}$|^\d+\s+", "", stem)).strip()
    return {"doc_title": title, "doc_type": doc_type, "cycle": cycle, "program": program}


def _is_toc_page(text: str) -> bool:
    """Stranica sadržaja: ≥ 50 % redova (ili ≥ 8 redova) završava brojem stranice."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    hits = sum(bool(_TOC_LINE_RE.match(ln)) for ln in lines)
    if PDF_CLEANUP != "v2":
        return len(lines) >= 5 and hits / len(lines) >= 0.5
    return len(lines) >= 5 and (hits / len(lines) >= 0.5 or hits >= 8)


def _line_key(line: str) -> str:
    return re.sub(r"\d+", "#", " ".join(line.split())).lower()


def clean_pages(pages: list[str], labels: list[str]) -> list[str]:
    """Uklanja broj stranice, ponovljena zaglavlja/podnožja i stranice sadržaja."""
    cleaned = []
    for n, (text, label) in enumerate(zip(pages, labels), 1):
        lines = text.splitlines()
        i = next((j for j, ln in enumerate(lines) if ln.strip()), None)
        if i is not None:
            # Odštampani broj stranice na početku stranice (label ili ±2 od rednog broja)
            m = re.match(r"(\d{1,3})(?:\s+|$)", lines[i].strip())
            if m and (m.group(1) == label or abs(int(m.group(1)) - n) <= 2):
                rest = lines[i].strip()[m.end():]
                if rest:
                    lines[i] = rest
                else:
                    del lines[i]
        cleaned.append(lines)
    if len(cleaned) >= 4:
        # Zaglavlja/podnožja: samo prva/zadnja 3 neprazna reda stranice, nikad zaglavlje člana
        def edges(lines):
            idx = [j for j, ln in enumerate(lines) if ln.strip()]
            return set(idx[:3] + idx[-3:])
        counts = Counter(k for lines in cleaned for k in {_line_key(lines[j]) for j in edges(lines)})
        repeated = {k for k, c in counts.items()
                    if c >= 0.5 * len(cleaned) and len(k) > 3 and not _ARTICLE_RE.match(k)}
        cleaned = [[ln for j, ln in enumerate(lines) if not (j in edges(lines) and _line_key(ln) in repeated)]
                   for lines in cleaned]
    out = []
    for lines in cleaned:
        text = "\n".join(lines)
        out.append("" if _is_toc_page(text) else text)
    return out


def fix_text(text: str, freq: Counter, bigrams: Counter | None = None) -> str:
    """
    Spaja riječi prelomljene crticom i lažne razmake unutar riječi (prema frekvenciji u korpusu).

    "a b" → "ab" ako je "ab" česta riječ (≥ 3) i:
      - bar jedan dio nije stvarna riječ (frekvencija ≤ 1), ili
      - par "a b" se u korpusu javlja bar 3× rjeđe od "ab", a nisu oba dijela česte
        višeslovne riječi ("na stavu" ≠ "nastavu", "je dan" ≠ "jedan").
    """
    bigrams = bigrams or Counter()
    text = re.sub(r"(\w)-[ \t]*\n[ \t]*(\w)", r"\1\2", text)
    text = re.sub(r"\b([A-Za-z]) -(\w)", r"\1-\2", text)  # "e -mail" → "e-mail"

    def join(m: re.Match) -> str:
        a, b = m.group(1), m.group(2)
        joined = (a + b).lower()
        fa, fb = freq[a.lower()], freq[b.lower()]
        if freq[joined] >= 3 and min(fa, fb) <= 1:
            return a + b
        if PDF_CLEANUP != "v2":
            return m.group(0)
        both_common_words = fa >= 20 and fb >= 20 and len(a) > 1 and len(b) > 1
        if freq[joined] >= 3 and not both_common_words and bigrams[(a.lower(), b.lower())] * 3 <= freq[joined]:
            return a + b
        return m.group(0)

    # Dva prolaza: "ocje nji vanja" → "ocjenji vanja" → "ocjenjivanja"
    for _ in range(2):
        text = re.sub(r"([A-Za-zČĆŠŽĐčćšžđ]+) ([A-Za-zČĆŠŽĐčćšžđ]+)", join, text)
    return text


def chunk_id(filename: str, kind: str, idx: int, text: str) -> str:
    raw = f"{_nfc(filename)}|{kind}|{idx}|{text}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


# ── Učitavanje i segmentacija ─────────────────────────────────────────────────

def _read_pdf(path: Path) -> tuple[list[str], list[str]]:
    reader = PdfReader(str(path))
    pages = [(p.extract_text() or "") for p in reader.pages]
    labels = []
    for i in range(len(pages)):
        try:
            labels.append(str(reader.page_labels[i]))
        except Exception:
            labels.append(str(i + 1))
    return pages, labels


def _segments(text: str) -> list[dict]:
    """Dijeli tekst dokumenta na članove (ako ih ima) uz praćenje sekcije."""
    sections = [(m.start(), f"{m.group(1)}. {m.group(2).strip().title()}") for m in _SECTION_RE.finditer(text)]
    heads, last = [], 0
    for m in _ARTICLE_RE.finditer(text):
        num, tail = int(m.group(1)), m.group(2).strip()
        if tail and not tail.startswith("("):
            continue  # vjerovatno referenca u tekstu ("Član 12. ovog Pravilnika ...")
        if last < num <= last + 3 or (num == 1 and not heads):
            heads.append((m.start(), num, tail.strip("() ")))
            last = num
    if len(heads) < 3:
        return [{"start": 0, "text": text, "article": "", "article_title": "", "section": ""}]

    segs = []
    if text[: heads[0][0]].strip():
        segs.append({"start": 0, "text": text[: heads[0][0]], "article": "", "article_title": "", "section": ""})
    for i, (pos, num, title) in enumerate(heads):
        end = heads[i + 1][0] if i + 1 < len(heads) else len(text)
        body = text[pos:end]
        if not title:  # naslov u sljedećem redu: "(Organizacija studijske godine)"
            m = re.match(r"[^\n]*\n\s*\(([^)\n]{3,120})\)", body)
            title = m.group(1).strip() if m else ""
        section = next((s for p, s in reversed(sections) if p < pos), "")
        segs.append({"start": pos, "text": body, "article": str(num), "article_title": title, "section": section})
    return segs


def _header(info: dict, seg: dict, lang: str) -> str:
    parts = [info["doc_title"]]
    if seg.get("section"):
        parts.append(seg["section"])
    if seg.get("article"):
        label = "Article" if lang == "en" else "Član"
        parts.append(f"{label} {seg['article']}" + (f" ({seg['article_title']})" if seg.get("article_title") else ""))
    return "[" + " › ".join(parts) + "]"


# ── Glavna funkcija ───────────────────────────────────────────────────────────

def build_structural(pdf_dir: str, html_dir: str | None = None):
    """Vraća (naive_chunks, parent_docs, child_chunks) za CHUNKING=structural."""
    docs = []  # (path, info, text) — stranice razdvojene znakom PAGE_BREAK
    for pdf in sorted(Path(pdf_dir).glob("*.pdf")):
        pages, labels = _read_pdf(pdf)
        pages = clean_pages(pages, labels)
        docs.append((pdf, {**doc_info(pdf.name), "type": "pdf"}, PAGE_BREAK.join(pages)))
        print(f"  Učitano {len(pages)} stranica iz {pdf.name}")

    # Frekvencije riječi u cijelom korpusu (za spajanje lažno rastavljenih riječi)
    freq = Counter(w.lower() for _, _, t in docs for w in _WORD_RE.findall(t))
    bigrams = Counter((a.lower(), b.lower()) for _, _, t in docs
                      for a, b in re.findall(r"([A-Za-zČĆŠŽĐčćšžđ]+) (?=([A-Za-zČĆŠŽĐčćšžđ]+))", t))
    docs = [(p, i, fix_text(t, freq, bigrams)) for p, i, t in docs]

    if html_dir and Path(html_dir).exists():
        from langchain_community.document_loaders import BSHTMLLoader
        for html in sorted(Path(html_dir).glob("*.html")):
            text = BSHTMLLoader(str(html), open_encoding="utf-8").load()[0].page_content.strip()
            info = {**doc_info(html.name), "type": "html", "doc_type": "kurikulum"}
            docs.append((html, info, text))

    naive, parents, children = [], [], []
    for path, info, text in docs:
        filename = _nfc(path.name)
        base_md = {"source": f"data/{path.parent.name}/{filename}", "filename": filename, **info}
        seen: set[str] = set()
        for seg in _segments(text):
            body = seg["text"].replace(PAGE_BREAK, "\n").strip()
            if len(body) < 30:
                continue
            lang = detect_language(body[:2000])
            header = _header(info, seg, lang)
            md = {**base_md, "article": seg["article"], "article_title": seg["article_title"],
                  "section": seg["section"], "lang": lang}
            md = {k: v for k, v in md.items() if v not in (None, "")}
            raw, cursor = seg["text"], [0]

            def pages_of(piece: str) -> dict:
                """Stranica početka/kraja dijela (0-based kao PyPDF) — prelazi stranice prije njega."""
                if info["type"] != "pdf":
                    return {}
                flat = raw.replace(PAGE_BREAK, "\n")
                at = flat.find(piece[:60], cursor[0])
                if at < 0:
                    at = cursor[0]
                cursor[0] = at
                start = text.count(PAGE_BREAK, 0, seg["start"] + at)
                end = text.count(PAGE_BREAK, 0, seg["start"] + at + len(piece))
                return {"page": start, "page_end": end}

            # Naive: cijeli član ako stane, inače po stavovima
            pieces = [body] if len(body) <= NAIVE_MAX else NAIVE_SPLITTER.split_text(body)
            for piece in pieces:
                key = " ".join(piece.split())
                if key in seen:
                    continue
                seen.add(key)
                content = f"{header}\n{piece}"
                cid = chunk_id(filename, "naive", len(naive), content)
                naive.append(Document(page_content=content, metadata={**md, **pages_of(piece), "chunk_id": cid}, id=cid))

            # Parent = član (ili dio dugog člana); child = 400 znakova unutar parenta
            cursor[0] = 0
            for ppiece in ([body] if len(body) <= PARENT_MAX else PARENT_SPLITTER.split_text(body)):
                pid = chunk_id(filename, "parent", len(parents), ppiece)
                pmd = {**md, **pages_of(ppiece)}
                parents.append({"id": pid, "content": f"{header}\n{ppiece}", "metadata": {**pmd, "chunk_id": pid}})
                for cpiece in CHILD_SPLITTER.split_text(ppiece):
                    content = f"{header}\n{cpiece}"
                    cid = chunk_id(filename, "child", len(children), content)
                    children.append(Document(page_content=content,
                                             metadata={**pmd, "chunk_id": cid, "parent_id": pid}, id=cid))
    return naive, parents, children
