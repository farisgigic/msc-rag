"""
ingest.py — Ingestion pipeline za IBU chatbot (ChromaDB + BM25 Hybrid Search)

Kreira dvije kolekcije u ChromaDB:
  - ibu_naive  : standardni chunkovi (800 znakova) za Naive RAG
  - ibu_child  : mali chunkovi (400 znakova) za Parent-Document retrieval

Sačuva i BM25 indekse (pickle) i parent dokumente (JSON) za hibridnu pretragu.

Pokretanje:
    python ingest.py
"""

import argparse
import json
import os
import pickle
import shutil
import time
from pathlib import Path

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_community.document_loaders import BSHTMLLoader, PyPDFLoader
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from rank_bm25 import BM25Okapi

from embeddings import embedding_kwargs, embedding_model, write_index_meta
from settings import setting
from text_utils import tokenize

load_dotenv()

CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_db")
PARENT_STORE_PATH = os.getenv("PARENT_STORE_PATH", "./parent_docs_store")
EMBEDDING_MODEL = embedding_model()

NAIVE_COLLECTION = "ibu_naive"
CHILD_COLLECTION = "ibu_child"
BM25_TOKENIZER = setting("BM25_TOKENIZER", "stemmed", paper="whitespace")
# fixed = 800/2000/400 znakova po stranici (rad) | structural = članovi + čišćenje (chunking.py)
CHUNKING = setting("CHUNKING", "structural", paper="fixed")

NAIVE_SPLITTER = RecursiveCharacterTextSplitter(
    chunk_size=800, chunk_overlap=150,
    separators=["\n\n", "\n", ". ", " ", ""],
)
PARENT_SPLITTER = RecursiveCharacterTextSplitter(
    chunk_size=2000, chunk_overlap=200,
    separators=["\n\n", "\n", ". ", " ", ""],
)
CHILD_SPLITTER = RecursiveCharacterTextSplitter(
    chunk_size=400, chunk_overlap=50,
    separators=["\n\n", "\n", ". ", " ", ""],
)


# ── Učitavanje dokumenata ─────────────────────────────────────────────────────

def load_faq_json(faq_path: str) -> list[Document]:
    with open(faq_path, "r", encoding="utf-8") as f:
        faq_data = json.load(f)
    documents = []
    for item in faq_data:
        content = f"Pitanje: {item['question']}\nOdgovor: {item['answer']}"
        documents.append(Document(
            page_content=content,
            metadata={
                "source": item.get("source", "FAQ_IBU"),
                "category": item.get("category", "opste"),
                "doc_id": item.get("id", ""),
                "type": "faq",
            },
        ))
    print(f"  Učitano {len(documents)} FAQ unosa")
    return documents


def load_pdfs(pdf_dir: str) -> list[Document]:
    documents = []
    pdf_dir_path = Path(pdf_dir)
    if not pdf_dir_path.exists():
        print(f"  {pdf_dir} ne postoji, preskačem.")
        return documents
    for pdf_file in pdf_dir_path.glob("*.pdf"):
        try:
            loader = PyPDFLoader(str(pdf_file))
            pages = loader.load()
            for page in pages:
                page.metadata["type"] = "pdf"
                page.metadata["filename"] = pdf_file.name
            documents.extend(pages)
            print(f"  Učitano {len(pages)} stranica iz {pdf_file.name}")
        except Exception as e:
            print(f"  Greška: {pdf_file.name}: {e}")
    return documents


def load_html_files(html_dir: str) -> list[Document]:
    documents = []
    html_dir_path = Path(html_dir)
    if not html_dir_path.exists():
        return documents
    for html_file in html_dir_path.glob("*.html"):
        try:
            loader = BSHTMLLoader(str(html_file), open_encoding="utf-8")
            docs = loader.load()
            for doc in docs:
                doc.metadata["type"] = "html"
                doc.metadata["filename"] = html_file.name
            documents.extend(docs)
            print(f"  Učitano HTML: {html_file.name}")
        except Exception as e:
            print(f"  Greška: {html_file.name}: {e}")
    return documents


# ── BM25 indeks ───────────────────────────────────────────────────────────────

def build_bm25_index(docs: list[Document], mode: str = BM25_TOKENIZER) -> BM25Okapi:
    """Kreira BM25 indeks iz liste dokumenata (tokenizacija: text_utils.tokenize)."""
    tokenized = [tokenize(doc.page_content, mode) for doc in docs]
    return BM25Okapi(tokenized)


def save_bm25(index: BM25Okapi, docs: list[Document], path: str, mode: str = BM25_TOKENIZER) -> None:
    with open(path, "wb") as f:
        pickle.dump({"index": index, "docs": docs, "tokenizer": mode}, f)


# ── Glavni build ──────────────────────────────────────────────────────────────

def build_all(all_documents: list[Document], chroma_path: str, parent_store_path: str) -> None:
    print(f"\nKreiram embeddings: {EMBEDDING_MODEL}")
    embeddings = HuggingFaceEmbeddings(**embedding_kwargs(EMBEDDING_MODEL))

    # Obriši stare baze
    for path in [chroma_path, parent_store_path]:
        if Path(path).exists():
            shutil.rmtree(path)
            print(f"  Obrisana stara baza: {path}")
    Path(parent_store_path).mkdir(parents=True, exist_ok=True)

    start = time.time()

    # ── 1. Naive RAG chunkovi ────────────────────────────────────────────
    naive_chunks = NAIVE_SPLITTER.split_documents(all_documents)
    print(f"\n[Naive RAG] {len(naive_chunks)} chunkova (800 znakova)")

    Chroma.from_documents(
        documents=naive_chunks,
        embedding=embeddings,
        persist_directory=chroma_path,
        collection_name=NAIVE_COLLECTION,
    )
    print(f"  ChromaDB kolekcija '{NAIVE_COLLECTION}' kreirana.")

    # BM25 za Naive
    bm25_naive = build_bm25_index(naive_chunks)
    save_bm25(bm25_naive, naive_chunks, Path(parent_store_path) / "bm25_naive.pkl")
    print(f"  BM25 indeks za Naive sačuvan.")

    # ── 2. Parent-Document chunkovi ──────────────────────────────────────
    parent_docs = PARENT_SPLITTER.split_documents(all_documents)
    print(f"\n[Parent-Document] {len(parent_docs)} parent dokumenata (2000 znakova)")

    child_chunks = []
    for i, parent in enumerate(parent_docs):
        children = CHILD_SPLITTER.split_documents([parent])
        for child in children:
            child.metadata["parent_id"] = f"parent_{i}"
        child_chunks.extend(children)
    print(f"  {len(child_chunks)} child chunkova (400 znakova)")

    Chroma.from_documents(
        documents=child_chunks,
        embedding=embeddings,
        persist_directory=chroma_path,
        collection_name=CHILD_COLLECTION,
    )
    print(f"  ChromaDB kolekcija '{CHILD_COLLECTION}' kreirana.")

    # BM25 za child chunkove
    bm25_child = build_bm25_index(child_chunks)
    save_bm25(bm25_child, child_chunks, Path(parent_store_path) / "bm25_child.pkl")
    print(f"  BM25 indeks za Child sačuvan.")

    # Sačuvaj parent dokumente
    parent_store_file = Path(parent_store_path) / "parents.json"
    parent_data = [
        {"id": f"parent_{i}", "content": p.page_content, "metadata": p.metadata}
        for i, p in enumerate(parent_docs)
    ]
    with open(parent_store_file, "w", encoding="utf-8") as f:
        json.dump(parent_data, f, ensure_ascii=False, indent=2)
    print(f"  {len(parent_docs)} parent dokumenata sačuvano u parents.json")

    write_index_meta(parent_store_path, embedding_model=EMBEDDING_MODEL, bm25_tokenizer=BM25_TOKENIZER,
                     chunking="fixed", n_naive=len(naive_chunks), n_child=len(child_chunks),
                     n_parent=len(parent_docs))

    elapsed = time.time() - start
    print(f"\n  Ukupno vrijeme indeksiranja: {elapsed:.1f}s")


EMBED_BATCH = 256
# Putanja starog Chroma indeksa (isti EMBEDDING_MODEL): chunkovi s identičnim tekstom preuzimaju
# postojeći vektor umjesto ponovnog embedanja (rezultat je isti, ingest ~3× brži nakon malih izmjena)
EMBED_CACHE_FROM = os.getenv("EMBED_CACHE_FROM", "")


def _load_embedding_cache(collection: str) -> dict[str, list[float]]:
    if not EMBED_CACHE_FROM:
        return {}
    import chromadb
    from embeddings import read_index_meta
    store = Path(EMBED_CACHE_FROM).parent / "store"
    built_with = read_index_meta(str(store)).get("embedding_model")
    if built_with and built_with != EMBEDDING_MODEL:
        print(f"  keš preskočen: {EMBED_CACHE_FROM} je napravljen modelom {built_with}")
        return {}
    raw = chromadb.PersistentClient(path=EMBED_CACHE_FROM).get_collection(collection).get(
        include=["documents", "embeddings"])
    return {doc: list(emb) for doc, emb in zip(raw["documents"], raw["embeddings"])}


def _free_device_memory() -> None:
    try:
        import torch
        if torch.backends.mps.is_available():
            torch.mps.empty_cache()
    except Exception:
        pass


def build_all_structural(data_dir: Path, chroma_path: str, parent_store_path: str,
                         extra_docs: list[Document] | None = None) -> None:
    """CHUNKING=structural: članovi, čišćenje PDF-a, zaglavlja i metapodaci (chunking.py)."""
    from chunking import build_structural

    naive_chunks, parent_data, child_chunks = build_structural(
        str(data_dir / "pravilnici"), str(data_dir / "faq_html"))
    # FAQ (samo uz --include-faq): jedan unos = jedan chunk u sve tri kolekcije
    for i, doc in enumerate(extra_docs or []):
        pid = f"faq_{doc.metadata.get('doc_id') or i}"
        doc.metadata.update(chunk_id=pid, parent_id=pid)
        naive_chunks.append(Document(page_content=doc.page_content, metadata=dict(doc.metadata), id=pid))
        child_chunks.append(Document(page_content=doc.page_content, metadata=dict(doc.metadata), id=pid))
        parent_data.append({"id": pid, "content": doc.page_content, "metadata": dict(doc.metadata)})

    print(f"\nKreiram embeddings: {EMBEDDING_MODEL}")
    embeddings = HuggingFaceEmbeddings(**embedding_kwargs(EMBEDDING_MODEL))
    for path in [chroma_path, parent_store_path]:
        if Path(path).exists():
            shutil.rmtree(path)
            print(f"  Obrisana stara baza: {path}")
    Path(parent_store_path).mkdir(parents=True, exist_ok=True)
    start = time.time()

    for name, chunks in [(NAIVE_COLLECTION, naive_chunks), (CHILD_COLLECTION, child_chunks)]:
        print(f"\n[{name}] {len(chunks)} chunkova — embedding...")
        store = Chroma(persist_directory=chroma_path, collection_name=name, embedding_function=embeddings)
        cache = _load_embedding_cache(name)
        hits = sum(d.page_content in cache for d in chunks)
        if cache:
            print(f"  keš embeddinga: {hits}/{len(chunks)} chunkova ima identičan tekst u {EMBED_CACHE_FROM}")
        # Serije: cijela kolekcija odjednom ne stane u MPS memoriju (BGE-M3)
        for i in range(0, len(chunks), EMBED_BATCH):
            batch = chunks[i:i + EMBED_BATCH]
            new = [d for d in batch if d.page_content not in cache]
            vectors = dict(zip((d.page_content for d in new),
                               embeddings.embed_documents([d.page_content for d in new]))) if new else {}
            store._collection.add(
                ids=[d.metadata["chunk_id"] for d in batch],
                embeddings=[cache.get(d.page_content) or vectors[d.page_content] for d in batch],
                documents=[d.page_content for d in batch],
                metadatas=[d.metadata for d in batch],
            )
            _free_device_memory()
            print(f"  {min(i + EMBED_BATCH, len(chunks))}/{len(chunks)} ({time.time() - start:.0f}s)", flush=True)
        print(f"  ChromaDB kolekcija '{name}' kreirana ({time.time() - start:.0f}s).")
    save_bm25(build_bm25_index(naive_chunks), naive_chunks, Path(parent_store_path) / "bm25_naive.pkl")
    save_bm25(build_bm25_index(child_chunks), child_chunks, Path(parent_store_path) / "bm25_child.pkl")
    with open(Path(parent_store_path) / "parents.json", "w", encoding="utf-8") as f:
        json.dump(parent_data, f, ensure_ascii=False, indent=2)
    print(f"  BM25 indeksi i {len(parent_data)} parent dokumenata sačuvani.")

    write_index_meta(parent_store_path, embedding_model=EMBEDDING_MODEL, bm25_tokenizer=BM25_TOKENIZER,
                     chunking="structural", n_naive=len(naive_chunks), n_child=len(child_chunks),
                     n_parent=len(parent_data))
    print(f"\n  Ukupno vrijeme indeksiranja: {time.time() - start:.1f}s")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="IBU Chatbot — Ingestion Pipeline")
    parser.add_argument("--data-dir", default="./data")
    parser.add_argument("--chroma-path", default=CHROMA_PATH)
    parser.add_argument("--parent-store-path", default=PARENT_STORE_PATH)
    # faq_ibu.json nije provjeren i djelimično je u suprotnosti sa zvaničnim
    # pravilnicima (npr. struktura ocjene 40/60 vs. min. 50% u toku semestra),
    # pa se podrazumijevano NE indeksira. Baza znanja = zvanični PDF dokumenti.
    parser.add_argument("--include-faq", action="store_true",
                        help="Uključi i data/faq_ibu.json (nije provjeren!)")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    print("=" * 55)
    print("  IBU Chatbot — ChromaDB + BM25 Ingestion")
    print("=" * 55)

    all_documents = []
    print(f"  Chunking: {CHUNKING} | BM25: {BM25_TOKENIZER} | Embedding: {EMBEDDING_MODEL}")

    faq_path = data_dir / "faq_ibu.json"
    if not args.include_faq:
        print(f"\n[1/3] FAQ JSON preskočen (nije provjeren; uključi sa --include-faq)")
    elif faq_path.exists():
        print(f"\n[1/3] FAQ JSON: {faq_path}")
        all_documents.extend(load_faq_json(str(faq_path)))
    else:
        print(f"\n[1/3] FAQ JSON nije pronađen: {faq_path}")

    if CHUNKING == "structural":
        print(f"\n[2/3] PDF + HTML (strukturni chunking): {data_dir}")
        build_all_structural(data_dir, args.chroma_path, args.parent_store_path, extra_docs=all_documents)
        print("\n Ingestion završen! Pokreni chatbot s: python app.py")
        print("=" * 55)
        return

    print(f"\n[2/3] PDF pravilnici: {data_dir / 'pravilnici'}")
    all_documents.extend(load_pdfs(str(data_dir / "pravilnici")))

    print(f"\n[3/3] HTML fajlovi: {data_dir / 'faq_html'}")
    all_documents.extend(load_html_files(str(data_dir / "faq_html")))

    if not all_documents:
        print("\nNema dokumenata! Provjeri putanje.")
        return

    print(f"\nUkupno: {len(all_documents)} dokumenata")
    build_all(all_documents, args.chroma_path, args.parent_store_path)

    print("\n Ingestion završen! Pokreni chatbot s: python app.py")
    print("=" * 55)


if __name__ == "__main__":
    main()
