"""
settings.py — Prekidači optimizacija (svaki se uključuje/isključuje preko .env-a).

RAG_PROFILE=paper vraća SVE prekidače na ponašanje iz rada (bez obzira na .env), da bi
run_experiments.py i scripts/thesis/* davali iste rezultate kao u radu. Te skripte
postavljaju profil same (os.environ.setdefault("RAG_PROFILE", "paper")).
Embedding model i putanje indeksa se NE pinuju profilom — zadaju se eksplicitno
(EMBEDDING_MODEL, CHROMA_PATH, PARENT_STORE_PATH).
"""

import os

from dotenv import load_dotenv

load_dotenv()


def profile() -> str:
    return os.getenv("RAG_PROFILE", "current")


def setting(name: str, default: str, paper: str) -> str:
    """Vrijednost prekidača: `paper` u profilu rada, inače .env ili `default`."""
    if profile() == "paper":
        return paper
    return os.getenv(name, default)
