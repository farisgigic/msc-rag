"""
rag_engine.py — Hibridni RAG pipeline (ChromaDB Vector + BM25 Lexical Search)

Strategije:
  - Naive RAG      : hibridna pretraga standardnih chunkova (800 znakova)
  - Parent-Document: pretražuje child chunkove (400), LLM-u šalje parent (2000)

Modeli:
  - Groq  : GROQ_MODEL iz .env-a
  - Gemini: GEMINI_MODEL iz .env-a

Hybrid alpha:
  0.0 = čisti BM25 | 1.0 = čisti vector | 0.5 = balansiran hibrid
  Kombinirani score = alpha * vector_score + (1 - alpha) * bm25_score
"""

import hashlib
import json
import os
import threading
import pickle
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Optional

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_huggingface import HuggingFaceEmbeddings
from rank_bm25 import BM25Okapi

from embeddings import check_index_meta, embedding_kwargs, embedding_model
from tokenizer import count_tokens, estimate_tokens_per_second
from query_processor import QueryProcessor
from settings import setting
from text_utils import detect_language, detect_scope, is_followup, tokenize

load_dotenv()

# Na nekim mrežama DNS vraća IPv6 adrese za googleapis.com, ali IPv6 ruta ne
# radi: curl se brzo prebaci na IPv4, a Python klijenti (httpx/requests) vise
# dok ne istekne timeout. FORCE_IPV4=1 tjera sve konekcije na IPv4.
if os.getenv("FORCE_IPV4", "0") == "1":
    import socket

    _orig_getaddrinfo = socket.getaddrinfo

    def _ipv4_getaddrinfo(host, port, family=0, *args, **kwargs):
        return _orig_getaddrinfo(host, port, socket.AF_INET, *args, **kwargs)

    socket.getaddrinfo = _ipv4_getaddrinfo

# ── Konstante ─────────────────────────────────────────────────────────────────

CHROMA_PATH = os.getenv("CHROMA_PATH", "./chroma_db")
PARENT_STORE_PATH = os.getenv("PARENT_STORE_PATH", "./parent_docs_store")
EMBEDDING_MODEL = embedding_model()
# Provajderi povremeno gase modele (llama-3.3-70b-versatile i gemini-2.0-flash
# više nisu dostupni), pa se imena modela čitaju iz .env-a.
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "90"))  # sekunde po pozivu
MODEL_NAMES = {"groq": GROQ_MODEL, "gemini": GEMINI_MODEL}
# Oba modela "razmišljaju" prije odgovora; nivo se fiksira radi fer i ponovljivog
# poređenja latencije (prazna vrijednost = podrazumijevano ponašanje provajdera).
GROQ_REASONING_EFFORT = os.getenv("GROQ_REASONING_EFFORT", "low")
GEMINI_THINKING_LEVEL = os.getenv("GEMINI_THINKING_LEVEL", "low")

# ── Prekidači optimizacija (RAG_PROFILE=paper → ponašanje iz rada) ──────────
BM25_TOKENIZER = setting("BM25_TOKENIZER", "stemmed", paper="whitespace")
# weighted = alpha * vektor + (1 - alpha) * BM25 (min-max) | rrf = Reciprocal Rank Fusion
FUSION = setting("FUSION", "rrf", paper="weighted")
RRF_K = int(setting("RRF_K", "60", paper="60"))
FUSION_CANDIDATES = int(setting("FUSION_CANDIDATES", "50", paper="20"))  # kandidata po grani (rrf)
# on = engleski upit ide samo kroz vektorsku granu (alpha=1) i bez fuzzy korekcije,
# jer je BM25 nad bosanskim pravilnicima za EN upit šum (eksperiment G u radu)
LANG_ROUTING = setting("LANG_ROUTING", "on", paper="off")
# Cross-encoder reranker nad RERANK_CANDIDATES kandidata iz fuzije → top_k
RERANKER_MODELS = {"bge-v2-m3": "BAAI/bge-reranker-v2-m3"}
RERANKER = setting("RERANKER", "bge-v2-m3", paper="none")
RERANK_CANDIDATES = int(setting("RERANK_CANDIDATES", "15", paper="30"))
RERANKER_DEVICE = os.getenv("RERANKER_DEVICE", os.getenv("EMBEDDING_DEVICE", "cpu"))
RERANK_MAX_LENGTH = int(setting("RERANK_MAX_LENGTH", "512", paper="512"))  # tokena po paru (upit + chunk)
# Skor parenta: top = skor najboljeg childa za sve parente (rad) | max | sum skorova njegove djece
PARENT_SCORE = setting("PARENT_SCORE", "max", paper="top")
# Odbijanje: retrieval_threshold = RAG_SIMILARITY_THRESHOLD na weighted skoru (rad)
#            reranker_threshold  = odbij ako je najbolji reranker skor < REFUSAL_THRESHOLD
REFUSAL_MODE = setting("REFUSAL_MODE", "reranker_threshold", paper="retrieval_threshold")
REFUSAL_THRESHOLD = float(setting("REFUSAL_THRESHOLD", "0.016", paper="0.0"))  # scripts/calibrate_refusal.py
# Program/ciklus iz upita (text_utils.detect_scope):
#   off    — bez toga (rad)
#   boost  — u skup kandidata dodaju se najbolji chunkovi tog programa/ciklusa (Chroma filter + BM25)
#   filter — boost + izbacuju se kurikulumi drugih programa i dokumenti drugog ciklusa
PROGRAM_FILTER = setting("PROGRAM_FILTER", "off", paper="off")
# Bosanski upit se LLM-om prevodi na engleski i oba upita idu kroz pretragu (kurikulumi su na engleskom)
QUERY_TRANSLATE = setting("QUERY_TRANSLATE", "off", paper="off")
# Follow-up pitanje + historija razgovora → samostalno pitanje (LLM), samo kad historija postoji
QUERY_REWRITE = setting("QUERY_REWRITE", "on", paper="off")

NAIVE_COLLECTION = "ibu_naive"
CHILD_COLLECTION = "ibu_child"

SYSTEM_PROMPT = """Ti si AI asistent Internacionalnog Burch Univerziteta (IBU) u Sarajevu.
Tvoj zadatak je pomagati studentima odgovarajući na njihova pitanja o studiranju, ispitima, školarini, Erasmusu i općim administrativnim temama.

PRAVILA:
1. Odgovaraj ISKLJUČIVO na osnovu priloženog konteksta ispod.
2. Ako odgovor nije u kontekstu, reci: "Nažalost, nemam tu informaciju u bazi. Molim kontaktirajte studentsku službu: studentskasluzba@ibu.edu.ba ili tel: +387 33 944 400."
3. Nikad ne izmišljaj datume, iznose, kontakte ili procedure koje nisu u kontekstu.
4. Odgovaraj na istom jeziku na kojem je postavljeno pitanje (bosanski ili engleski).
5. Budi sažet, prijatan i precizan.
6. Ako postoji višestruka relevantna informacija, strukturiraj odgovor u tačkama.
"""

# ── Prompt v2: citati [n], razlike po ciklusu, jezik pitanja (PROMPT_VERSION=v1 → prompt iz rada) ──
PROMPT_VERSION = setting("PROMPT_VERSION", "v2", paper="v1")

REFUSAL_BS = ("Nažalost, nemam tu informaciju u bazi. Molim kontaktirajte studentsku službu: "
              "studentskasluzba@ibu.edu.ba ili tel: +387 33 944 400.")
REFUSAL_RE = r"nemam (tu|relevantnu) informacij|do not have (that|this) information"
REFUSAL_EN = ("Unfortunately, I do not have that information in my knowledge base. Please contact the "
              "Student Affairs Office: studentskasluzba@ibu.edu.ba or tel: +387 33 944 400.")

SYSTEM_PROMPT_V2 = f"""Ti si AI asistent Internacionalnog Burč univerziteta (IBU) u Sarajevu.
Pomažeš studentima s pitanjima o studiranju, pravilima studija, ispitima, stipendijama, studijskim programima i administrativnim procedurama.

PRAVILA:
1. Odgovaraj ISKLJUČIVO na osnovu priloženih izvora [1], [2], ... Ne koristi opće znanje.
2. Iza svake tvrdnje navedi broj izvora iz kojeg potiče, npr. [1] ili [2][3]. Navodi samo izvore koji zaista sadrže tu informaciju.
3. Ako izvori ne sadrže odgovor, ne pogađaj — odgovori samo: "{REFUSAL_BS}"
   Ako je pitanje na engleskom, odgovori samo: "{REFUSAL_EN}"
4. Nikad ne izmišljaj datume, iznose, rokove, procente, kontakte ili procedure.
5. Pravila se razlikuju po ciklusu studija (prvi ciklus = bachelor, drugi = master, treći = doktorski) i po studijskom programu. Ako pitanje ne navodi ciklus ili program, a izvori za različite cikluse/programe kažu različito, navedi svaku varijantu posebno (npr. "Za prvi ciklus ... [1]; za drugi ciklus ... [3]"). Ako se izvori međusobno razlikuju, istakni razliku.
6. Odgovaraj na jeziku pitanja: na bosanskom ako je pitanje na bosanskom, na engleskom ako je na engleskom — i kad su izvori na drugom jeziku.
7. Budi sažet i precizan; više stavki strukturiraj u tačkama.
"""


def source_label(doc: Document) -> str:
    """Čitljiv izvor: naziv dokumenta, član i stranica (umjesto pune putanje)."""
    md = doc.metadata
    title = md.get("doc_title") or Path(str(md.get("filename") or md.get("source") or "IBU")).stem
    parts = [title]
    if md.get("article"):
        parts.append(f"čl. {md['article']}" + (f" ({md['article_title']})" if md.get("article_title") else ""))
    if md.get("page") is not None and md.get("type") == "pdf":
        parts.append(f"str. {int(md['page']) + 1}")
    return " ".join(", ".join(parts).split())


ModelType = Literal["groq", "gemini"]
RAGType = Literal["naive", "parent"]


# ── Dataclass rezultata ────────────────────────────────────────────────────────

@dataclass
class RAGResult:
    """Rezultat RAG upita — svi metapodaci za evaluaciju teze."""
    answer: str
    response_time: float
    retrieved_chunks: int
    top_similarity_score: float
    source_documents: list[dict] = field(default_factory=list)
    fallback_used: bool = False
    prompt_tokens: int = 0
    completion_tokens: int = 0
    model_name: str = ""
    rag_type: str = "naive"
    alpha: float = 0.5
    tokens_per_second: float = 0.0
    query_corrections: list = field(default_factory=list)
    # ── Polja za eksperimente ──
    corrected_query: str = ""
    retrieved_ids: list[str] = field(default_factory=list)   # doc_id (ili parent_id) po rangu
    retrieval_time: float = 0.0     # sekunde: korekcija upita + pretraga
    generation_time: float = 0.0    # sekunde: samo LLM poziv
    token_source: str = ""          # 'api' (usage_metadata) | 'local_estimate'
    error: str = ""                 # prazno ako je LLM poziv uspio
    rewritten_query: str = ""       # samostalna verzija follow-up pitanja (QUERY_REWRITE)


def chunk_key(doc: Document) -> str:
    """Jedinstven ključ chunka za spajanje grana: chunk_id iz ingesta, inače hash(izvor, stranica, tekst)."""
    md = doc.metadata
    if md.get("chunk_id"):
        return str(md["chunk_id"])
    raw = f"{md.get('source', '')}|{md.get('page', '')}|{doc.page_content}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def doc_key(doc: Document) -> str:
    """Stabilan identifikator chunka: doc_id (FAQ), inače izvor + stranica, inače parent_id."""
    md = doc.metadata
    if md.get("doc_id"):
        return str(md["doc_id"])
    if md.get("filename") or md.get("source"):
        page = md.get("page")
        base = md.get("filename") or md.get("source")
        return f"{base}#p{page}" if page is not None else str(base)
    return str(md.get("parent_id", ""))


def _load_bm25(path: Path) -> tuple[BM25Okapi, list[Document]]:
    """Učitava BM25 pickle; ako je građen drugim tokenizerom, gradi indeks ponovo u memoriji."""
    with open(path, "rb") as f:
        data = pickle.load(f)
    built_with = data.get("tokenizer", "whitespace")
    if built_with != BM25_TOKENIZER:
        print(f"[RAG] BM25 {path.name}: tokenizer {built_with} → {BM25_TOKENIZER}, gradim indeks ponovo...")
        return BM25Okapi([tokenize(d.page_content, BM25_TOKENIZER) for d in data["docs"]]), data["docs"]
    return data["index"], data["docs"]


# ── Hybridna pretraga ──────────────────────────────────────────────────────────

def _normalize(scores: list[float]) -> list[float]:
    """Min-max normalizacija na [0, 1]."""
    if not scores:
        return scores
    mn, mx = min(scores), max(scores)
    if mx == mn:
        return [1.0] * len(scores)
    return [(s - mn) / (mx - mn) for s in scores]


def hybrid_search(
    query: str,
    vectorstore: Chroma,
    bm25_index: BM25Okapi,
    bm25_docs: list[Document],
    top_k: int,
    alpha: float,
    similarity_threshold: float,
) -> list[tuple[Document, float]]:
    """
    Hibridna pretraga: kombinuje ChromaDB vector i BM25 leksički skor.

    FUSION=weighted: score = alpha * vector_score + (1 - alpha) * bm25_score
    FUSION=rrf:      vidi rrf_search
    """
    if FUSION == "rrf":
        return rrf_search(query, vectorstore, bm25_index, bm25_docs, top_k, alpha)
    n = len(bm25_docs)
    k_fetch = min(n, max(top_k * 4, 20))

    # ── Vector search ─────────────────────────────────────────────────────
    vector_results = vectorstore.similarity_search_with_relevance_scores(
        query, k=k_fetch
    )
    # Mapa: page_content → (doc, vector_score)
    vector_map: dict[str, tuple[Document, float]] = {}
    for doc, score in vector_results:
        vector_map[doc.page_content] = (doc, max(0.0, float(score)))

    # ── BM25 search ───────────────────────────────────────────────────────
    tokenized_query = tokenize(query, BM25_TOKENIZER)
    bm25_raw = bm25_index.get_scores(tokenized_query)
    bm25_norm = _normalize(list(bm25_raw))

    # Mapa: page_content → bm25_norm_score
    bm25_map: dict[str, tuple[Document, float]] = {
        doc.page_content: (doc, bm25_norm[i])
        for i, doc in enumerate(bm25_docs)
    }

    # ── Kombiniraj skorove ────────────────────────────────────────────────
    all_contents = set(vector_map.keys()) | set(bm25_map.keys())
    combined: list[tuple[Document, float]] = []

    for content in all_contents:
        v_doc, v_score = vector_map.get(content, (None, 0.0))
        b_doc, b_score = bm25_map.get(content, (None, 0.0))
        doc = v_doc or b_doc
        if doc is None:
            continue
        score = alpha * v_score + (1.0 - alpha) * b_score
        combined.append((doc, score))

    # Sortiraj po kombiniranom skoru
    combined.sort(key=lambda x: x[1], reverse=True)

    # Filtriraj po thresholdu i vrati top_k
    filtered = [(doc, score) for doc, score in combined if score >= similarity_threshold]
    return filtered[:top_k]


def rrf_search(
    query: str,
    vectorstore: Chroma,
    bm25_index: BM25Okapi,
    bm25_docs: list[Document],
    top_k: int,
    alpha: float,
) -> list[tuple[Document, float]]:
    """
    Reciprocal Rank Fusion: score = alpha / (k + rang_vektor) + (1 - alpha) / (k + rang_bm25).

    Koristi samo rangove (ne skale skorova), spaja chunkove po chunk_key, a rezultat
    dijeli maksimalnim mogućim skorom (rang 1 u obje grane) pa je u [0, 1].
    Prag sličnosti se ovdje ne primjenjuje — odbijanje rješava REFUSAL_MODE.
    """
    n_cand = min(len(bm25_docs), max(FUSION_CANDIDATES, top_k))
    fused: dict[str, list] = {}  # ključ → [doc, skor]

    def add(rank_list: list[Document], weight: float) -> None:
        if weight <= 0:
            return
        for rank, doc in enumerate(rank_list, 1):
            entry = fused.setdefault(chunk_key(doc), [doc, 0.0])
            entry[1] += weight / (RRF_K + rank)

    # Rang po udaljenosti (bez Chroma "relevance" skale, koja zna biti negativna)
    add([d for d, _ in vectorstore.similarity_search_with_score(query, k=n_cand)], alpha)

    bm25_scores = bm25_index.get_scores(tokenize(query, BM25_TOKENIZER))
    order = sorted(range(len(bm25_docs)), key=lambda i: bm25_scores[i], reverse=True)[:n_cand]
    add([bm25_docs[i] for i in order if bm25_scores[i] > 0], 1.0 - alpha)

    max_score = (max(alpha, 0.0) + max(1.0 - alpha, 0.0)) / (RRF_K + 1)
    ranked = sorted(fused.items(), key=lambda kv: (-kv[1][1], kv[0]))
    return [(doc, score / max_score) for _, (doc, score) in ranked[:top_k]]


def rrf_merge(lists: list[list[tuple[Document, float]]], k: int = RRF_K) -> list[tuple[Document, float]]:
    """Spaja više rangiranih lista (RRF po chunk_key); skor = suma 1/(k + rang)."""
    fused: dict[str, list] = {}
    for results in lists:
        for rank, (doc, _) in enumerate(results, 1):
            entry = fused.setdefault(chunk_key(doc), [doc, 0.0])
            entry[1] += 1.0 / (k + rank)
    ranked = sorted(fused.items(), key=lambda kv: (-kv[1][1], kv[0]))
    return [(doc, score) for _, (doc, score) in ranked]


def _in_scope(doc: Document, program: str, cycle: str) -> bool:
    """Za PROGRAM_FILTER=filter: kurikulum mora biti traženog programa, dokument s ciklusom traženog ciklusa."""
    md = doc.metadata
    if program and md.get("doc_type") == "kurikulum" and md.get("program") and md["program"] != program:
        return False
    doc_cycle = md.get("cycle", "")
    if cycle and doc_cycle in ("prvi", "drugi", "treći") and doc_cycle != cycle:
        return False
    return True


# ── RAGEngine ──────────────────────────────────────────────────────────────────

class RAGEngine:
    """
    Hibridni RAG engine (ChromaDB + BM25).

    Parametri:
        model:      'groq' ili 'gemini'
        rag_type:   'naive' ili 'parent'
        alpha:      0.0 = BM25 | 1.0 = vector | 0.5 = hibrid
    """

    def __init__(
        self,
        model: ModelType = "groq",
        rag_type: RAGType = "naive",
        alpha: float = 0.5,
        top_k: int = 5,
        similarity_threshold: float = 0.3,
        use_query_correction: bool = True,
    ):
        self.model = model
        self.use_query_correction = use_query_correction
        self.rag_type = rag_type
        self.alpha = alpha
        self.top_k = int(os.getenv("RAG_TOP_K", top_k))
        self.similarity_threshold = float(
            os.getenv("RAG_SIMILARITY_THRESHOLD", similarity_threshold)
        )

        # Indeks mora biti napravljen istim embedding modelom kao upit
        check_index_meta(PARENT_STORE_PATH)
        self._query_processor = QueryProcessor(chroma_path=CHROMA_PATH)
        self._embeddings: Optional[HuggingFaceEmbeddings] = None
        self._naive_vs: Optional[Chroma] = None
        self._child_vs: Optional[Chroma] = None
        self._bm25_naive: Optional[BM25Okapi] = None
        self._bm25_naive_docs: list[Document] = []
        self._bm25_child: Optional[BM25Okapi] = None
        self._bm25_child_docs: list[Document] = []
        self._parent_docs: list[dict] = []
        self._parent_map: dict[str, dict] = {}
        self._reranker = None
        self._translations: dict[str, str] = {}
        self._llm = None

    # ── Lazy loaders ──────────────────────────────────────────────────────────

    def _get_embeddings(self) -> HuggingFaceEmbeddings:
        if self._embeddings is None:
            self._embeddings = HuggingFaceEmbeddings(**embedding_kwargs(EMBEDDING_MODEL))
        return self._embeddings

    def _get_naive_vs(self) -> Chroma:
        if self._naive_vs is None:
            self._naive_vs = Chroma(
                persist_directory=CHROMA_PATH,
                collection_name=NAIVE_COLLECTION,
                embedding_function=self._get_embeddings(),
            )
        return self._naive_vs

    def _get_child_vs(self) -> Chroma:
        if self._child_vs is None:
            self._child_vs = Chroma(
                persist_directory=CHROMA_PATH,
                collection_name=CHILD_COLLECTION,
                embedding_function=self._get_embeddings(),
            )
        return self._child_vs

    def _get_bm25_naive(self) -> tuple[BM25Okapi, list[Document]]:
        if self._bm25_naive is None:
            path = Path(PARENT_STORE_PATH) / "bm25_naive.pkl"
            self._bm25_naive, self._bm25_naive_docs = _load_bm25(path)
        return self._bm25_naive, self._bm25_naive_docs

    def _get_bm25_child(self) -> tuple[BM25Okapi, list[Document]]:
        if self._bm25_child is None:
            path = Path(PARENT_STORE_PATH) / "bm25_child.pkl"
            self._bm25_child, self._bm25_child_docs = _load_bm25(path)
        return self._bm25_child, self._bm25_child_docs

    def _get_parent_docs(self) -> list[dict]:
        if not self._parent_docs:
            store_file = Path(PARENT_STORE_PATH) / "parents.json"
            if store_file.exists():
                with open(store_file, encoding="utf-8") as f:
                    self._parent_docs = json.load(f)
        return self._parent_docs

    def _get_llm(self):
        if self._llm is None:
            if self.model == "groq":
                self._llm = ChatGroq(
                    groq_api_key=os.getenv("GROQ_API_KEY"),
                    model_name=GROQ_MODEL,
                    temperature=0.2,
                    max_tokens=1024,
                    reasoning_effort=GROQ_REASONING_EFFORT or None,
                    reasoning_format="hidden",
                    # Bez skrivenih ponavljanja: latencija = jedan pokušaj.
                    # Ponavljanja radi run_experiments.py eksplicitno.
                    max_retries=0,
                )
            else:
                self._llm = ChatGoogleGenerativeAI(
                    model=GEMINI_MODEL,
                    google_api_key=os.getenv("GEMINI_API_KEY"),
                    temperature=0.2,
                    max_output_tokens=1024,
                    thinking_level=GEMINI_THINKING_LEVEL or None,
                    max_retries=0,
                )
        return self._llm

    # ── Retrieval ─────────────────────────────────────────────────────────────

    def warmup(self) -> None:
        """Učitava modele i indekse unaprijed (app.py), da prvi korisnički upit ne čeka ~10 s."""
        try:
            self.correct_and_retrieve("Koliko traje studij?")
            print("[RAG] Modeli i indeksi učitani.")
        except Exception as e:
            print(f"[RAG] Zagrijavanje nije uspjelo: {e}")

    def _get_reranker(self):
        if self._reranker is None:
            from sentence_transformers import CrossEncoder
            self._reranker = CrossEncoder(RERANKER_MODELS[RERANKER], max_length=RERANK_MAX_LENGTH,
                                          device=RERANKER_DEVICE)
        return self._reranker

    def _rerank(self, query: str, results: list[tuple[Document, float]],
                top_n: int) -> list[tuple[Document, float]]:
        """Preuređuje kandidate cross-encoderom; skor = sigmoid relevantnosti u [0, 1]."""
        if RERANKER == "none" or not results:
            return results[:top_n]
        pairs = [(query, doc.page_content) for doc, _ in results]
        scores = self._get_reranker().predict(pairs, batch_size=16, show_progress_bar=False)
        ranked = sorted(zip(results, scores), key=lambda x: -float(x[1]))
        return [(doc, float(score)) for (doc, _), score in ranked[:top_n]]

    def _candidates(self, query: str, alpha: float, vectorstore: Chroma, bm25_idx: BM25Okapi,
                    bm25_docs: list[Document], n: int, query_en: str | None) -> list[tuple[Document, float]]:
        """Kandidati iz fuzije; uz QUERY_TRANSLATE i PROGRAM_FILTER dodaju se i spajaju dodatne liste."""
        def search(q: str, a: float) -> list[tuple[Document, float]]:
            return hybrid_search(query=q, vectorstore=vectorstore, bm25_index=bm25_idx, bm25_docs=bm25_docs,
                                 top_k=n, alpha=a, similarity_threshold=self.similarity_threshold)

        results = search(query, alpha)
        extra = []
        if query_en:
            extra.append(search(query_en, self.alpha))
        program, cycle = detect_scope(query) if PROGRAM_FILTER != "off" else ("", "")
        if program or cycle:
            where = [{"program": program}] if program else []
            if cycle and program != "Dentistry":
                where.append({"cycle": cycle})
            flt = where[0] if len(where) == 1 else {"$and": where}
            extra.append([(d, 0.0) for d in vectorstore.similarity_search(query, k=n, filter=flt)])
            scores = bm25_idx.get_scores(tokenize(query, BM25_TOKENIZER))
            idx = [i for i, d in enumerate(bm25_docs) if _in_scope(d, program, cycle)
                   and (not program or d.metadata.get("program") == program) and scores[i] > 0]
            extra.append([(bm25_docs[i], float(scores[i]))
                          for i in sorted(idx, key=lambda i: -scores[i])[:n]])
        if extra:
            results = rrf_merge([results, *extra])
        if PROGRAM_FILTER == "filter" and (program or cycle):
            results = [(d, s) for d, s in results if _in_scope(d, program, cycle)]
        return results[:n]

    def _retrieve_naive(self, query: str, alpha: float, query_en: str | None = None) -> list[tuple[Document, float]]:
        bm25_idx, bm25_docs = self._get_bm25_naive()
        results = self._candidates(query, alpha, self._get_naive_vs(), bm25_idx, bm25_docs,
                                   RERANK_CANDIDATES if RERANKER != "none" else self.top_k, query_en)
        return self._rerank(query, results, self.top_k)

    def _retrieve_parent(self, query: str, alpha: float, query_en: str | None = None) -> list[tuple[Document, float]]:
        """Pretražuje child chunkove, vraća odgovarajuće parent dokumente."""
        bm25_idx, bm25_docs = self._get_bm25_child()
        child_results = self._candidates(query, alpha, self._get_child_vs(), bm25_idx, bm25_docs,
                                         RERANK_CANDIDATES if RERANKER != "none" else self.top_k * 2, query_en)
        child_results = self._rerank(query, child_results, len(child_results))

        if not child_results:
            return []

        top_score = child_results[0][1]

        # Skor svakog parenta iz skorova njegove djece (redoslijed prvog pojavljivanja čuva se kod jednakih)
        parent_scores: dict[str, list[float]] = {}
        for doc, score in child_results:
            pid = doc.metadata.get("parent_id")
            if pid:
                parent_scores.setdefault(pid, []).append(float(score))
        if PARENT_SCORE == "sum":
            scored = [(pid, sum(v)) for pid, v in parent_scores.items()]
        elif PARENT_SCORE == "max":
            scored = [(pid, max(v)) for pid, v in parent_scores.items()]
        else:  # "top" — ponašanje iz rada
            scored = [(pid, top_score) for pid in parent_scores]
        if PARENT_SCORE != "top":
            scored.sort(key=lambda x: -x[1])  # stabilno: jednaki zadržavaju redoslijed
        scored = scored[: self.top_k]

        # Dohvati parent sadržaje
        if not self._parent_map:
            self._parent_map = {p["id"]: p for p in self._get_parent_docs()}
        result_docs: list[tuple[Document, float]] = []
        for pid, score in scored:
            entry = self._parent_map.get(pid)
            if entry:
                metadata = dict(entry.get("metadata", {"source": "IBU"}))
                metadata["parent_id"] = pid
                result_docs.append((
                    Document(
                        page_content=entry["content"],
                        metadata=metadata,
                    ),
                    score,
                ))
        return result_docs

    def _routed(self, question: str) -> tuple[bool, float]:
        """(je li upit engleski i rutiran, alpha za pretragu)."""
        is_en = LANG_ROUTING == "on" and detect_language(question) == "en"
        return is_en, (1.0 if is_en else self.alpha)

    def retrieve(self, query: str, query_en: str | None = None) -> list[tuple[Document, float]]:
        _, alpha = self._routed(query)
        if self.rag_type == "parent":
            results = self._retrieve_parent(query, alpha, query_en)
        else:
            results = self._retrieve_naive(query, alpha, query_en)
        # Odbijanje na skoru rerankera (prazna lista → fallback poruka u query())
        if (REFUSAL_MODE == "reranker_threshold" and RERANKER != "none" and results
                and results[0][1] < REFUSAL_THRESHOLD):
            return []
        return results

    def correct_and_retrieve(
        self, question: str
    ) -> tuple[list[tuple[Document, float]], str, list]:
        """Fuzzy korekcija (ako je uključena) + pretraga. Bez LLM poziva."""
        is_en, _ = self._routed(question)
        # Vokabular korekcije je mješavina bs/en; engleski upit se ne "ispravlja"
        if self.use_query_correction and not is_en:
            corrected, corrections = self._query_processor.correct(question)
        else:
            corrected, corrections = question, []
        query_en = self.translate_to_english(question) if QUERY_TRANSLATE == "on" and not is_en else None
        return self.retrieve(corrected, query_en), corrected, corrections

    # ── LLM pomoć za upit (prevod, prepisivanje follow-up pitanja) ─────────────

    def _aux_llm(self, system: str, user: str) -> str:
        """Kratak LLM poziv za obradu upita; pri grešci vraća prazan string (pretraga ide bez toga)."""
        try:
            response = self._invoke_with_timeout([SystemMessage(content=system), HumanMessage(content=user)])
            text = response.content
            if isinstance(text, list):
                text = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in text
                               if not isinstance(p, dict) or p.get("type", "text") == "text")
            return " ".join(str(text).split()).strip().strip('"')
        except Exception as e:
            print(f"[RAG] Pomoćni LLM poziv nije uspio: {str(e)[:120]}")
            self._llm = None
            return ""

    def translate_to_english(self, question: str) -> str | None:
        if question not in self._translations:
            self._translations[question] = self._aux_llm(
                "Translate the student's question from Bosnian to English. Keep names of study programmes, "
                "courses, codes and numbers unchanged. Output only the translated question.", question)
        return self._translations[question] or None

    def contextualize(self, question: str, history: list[dict] | None) -> str:
        """Follow-up pitanje → samostalno pitanje na osnovu zadnjih poruka (QUERY_REWRITE=on)."""
        # Samo pitanja koja zavise od razgovora ("A za master?", "taj predmet") — samostalna pitanja bi
        # LLM inače "dopunio" izmišljenim kontekstom (uočeno u provjeri aplikacije 2026-12-06)
        if QUERY_REWRITE != "on" or not history or not is_followup(question):
            return question
        convo = "\n".join(f"{'Student' if m['role'] == 'user' else 'Asistent'}: {m['content'][:600]}"
                           for m in history[-4:])
        rewritten = self._aux_llm(
            "Prepiši POSLJEDNJE pitanje studenta tako da bude razumljivo samo za sebe: dopuni ga programom, "
            "ciklusom studija, predmetom ili temom iz razgovora. Dodaj SAMO ono što je zaista rečeno u "
            "razgovoru — ništa ne izmišljaj. Ako je pitanje već razumljivo samo za sebe, vrati ga "
            "nepromijenjeno. Ne odgovaraj na pitanje. Zadrži jezik posljednjeg pitanja. "
            "Vrati samo prepisano pitanje.",
            f"Razgovor:\n{convo}\n\nPosljednje pitanje: {question}")
        return rewritten or question

    # ── Kontekst ──────────────────────────────────────────────────────────────

    def build_context(self, docs_with_scores: list[tuple[Document, float]]) -> str:
        if not docs_with_scores:
            return ""
        if PROMPT_VERSION == "v2":
            return "\n\n---\n\n".join(
                f"[{i}] {source_label(doc)}\n{doc.page_content}"
                for i, (doc, _) in enumerate(docs_with_scores, 1)
            )
        parts = []
        for i, (doc, _) in enumerate(docs_with_scores, 1):
            src = doc.metadata.get("source", "IBU")
            cat = doc.metadata.get("category", "")
            parts.append(f"[{i}. Izvor: {src} | Kategorija: {cat}]\n{doc.page_content}")
        return "\n\n---\n\n".join(parts)

    def _invoke_with_timeout(self, messages):
        """LLM poziv s tvrdim vremenskim limitom (timeout opcije SDK-ova nisu pouzdane)."""
        # Daemon nit: zaglavljeni poziv ne blokira izlazak iz programa
        llm, box = self._get_llm(), {}

        def run():
            try:
                box["response"] = llm.invoke(messages)
            except Exception as e:  # proslijedi grešku pozivaocu
                box["error"] = e

        worker = threading.Thread(target=run, daemon=True)
        worker.start()
        worker.join(LLM_TIMEOUT)
        if worker.is_alive():
            raise TimeoutError(f"LLM timeout nakon {LLM_TIMEOUT:.0f}s (timed out)")
        if "error" in box:
            raise box["error"]
        return box["response"]

    # ── Glavni query ──────────────────────────────────────────────────────────

    def query(self, question: str, history: list[dict] | None = None) -> RAGResult:
        start = time.time()

        # Follow-up pitanje ("a za drugi ciklus?") → samostalno pitanje za pretragu i LLM
        standalone = self.contextualize(question, history)
        rewritten = standalone if standalone != question else ""
        corrected_question, corrections = standalone, []
        try:
            results, corrected_question, corrections = self.correct_and_retrieve(standalone)
        except Exception as e:
            print(f"[RAG] Retrieval greška: {e}")
            results = []
        if corrections:
            print(f"[QueryProcessor] Korekcije: {corrections}")
        retrieval_time = round(time.time() - start, 3)
        generation_time = 0.0
        token_source = "local_estimate"
        error = ""

        fallback = len(results) == 0
        top_score = results[0][1] if results else 0.0
        context = self.build_context(results)

        source_docs = [
            {
                "source": doc.metadata.get("source", ""),
                "label": source_label(doc),
                "category": doc.metadata.get("category") or doc.metadata.get("doc_type", ""),
                "score": round(float(score), 4),
                "type": doc.metadata.get("type", ""),
                "doc_id": doc_key(doc),
            }
            for doc, score in results
        ]

        system_prompt = SYSTEM_PROMPT_V2 if PROMPT_VERSION == "v2" else SYSTEM_PROMPT
        if fallback:
            if PROMPT_VERSION == "v2":
                answer = REFUSAL_EN if detect_language(question) == "en" else REFUSAL_BS
            else:
                answer = (
                    "Nažalost, nemam relevantnu informaciju u bazi znanja za ovo pitanje. "
                    "Molim kontaktirajte studentsku službu: studentskasluzba@ibu.edu.ba "
                    "ili tel: +387 33 944 400."
                )
            prompt_tokens = count_tokens(system_prompt + question, self.model)
            completion_tokens = count_tokens(answer, self.model)
        else:
            label = "Izvori" if PROMPT_VERSION == "v2" else "Kontekst"
            user_message = f"{label}:\n{context}\n\nPitanje studenta: {question}"
            if rewritten:
                user_message += f"\n(Pitanje u kontekstu razgovora: {rewritten})"
            if PROMPT_VERSION == "v2":
                # Eksplicitno, jer modeli (npr. gpt-oss) uz bosanske izvore znaju odgovoriti na bosanskom
                lang = "engleskom (English)" if detect_language(question) == "en" else "bosanskom"
                user_message += f"\n\nOdgovori na {lang} jeziku."
            prompt_tokens = count_tokens(system_prompt + user_message, self.model)

            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_message),
            ]
            completion_tokens = None
            llm_start = time.time()
            try:
                response = self._invoke_with_timeout(messages)
                generation_time = round(time.time() - llm_start, 3)
                answer = response.content
                if isinstance(answer, list):
                    # Noviji (thinking) modeli vraćaju listu dijelova — zadrži samo tekst
                    answer = "".join(
                        p.get("text", "") if isinstance(p, dict) else str(p)
                        for p in answer
                        if not isinstance(p, dict) or p.get("type", "text") == "text"
                    )
                # gpt-oss ponekad citira svojim formatom "【1†L1-L5】" — svodi se na [1] (prompt v2)
                answer = re.sub(r"【(\d+)†[^】]*】", r"[\1]", answer)
                # Mjerodavni brojevi tokena dolaze od samog API-ja
                usage = getattr(response, "usage_metadata", None) or {}
                if usage.get("input_tokens") and usage.get("output_tokens") is not None:
                    prompt_tokens = int(usage["input_tokens"])
                    completion_tokens = int(usage["output_tokens"])
                    token_source = "api"
            except Exception as e:
                generation_time = round(time.time() - llm_start, 3)
                err = str(e)
                error = err[:300]
                if "API_KEY_INVALID" in err or "API key expired" in err:
                    answer = f"⚠️ **API ključ za {self.model.upper()} je istekao ili nevažeći.** Generiši novi na https://aistudio.google.com/app/apikey i ažuriraj `.env` fajl."
                elif "429" in err or "RESOURCE_EXHAUSTED" in err:
                    answer = (
                        f"⚠️ **API limit dostignut za {self.model.upper()} model.** "
                        "Sačekaj nekoliko minuta i pokušaj ponovo, ili prebaci na drugi model u Research Panelu."
                    )
                elif "401" in err or "API_KEY" in err.upper():
                    answer = f"⚠️ **Neispravan API ključ za {self.model.upper()}.** Provjeri `.env` fajl."
                else:
                    answer = f"⚠️ **Greška pri pozivu modela:** {err[:200]}"
                self._llm = None  # Reset da se reinicijalizira pri sljedećem pozivu
            if completion_tokens is None:
                completion_tokens = count_tokens(answer, self.model)

        elapsed = round(time.time() - start, 3)
        model_display = MODEL_NAMES[self.model]

        return RAGResult(
            answer=answer,
            response_time=elapsed,
            retrieved_chunks=len(results),
            top_similarity_score=round(float(top_score), 4),
            source_documents=source_docs,
            fallback_used=fallback,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            model_name=model_display,
            rag_type=self.rag_type,
            alpha=self.alpha,
            # Brzina generisanja mjeri se samo na LLM pozivu (bez pretrage)
            tokens_per_second=estimate_tokens_per_second(completion_tokens, generation_time),
            query_corrections=corrections,
            corrected_query=corrected_question,
            retrieved_ids=[doc_key(doc) for doc, _ in results],
            retrieval_time=retrieval_time,
            generation_time=generation_time,
            token_source=token_source,
            error=error,
            rewritten_query=rewritten,
        )
