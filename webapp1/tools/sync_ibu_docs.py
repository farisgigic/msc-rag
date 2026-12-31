"""
Sync webapp1's knowledge base with the official document list on ibu.edu.ba.

The page https://www.ibu.edu.ba/laws-and-regulations embeds its full document list (name, category, link)
in the Next.js page data. This script reads that list, downloads the documents you approved, writes a
manifest (official link, SHA-256, date) and rebuilds webapp1/kb/ with chatbot/ingest.py (unchanged).
Only webapp1/kb/ is written; chatbot/ and webapp/ are never touched.

Which documents are used is decided in webapp1/kb/sources.json:
  include  documents that go into the knowledge base
  exclude  documents that stay out (laws, strategies, reports, employee-only rules ...)
  local    files copied from chatbot/data: glob patterns (the curricula are not on the page), or
           {"path": ..., "url": ..., "name": ...} for a document whose official link is not public (Drive asks
           for an IBU login) — the local copy is indexed under the official name and the link is still cited
Documents in neither list are reported as "new" and are NOT added until you decide.

Run from the project root:
  chatbot/venv/bin/python webapp1/tools/sync_ibu_docs.py --init    # first run: include = the documents
                                                                   # already in chatbot/'s KB (matched by hash)
  chatbot/venv/bin/python webapp1/tools/sync_ibu_docs.py --check   # only report what changed online
  chatbot/venv/bin/python webapp1/tools/sync_ibu_docs.py           # download, write manifest, re-index

Re-indexing changes the KB fingerprint and therefore the config_id of new interactions. Do not sync while
a pilot phase is running.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHATBOT_DIR = ROOT / "chatbot"
KB_DIR = ROOT / "webapp1" / "kb"
DATA_DIR = KB_DIR / "data"
PDF_DIR = DATA_DIR / "pravilnici"
HTML_DIR = DATA_DIR / "faq_html"
CACHE_DIR = KB_DIR / "cache"            # every downloaded document, also excluded ones (for --init)
SOURCES = KB_DIR / "sources.json"
MANIFEST = KB_DIR / "manifest.json"
PAGE_URL = "https://www.ibu.edu.ba/laws-and-regulations"
LOCAL_DEFAULT = ["chatbot/data/pravilnici/Kurikulum - *.pdf", "chatbot/data/faq_html/Kurikulum - *.html"]
USER_AGENT = "Mozilla/5.0 (IBU-RAG-research; master thesis sync)"


# ── Reading the official list ──
def fetch(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def parse_documents(page_html: str) -> list[dict]:
    """Document list from the page's __NEXT_DATA__: [{key, name, category, url}]."""
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', page_html, re.S)
    if not m:
        raise ValueError("Stranica nema __NEXT_DATA__ — IBU je možda promijenio web stranicu.")
    docs = json.loads(m.group(1))["props"]["pageProps"]["documents"]
    out = []
    for d in docs:
        a = d.get("attributes") or {}
        url = (a.get("Link") or "").strip()
        if not url:
            continue
        cat = a.get("Category")
        out.append({"key": doc_key(url), "name": " ".join((a.get("Name") or "").split()),
                    "category": ", ".join(cat) if isinstance(cat, list) else (cat or ""), "url": url})
    return out


def doc_key(url: str) -> str:
    """Stable id of a document: the Google Drive/Docs file id, otherwise the URL itself."""
    m = re.search(r"(?:drive|docs)\.google\.com/(?:file|document)/d/([\w-]+)", url)
    return m.group(1) if m else url


def download_url(url: str) -> str:
    """Direct download link (Drive 'view' pages and Google Docs are not the PDF itself)."""
    if m := re.search(r"drive\.google\.com/file/d/([\w-]+)", url):
        return f"https://drive.usercontent.google.com/download?id={m.group(1)}&export=download&confirm=t"
    if m := re.search(r"docs\.google\.com/document/d/([\w-]+)", url):
        return f"https://docs.google.com/document/d/{m.group(1)}/export?format=pdf"
    return url


def safe_filename(name: str, key: str, taken: set[str]) -> str:
    """Official name as file name, so answers cite 'Pravila studiranja za prvi ciklus studija, str. 6'."""
    base = unicodedata.normalize("NFC", re.sub(r'[\\/:*?"<>|\n\r\t]+', " ", name)).strip(" .") or key
    base = " ".join(base.split())[:150]
    fname = f"{base}.pdf"
    if fname in taken:  # the page lists some documents twice under the same name
        fname = f"{base} ({key[:6]}).pdf"
    taken.add(fname)
    return fname


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def download(doc: dict) -> bytes:
    data = fetch(download_url(doc["url"]), timeout=120)
    if not data.startswith(b"%PDF"):
        raise ValueError("nije PDF (link možda zahtijeva prijavu ili je uklonjen)")
    return data


# ── Decisions ──
def load_json(path: Path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def classify(listing: list[dict], sources: dict) -> dict:
    inc = {d["key"] for d in sources.get("include", [])}
    exc = {d["key"] for d in sources.get("exclude", [])}
    online = {d["key"] for d in listing}
    return {
        "include": [d for d in listing if d["key"] in inc],
        "exclude": [d for d in listing if d["key"] in exc],
        "new": [d for d in listing if d["key"] not in inc | exc],
        "missing": [d for d in sources.get("include", []) if d["key"] not in online],
    }


def init_sources(listing: list[dict]) -> dict:
    """include = online documents byte-identical to a PDF already in chatbot/'s KB; everything else excluded."""
    local = {}
    for f in (CHATBOT_DIR / "data" / "pravilnici").glob("*.pdf"):
        if not f.name.startswith("Kurikulum - "):
            local[sha256(f.read_bytes())] = f.name
    include, exclude = [], []
    for d in listing:
        entry = {"key": d["key"], "name": d["name"]}
        try:
            data = cached_download(d)
        except Exception as e:  # noqa: BLE001
            print(f"  ! {d['name']}: {e}")
            exclude.append(entry | {"note": f"preuzimanje nije uspjelo: {e}"})
            continue
        match = local.get(sha256(data))
        (include if match else exclude).append(entry | ({"local_file": match} if match else {}))
        print(f"  {'+' if match else '-'} {d['name']}" + (f"   = {match}" if match else ""))
    unmatched = sorted(set(local.values()) - {e["local_file"] for e in include})
    return {"page": PAGE_URL, "include": include, "exclude": exclude, "local": LOCAL_DEFAULT,
            "_init_note": {"created": now(), "local_pdfs_not_found_online": unmatched}}


def cached_download(doc: dict) -> bytes:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = CACHE_DIR / f"{re.sub(r'[^\w-]', '_', doc['key'])[:80]}.pdf"
    if path.exists():
        return path.read_bytes()
    data = download(doc)
    path.write_bytes(data)
    return data


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ── Sync ──
def sync(listing: list[dict], sources: dict, check_only: bool) -> tuple[dict, bool]:
    groups = classify(listing, sources)
    previous = {d["key"]: d for d in load_json(MANIFEST, {}).get("documents", [])}
    print(f"\nNa stranici: {len(listing)} · u bazi (include): {len(groups['include'])} · "
          f"isključeno: {len(groups['exclude'])} · NOVO (neodlučeno): {len(groups['new'])}")
    for d in groups["new"]:
        print(f"  NOVO  {d['name']}  [{d['category']}]  key={d['key']}")
    for d in groups["missing"]:
        print(f"  NESTALO sa stranice: {d['name']} (ostaje u bazi iz zadnje preuzete verzije, ako postoji)")

    documents, changed, taken = [], False, set()
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    for d in groups["include"]:
        fname = safe_filename(d["name"], d["key"], taken)
        old = previous.get(d["key"])
        try:
            data = download(d) if not check_only else None
        except Exception as e:  # noqa: BLE001
            print(f"  ! {d['name']}: {e} — zadržavam prethodnu verziju")
            if old:
                documents.append(old | {"status": "download_failed"})
            continue
        if check_only:
            continue
        digest = sha256(data)
        status = "new" if not old else ("changed" if old["sha256"] != digest or old["filename"] != fname else "unchanged")
        if status != "unchanged" or not (PDF_DIR / fname).exists():
            (PDF_DIR / fname).write_bytes(data)
            changed = True
        if status != "unchanged":
            print(f"  {status.upper():9} {fname}")
        documents.append({"key": d["key"], "name": d["name"], "category": d["category"], "url": d["url"],
                          "filename": fname, "sha256": digest, "bytes": len(data), "status": status,
                          "downloaded_at": now() if status != "unchanged" else old.get("downloaded_at")})
    if check_only:
        return {}, False

    local = copy_local(sources.get("local", LOCAL_DEFAULT))
    changed |= local["changed"]
    # PDFs that are neither an included document nor a local file any more: remove them
    keep = {d["filename"] for d in documents} | {f["filename"] for f in local["files"]}
    for f in PDF_DIR.glob("*.pdf"):
        if f.name not in keep:
            print(f"  UKLONJENO {f.name}")
            f.unlink()
            changed = True
    manifest = {"synced_at": now(), "page": sources.get("page", PAGE_URL), "documents": documents,
                "local": local["files"], "undecided": groups["new"], "missing_online": groups["missing"]}
    return manifest, changed


def copy_local(entries: list) -> dict:
    """Files not downloadable from the page — copied so the KB stays self-contained."""
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    files, changed, wanted = [], False, set()
    for entry in entries:
        pattern, url, name = (entry, None, None) if isinstance(entry, str) else (entry["path"], entry.get("url"), entry.get("name"))
        sources = sorted(ROOT.glob(pattern))
        if not sources:
            print(f"  ! lokalni fajl ne postoji: {pattern}")
        for src in sources:
            fname = safe_filename(name, src.stem, set()) if name else src.name
            dest = (PDF_DIR if src.suffix == ".pdf" else HTML_DIR) / fname
            wanted.add(dest)
            data = src.read_bytes()
            if not dest.exists() or dest.read_bytes() != data:
                dest.write_bytes(data)
                changed = True
            files.append({"filename": fname, "origin": str(src.relative_to(ROOT)), "url": url, "sha256": sha256(data)})
    for f in HTML_DIR.glob("*.html"):  # stale PDFs are removed by sync(), which also knows the official ones
        if f not in wanted:
            f.unlink()
            changed = True
    return {"files": files, "changed": changed}


def get_settings():
    sys.path.insert(0, str(ROOT))
    from webapp1.config import get_settings as _get_settings
    return _get_settings()


def ingest() -> None:
    # Same embedding model, RAG profile and index paths as the app (webapp1/config.py), never chatbot/.env's.
    settings = get_settings()
    env = {**os.environ, "EMBEDDING_MODEL": settings.embedding_model, "RAG_PROFILE": settings.rag_profile}
    cmd = [sys.executable, str(CHATBOT_DIR / "ingest.py"), "--data-dir", str(DATA_DIR),
           "--chroma-path", settings.chroma_path, "--parent-store-path", settings.parent_store_path]
    print(f"\nIndeksiram webapp1/kb (chatbot/ingest.py, {settings.embedding_model}, profil {settings.rag_profile}) ...")
    subprocess.run(cmd, cwd=CHATBOT_DIR, check=True, env=env)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--init", action="store_true", help="create kb/sources.json from the documents in chatbot/'s KB")
    ap.add_argument("--check", action="store_true", help="only report what is new or missing; change nothing")
    ap.add_argument("--no-ingest", action="store_true", help="download and write the manifest, but do not re-index")
    ap.add_argument("--force-ingest", action="store_true", help="re-index even if nothing changed")
    args = ap.parse_args()

    KB_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Čitam spisak dokumenata: {PAGE_URL}")
    listing = parse_documents(fetch(PAGE_URL).decode("utf-8"))

    if args.init:
        if SOURCES.exists():
            sys.exit(f"{SOURCES} već postoji. Obriši ga ako želiš ponovo --init.")
        sources = init_sources(listing)
        SOURCES.write_text(json.dumps(sources, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nNapisano {SOURCES.relative_to(ROOT)}: include {len(sources['include'])}, "
              f"exclude {len(sources['exclude'])}. Lokalni PDF-ovi kojih nema na stranici: "
              f"{sources['_init_note']['local_pdfs_not_found_online'] or 'nema'}")
        print("Pregledaj listu, pa pokreni bez --init.")
        return

    if not SOURCES.exists():
        sys.exit("Nema webapp1/kb/sources.json. Prvo pokreni sa --init.")
    sources = load_json(SOURCES, {})
    manifest, changed = sync(listing, sources, check_only=args.check)
    if args.check:
        return
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nManifest: {MANIFEST.relative_to(ROOT)} ({len(manifest['documents'])} zvaničnih + "
          f"{len(manifest['local'])} lokalnih fajlova)")
    if args.no_ingest:
        print("Indeksiranje preskočeno (--no-ingest).")
    elif changed or args.force_ingest or not Path(get_settings().parent_store_path).exists():
        ingest()
        print("Gotovo. Restartuj webapp1 — config_id će dobiti novi KB fingerprint.")
    else:
        print("Ništa se nije promijenilo — baza ostaje ista (config_id isti).")


if __name__ == "__main__":
    main()
