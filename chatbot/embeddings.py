"""
embeddings.py — Jedno mjesto za izbor embedding modela (ingest, rag_engine, skripte).

Neki modeli zahtijevaju prefikse (E5: "query: " / "passage: " prema model card-u);
registar ih primjenjuje automatski, pa indeks i upit uvijek koriste isti režim.

Metapodaci indeksa (index_meta.json u PARENT_STORE_PATH) bilježe kojim modelom je
indeks napravljen; RAGEngine odbija da radi ako se model iz .env-a ne poklapa.
"""

import json
import os
from datetime import datetime
from pathlib import Path

DEFAULT_EMBEDDING_MODEL = "BAAI/bge-m3"
LEGACY_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"  # model iz rada

# model → (prefiks upita, prefiks dokumenta)
PREFIXES = {
    "intfloat/multilingual-e5-base": ("query: ", "passage: "),
    "intfloat/multilingual-e5-large": ("query: ", "passage: "),
    "intfloat/multilingual-e5-small": ("query: ", "passage: "),
}

INDEX_META_FILE = "index_meta.json"


def embedding_model() -> str:
    return os.getenv("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)


def embedding_kwargs(model_name: str | None = None) -> dict:
    """Argumenti za HuggingFaceEmbeddings (model, uređaj, normalizacija, prefiksi)."""
    name = model_name or embedding_model()
    query_prefix, passage_prefix = PREFIXES.get(name, ("", ""))
    enc = {"normalize_embeddings": True}
    return {
        "model_name": name,
        "model_kwargs": {"device": os.getenv("EMBEDDING_DEVICE", "cpu")},
        "encode_kwargs": {**enc, **({"prompt": passage_prefix} if passage_prefix else {})},
        "query_encode_kwargs": {**enc, **({"prompt": query_prefix} if query_prefix else {})},
    }


# ── Metapodaci indeksa ────────────────────────────────────────────────────────

def write_index_meta(store_path: str, **extra) -> None:
    meta = {"embedding_model": embedding_model(), "created": datetime.now().isoformat(timespec="seconds"),
            **extra}
    with open(Path(store_path) / INDEX_META_FILE, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def read_index_meta(store_path: str) -> dict:
    path = Path(store_path) / INDEX_META_FILE
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def check_index_meta(store_path: str) -> dict:
    """Baca grešku ako je indeks napravljen drugim embedding modelom nego što je u .env-u."""
    meta = read_index_meta(store_path)
    built_with = meta.get("embedding_model")
    if built_with and built_with != embedding_model():
        raise ValueError(
            f"Indeks u {store_path} napravljen je modelom {built_with}, a EMBEDDING_MODEL={embedding_model()}. "
            "Uskladi .env (EMBEDDING_MODEL / CHROMA_PATH / PARENT_STORE_PATH) ili ponovo pokreni ingest.py."
        )
    return meta
