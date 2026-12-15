"""
Build searchable summaries of the curricula's semester course tables.

The curricula PDFs list courses in tables ("Semester I / CODE / COURSE NAME / T / P / ECTS"). The hybrid
retriever rarely ranks such tables highly for natural questions ("first semester", "prvi semestar"), so
this script copies each semester table into a short HTML document written in plain sentences, with the
semester named in English and Bosnian. Nothing is added that is not in the table; every document states
its source PDF and page. ingest.py indexes the files from chatbot/data/faq_html/.

Run from the project root:  chatbot/venv/bin/python webapp1/tools/curriculum_summaries.py [--dry-run]
"""

import argparse
import html
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PDF_DIR = ROOT / "chatbot" / "data" / "pravilnici"
OUT_DIR = ROOT / "chatbot" / "data" / "faq_html"
PREFIX = "Kurikulum - "

ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12}
EN_ORD = {1: "First", 2: "Second", 3: "Third", 4: "Fourth", 5: "Fifth", 6: "Sixth", 7: "Seventh", 8: "Eighth",
          9: "Ninth", 10: "Tenth", 11: "Eleventh", 12: "Twelfth"}
BS_ORD = {1: "prvi", 2: "drugi", 3: "treći", 4: "četvrti", 5: "peti", 6: "šesti", 7: "sedmi", 8: "osmi",
          9: "deveti", 10: "deseti", 11: "jedanaesti", 12: "dvanaesti"}
BS_LOC = {1: "prvom", 2: "drugom", 3: "trećem", 4: "četvrtom", 5: "petom", 6: "šestom", 7: "sedmom", 8: "osmom",
          9: "devetom", 10: "desetom", 11: "jedanaestom", 12: "dvanaestom"}
YEAR_BS = {1: "prva", 2: "druga", 3: "treća", 4: "četvrta", 5: "peta", 6: "šesta"}
YEAR_EN = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth"}

# "Semester I", "Semester I / Prvi semestar", "Semester / V", "Semester / S.E. V" (study-track tables)
SEM_RE = re.compile(r"^\s*Semester\s*(?:/\s*(?P<track>[A-Z][A-Za-z]*\.(?:[A-Za-z]+\.)*|[A-Z]{2,5})?\s*)?"
                    r"(?P<num>[IVX]+|\d{1,2})\b\s*(?:/.*)?$")
# master curricula: "1. Semester – Core Courses", grouped under "2.1 60 ECTS Program / 4+1 Study System (Project)"
SEM2_RE = re.compile(r"^\s*(?P<num>\d{1,2})\.\s*Semester\b\s*(?:[–-]\s*(?P<desc>.+?))?\s*$", re.I)
VARIANT_RE = re.compile(r"^\s*\d+\.\d+\.?\s+(?P<v>\d+\s*ECTS\s+Program.*?)\s*$", re.I)
TRACK_RE = re.compile(r"^\s*Study Track\s+\d+\s*:\s*(?P<name>.+?)\s*\((?P<abbr>[^)]+)\)")
CODE_RE = re.compile(r"^\s*(?P<code>[A-ZČĆŠĐŽ]{2,6}\s?\d{2,4}[A-Z]?\*?|X{2,3}\s?x{2,3})\s{2,}(?P<rest>.+)$")
NUMS_RE = re.compile(r"^(?P<name>.*?)\s+(?P<t>\d+)\s+(?P<p>\d+)\s+(?P<ects>\d+)\s*$")
TOTAL_RE = re.compile(r"Total(?:\s+ECTS)?\s+(?:\d+\s+\d+\s+)?(\d+)\s*$", re.I)
STOP_RE = re.compile(r"^\s*(List of|Elective courses|Course description|\d+\.\d*\s+[A-Z])", re.I)
SKIP_RE = re.compile(r"^\s*(CODE|ŠIFRA|COURSE NAME|/|\d+\.\d+\.?\s+Courses Distribution)", re.I)


SUSPICIOUS_RE = re.compile(r"(\b\d+\s+\d+\s+\d+\b)|([A-Z]{2,6}\s?\d{3}\*?\s)|(^\s*$)")


def suspicious(course: dict) -> bool:
    """A wrapped-line mix-up leaves numbers or a second course code inside the name."""
    return bool(SUSPICIOUS_RE.search(course["name"] + " ")) or len(course["name"]) > 140


def _finish(row: dict | None, rows: list) -> None:
    if row:
        row["name"] = " ".join(row["name"].split())
        rows.append(row)


def parse(pdf: Path) -> list[dict]:
    """Return [{number, page, total, courses:[{code,name,t,p,ects}]}] from the PDF's semester tables."""
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True).stdout
    semesters, current, row, tracks, variant = [], None, None, {}, None
    for page_no, page in enumerate(text.split("\f")):
        for line in page.splitlines():
            t = TRACK_RE.match(line)
            if t:
                tracks[t.group("abbr").strip()] = t.group("name").strip()
            v = VARIANT_RE.match(line)
            if v:
                variant = " ".join(v.group("v").split())
            m2 = SEM2_RE.match(line)
            if m2:
                if current is not None:
                    _finish(row, current["courses"])
                row = None
                current = {"number": int(m2.group("num")), "track": variant, "page": page_no, "total": None,
                           "courses": []}
                semesters.append(current)
                continue
            m = SEM_RE.match(line)
            if m:
                if current is not None:
                    _finish(row, current["courses"])
                row = None
                tok = m.group("num").upper()
                abbr = m.group("track")
                if abbr and set(abbr) <= set("IVX"):  # "Semester / VII" read as track "VI" + number "I"
                    tok, abbr = abbr + tok, None
                track = tracks.get(abbr, abbr) if abbr else None
                current = {"number": ROMAN.get(tok) or int(tok), "track": track, "page": page_no, "total": None,
                           "courses": []}
                semesters.append(current)
                continue
            if current is None or not line.strip() or SKIP_RE.match(line):
                continue
            tot = TOTAL_RE.search(line)
            if tot or STOP_RE.match(line):
                _finish(row, current["courses"])
                current["total"] = int(tot.group(1)) if tot else None
                current, row = None, None
                continue
            c = CODE_RE.match(line)
            if c:
                _finish(row, current["courses"])
                row = {"code": " ".join(c.group("code").split()), "name": c.group("rest"), "t": "", "p": "", "ects": ""}
            elif row is not None and not row["ects"]:
                row["name"] += " " + line.strip()   # wrapped course name
            else:
                continue
            n = NUMS_RE.match(row["name"].strip())
            if n:
                row.update(name=n.group("name"), t=n.group("t"), p=n.group("p"), ects=n.group("ects"))
    if current is not None:
        _finish(row, current["courses"])
    seen, out = set(), []
    for s in semesters:  # first complete table per semester number; ignore runaway tables
        key = (s["number"], s["track"])
        if any(suspicious(c) for c in s["courses"]):
            s["skipped"] = True
        if s["courses"] and key not in seen and len(s["courses"]) <= 15 and not s.get("skipped"):
            seen.add(key)
            out.append(s)
    return out


def program_of(pdf: Path) -> tuple[str, str]:
    """'Kurikulum - Information Technology (prvi ciklus).pdf' → ('Information Technology', 'prvi ciklus')."""
    stem = unicodedata.normalize("NFC", pdf.stem)[len(PREFIX):]
    m = re.match(r"(.+?)\s*\((.+)\)$", stem)
    return (m.group(1), m.group(2)) if m else (stem, "")


def level_words(cycle: str) -> tuple[str, str]:
    if "drugi" in cycle:
        return "master (second cycle)", "master studij (drugi ciklus)"
    if "integris" in cycle:
        return "integrated study", "integrisani studij"
    return "bachelor (first cycle)", "bachelor studij (prvi ciklus)"


def render(pdf: Path, sem: dict) -> str:
    """One short chunk (< 800 characters) with the course list.

    The lexical retriever splits on whitespace only, so key words are kept free of attached punctuation
    ("semester 1 year 1", not "(semester 1,") and named in English and Bosnian.
    """
    program, cycle = program_of(pdf)
    lvl_en, lvl_bs = level_words(cycle)
    lvl_en, lvl_bs = lvl_en.split(" (")[0], lvl_bs.split(" (")[0]
    n = sem["number"]
    year = (n + 1) // 2
    track = sem.get("track") or ""
    head_en = f"{program} {lvl_en} {track} {EN_ORD[n].lower()} semester courses semester {n} year {year}"
    head_bs = f"{program} {track} predmeti u {BS_LOC[n]} semestru {BS_ORD[n]} semestar {YEAR_BS.get(year, year)} godina"
    courses = " ; ".join(f"{c['name']} {c['code']}{' ' + c['ects'] + ' ECTS' if c['ects'] else ''}" for c in sem["courses"])
    total = sem["total"] or sum(int(c["ects"]) for c in sem["courses"] if c["ects"])
    text = (f"{' '.join(head_en.split())} . {' '.join(head_bs.split())} . Courses predmeti : {courses} . "
            f"Total {total} ECTS . Source : {unicodedata.normalize('NFC', pdf.name)} page {sem['page'] + 1}")
    return (f"<!doctype html><html><head><meta charset=\"utf-8\"><title></title></head>"
            f"<body><p>{html.escape(text)}</p></body></html>\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--dry-run", action="store_true", help="only report what would be written")
    args = ap.parse_args()
    pdfs = sorted(p for p in PDF_DIR.glob("*.pdf") if unicodedata.normalize("NFC", p.name).startswith(PREFIX))
    if not args.dry_run:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        for old in OUT_DIR.glob("Kurikulum - *.html"):  # regenerate cleanly
            old.unlink()
    total_docs = 0
    for pdf in pdfs:
        sems = parse(pdf)
        if args.dry_run:
            text_rows = [c for s in sems for c in s["courses"]]
            assert not any(suspicious(c) for c in text_rows)
        counts = ", ".join(f"S{s['number']}{'/' + s['track'][:12] if s['track'] else ''}:{len(s['courses'])}" for s in sems)
        print(f"{len(sems):2} semestara | {unicodedata.normalize('NFC', pdf.stem)[len(PREFIX):]:55} | {counts}")
        for s in sems:
            total_docs += 1
            if not args.dry_run:
                program, cycle = program_of(pdf)
                track = f" - smjer {s['track']}" if s["track"] else ""
                name = f"Kurikulum - {program} ({cycle}) - semestar {s['number']}{track}.html".replace("/", "-")
                (OUT_DIR / name).write_text(render(pdf, s), encoding="utf-8")
    if not args.dry_run:
        lengths = [len(re.sub(r"<[^>]+>", "", f.read_text(encoding="utf-8"))) for f in OUT_DIR.glob("Kurikulum - *.html")]
        print(f"dužina teksta: max {max(lengths)}, iznad 800 znakova: {sum(1 for x in lengths if x > 800)}")
    print(f"\n{total_docs} sažetaka semestara {'(dry run)' if args.dry_run else f'zapisano u {OUT_DIR}'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
