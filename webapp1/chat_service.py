"""
Adapter between the web app and the existing RAG pipeline (roadmap Section 5.2).

chatbot/rag_engine.py is imported unchanged. One RAGEngine is created per pilot configuration,
warmed up at startup, and called from FastAPI's thread pool (sync endpoints).
"""

import copy
import json
import os
import re
import sys
import time
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from sqlalchemy.orm import Session

from webapp1.config import CHATBOT_DIR, Settings
from webapp1.models import SystemConfig
from webapp1.query_glossary import GLOSSARY, expand_query
from webapp1.research import is_refusal, is_relevant, kb_fingerprint, rank_metrics, short_hash

# Second-pass prompt for uncertain answers (roadmap extension, 24 Nov 2026)
UNCERTAIN_PROMPT = """Ti si AI asistent Internacionalnog Burch Univerziteta (IBU). U priloženom kontekstu iz zvaničnih
dokumenata nema direktnog odgovora na pitanje studenta. Tvoj zadatak je da, ako je moguće, daš NAJBOLJU PROCJENU.

PRAVILA:
1. Koristi ISKLJUČIVO informacije iz priloženog konteksta. Ne koristi opće znanje i ne pretpostavljaj ništa izvan konteksta.
2. Procjenu daj samo ako kontekst sadrži usko povezane informacije (npr. isto pravilo za drugi ciklus studija, opći princip
   ili srodnu proceduru). Za svaku tvrdnju navedi iz kojeg dokumenta potiče.
3. Objasni u jednoj rečenici zašto je to samo procjena (npr. „pravilo je navedeno za drugi ciklus, ne za prvi“).
4. Nikad ne navodi brojeve, rokove, iznose, kontakte ili procedure koji nisu doslovno u kontekstu.
5. Ako kontekst ne sadrži ništa što je povezano s pitanjem, odgovori samo: NEMA_POVEZANIH_INFORMACIJA
6. Odgovaraj kratko, na istom jeziku na kojem je postavljeno pitanje.
7. U posljednjem redu napiši samo IZVORI: i redne brojeve dijelova konteksta koje si koristio (npr. IZVORI: 2, 7).
"""
NO_RELATED_INFO = "NEMA_POVEZANIH_INFORMACIJA"
SOURCES_LINE_RE = re.compile(r"\n?[ \t*_]*IZVORI:[ \t*_]*([\d,; \t]*)[ \t*_.]*$", re.IGNORECASE)
UNCERTAIN_NOTE = ("> ⚠️ **Nesiguran odgovor (procjena).** U dokumentima nema direktnog odgovora na ovo pitanje. "
                  "Ovo je procjena na osnovu srodnih pravila i može biti netačna — za sigurnu informaciju obratite se "
                  "Studentskoj službi (studentskasluzba@ibu.edu.ba).\n\n")

USER_ERROR_MESSAGE = ("Došlo je do greške pri generisanju odgovora. Pokušajte ponovo za nekoliko "
                      "trenutaka. Ako se greška ponavlja, kontaktirajte istraživača.")


@dataclass
class ChatOutcome:
    """Everything the web layer stores about one answered question."""
    answer: str
    fields: dict                                   # columns for Interaction
    retrievals: list[dict] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    related: list[str] = field(default_factory=list)  # "might help" documents shown with a refusal


class ChatBackend(Protocol):
    def config_values(self) -> dict: ...
    def answer(self, question: str, ground_truth: dict | None,
               history: list[dict] | None = None) -> ChatOutcome: ...


class RagChatBackend:
    """Wraps RAGEngine for one frozen configuration."""

    def __init__(self, settings: Settings):
        # rag_engine reads these at import time and imports its siblings as top-level modules.
        # Absolute paths first, so a relative CHROMA_PATH in chatbot/.env cannot point elsewhere.
        os.environ["CHROMA_PATH"] = settings.chroma_path
        os.environ["PARENT_STORE_PATH"] = settings.parent_store_path
        # Pinned to the kb/ index; otherwise chatbot/.env (bge-m3, current profile) would apply.
        os.environ["EMBEDDING_MODEL"] = settings.embedding_model
        os.environ["RAG_PROFILE"] = settings.rag_profile
        # API keys live in chatbot/.env. rag_engine's own load_dotenv() finds that file only when the
        # process was started in a particular way, so load it explicitly (never overriding set variables).
        from dotenv import load_dotenv
        load_dotenv(CHATBOT_DIR / ".env", override=False)
        if str(CHATBOT_DIR) not in sys.path:
            sys.path.insert(0, str(CHATBOT_DIR))
        import query_processor  # noqa: E402
        import rag_engine  # noqa: E402  (chatbot/rag_engine.py, unchanged)

        # Module switches read at call time; RAG_PROFILE=paper would otherwise pin the paper's values
        query_processor.CORRECTION_MODE = settings.pilot_correction_mode
        rag_engine.BM25_TOKENIZER = settings.pilot_bm25_tokenizer   # before the BM25 index is loaded
        rag_engine.QUERY_TRANSLATE = "on" if settings.pilot_query_translate else "off"

        self._rag = rag_engine
        self.settings = settings
        engine_cls = _glossary_engine(rag_engine.RAGEngine) if settings.pilot_query_glossary else rag_engine.RAGEngine
        self.engine = engine_cls(
            model=settings.pilot_model, rag_type=settings.pilot_rag_type, alpha=settings.pilot_alpha,
            use_query_correction=settings.pilot_query_correction,
        )

    def warm_up(self) -> None:
        """Initialise lazily created members before concurrent requests arrive (no LLM call)."""
        self.engine.correct_and_retrieve("Kako prijaviti ispit?")
        self.engine._get_llm()  # creates the LangChain client only; no tokens are spent
        self._wide_engine()

    def _wide_engine(self):
        """The same engine with a larger top_k for the second pass. A shallow copy shares the loaded
        indexes, embeddings and LLM client, so it costs no extra memory once warm_up has run."""
        if getattr(self, "_wide", None) is None:
            wide = copy.copy(self.engine)
            wide.top_k = max(self.engine.top_k, self.settings.pilot_uncertain_top_k)
            self._wide = wide
        return self._wide

    def _system_prompt(self) -> str:
        """The prompt query() actually sends (v2 with citations in the current profile, v1 in the paper's)."""
        return self._rag.SYSTEM_PROMPT_V2 if self._rag.PROMPT_VERSION == "v2" else self._rag.SYSTEM_PROMPT

    def pipeline_values(self) -> dict:
        """Retrieval switches that are not columns of SystemConfig; hashed into prompt_version and named in
        the configuration id, so a pipeline change never mixes data with an earlier configuration."""
        r = self._rag
        return {"profile": self.settings.rag_profile, "embedding": r.EMBEDDING_MODEL, "fusion": r.FUSION,
                "reranker": r.RERANKER, "rerank_candidates": r.RERANK_CANDIDATES,
                "refusal": f"{r.REFUSAL_MODE}:{r.REFUSAL_THRESHOLD}", "lang_routing": r.LANG_ROUTING,
                "program_filter": r.PROGRAM_FILTER, "history_turns": self.settings.pilot_history_turns,
                "glossary": short_hash(json.dumps(GLOSSARY)) if self.settings.pilot_query_glossary else None}

    def config_values(self) -> dict:
        e = self.engine
        return {
            "model_key": e.model,
            "model_name": self._rag.MODEL_NAMES[e.model],
            "rag_type": e.rag_type,
            "alpha": float(e.alpha),
            "top_k": int(e.top_k),
            "similarity_threshold": float(e.similarity_threshold),
            "query_correction": bool(e.use_query_correction),
            "uncertain_answers": bool(self.settings.pilot_uncertain_answers),
            "prompt_version": short_hash(self._system_prompt() + (
                UNCERTAIN_PROMPT + f"top_k={self.settings.pilot_uncertain_top_k}"
                if self.settings.pilot_uncertain_answers else "") + (
                json.dumps(self.pipeline_values(), sort_keys=True) if self.settings.rag_profile != "paper" else "")),
            # parent_docs_store holds every chunk's text and metadata and is written only by ingest.py.
            # chroma_db is not hashed: ChromaDB rewrites its files whenever it opens them.
            "kb_version": kb_fingerprint(self.settings.parent_store_path),
        }

    def answer(self, question: str, ground_truth: dict | None,
               history: list[dict] | None = None) -> ChatOutcome:
        # A follow-up ("A za master?") becomes a standalone question once, here: retrieval, the strict answer
        # and the second pass then all use the same text (query() would otherwise rewrite it a second time).
        standalone = question
        if history and self.settings.pilot_history_turns > 0:
            standalone = self.engine.contextualize(question, history[-2 * self.settings.pilot_history_turns:])
        relevance, docs = None, None
        if ground_truth and ground_truth.get("answerable"):
            # Retrieval is deterministic: this is the same ranked list that query() will use
            docs, _, _ = self.engine.correct_and_retrieve(standalone)
            pre_ids = [self._rag.doc_key(d) for d, _ in docs]
            relevance = [is_relevant(d, ground_truth) for d, _ in docs]
        result = self.engine.query(standalone)
        if docs is not None and pre_ids != result.retrieved_ids:
            relevance = None  # should not happen; never use a different list
        outcome = outcome_from_result(result, relevance)
        outcome.fields["rewritten_query"] = standalone if standalone != question else None
        if self.settings.pilot_uncertain_answers and outcome.fields["refused"] and not result.error:
            self._uncertain_pass(standalone, outcome)
        if outcome.fields["refused"] and not result.error:
            add_related_docs(outcome, self.settings.pilot_related_docs)
        return outcome

    def _wide_retrieve(self, corrected_query: str) -> list:
        """Wider retrieval for the second pass, without the retrieval refusal threshold: a refusal by the
        reranker threshold returns no chunks at all, but the closest ones may still hold a related rule."""
        wide = self._wide_engine()
        _, alpha = wide._routed(corrected_query)
        if wide.rag_type == "parent":
            return wide._retrieve_parent(corrected_query, alpha)
        return wide._retrieve_naive(corrected_query, alpha)

    def _uncertain_pass(self, question: str, outcome: ChatOutcome) -> None:
        """Second, clearly labelled best-effort answer from a wider retrieved context."""
        from langchain_core.messages import HumanMessage, SystemMessage

        try:  # same corrected query and hybrid search, only more chunks; no LLM call
            docs = self._wide_retrieve(outcome.fields.get("corrected_query") or question)
        except Exception as exc:
            docs = []
            outcome.fields["extra_error"] = f"wide retrieval: {type(exc).__name__}: {exc}"[:300]
        if not docs:
            return
        outcome.fields["extra_retrievals"] = [
            {"rank": r, "doc_key": self._rag.doc_key(d), "score": s} for r, (d, s) in enumerate(docs, 1)]
        messages = [SystemMessage(content=UNCERTAIN_PROMPT),
                    HumanMessage(content=f"Kontekst:\n{self.engine.build_context(docs)}\n\nPitanje studenta: {question}")]
        start = time.time()
        try:
            response = self.engine._invoke_with_timeout(messages)  # same hard timeout as the main call
        except Exception as exc:
            outcome.fields["extra_error"] = f"{type(exc).__name__}: {exc}"[:300]
            outcome.fields["extra_time_s"] = round(time.time() - start, 3)
            return
        apply_uncertain_response(outcome, response, round(time.time() - start, 3))


def _glossary_engine(base):
    """RAGEngine whose retrieval also searches the rulebook terms for student wording (query_glossary).
    query() passes the original question to the LLM; only correct_and_retrieve() sees the expansion.
    A subclass, so the wide second-pass copy (copy.copy) keeps the behaviour."""
    class GlossaryRAGEngine(base):
        def correct_and_retrieve(self, question: str):
            return super().correct_and_retrieve(expand_query(question))
    return GlossaryRAGEngine


def _response_text(response) -> str:
    content = response.content
    if isinstance(content, list):  # thinking models return parts; keep the text parts only
        content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content
                          if not isinstance(p, dict) or p.get("type", "text") == "text")
    return str(content).strip()


def split_sources_line(text: str) -> tuple[str, list[int]]:
    """'…answer…\nIZVORI: 2, 7' → ('…answer…', [2, 7]). Without the line: (text, [])."""
    m = SOURCES_LINE_RE.search(text)
    if not m:
        return text, []
    return text[:m.start()].rstrip(), [int(n) for n in re.findall(r"\d+", m.group(1))]


def apply_uncertain_response(outcome: ChatOutcome, response, elapsed: float) -> None:
    """Record the second pass and, if it found related information, show it as a labelled estimate."""
    usage = getattr(response, "usage_metadata", None) or {}
    text, cited = split_sources_line(_response_text(response))
    outcome.fields.update(extra_prompt_tokens=usage.get("input_tokens"), extra_completion_tokens=usage.get("output_tokens"),
                          extra_time_s=elapsed, latency_s=round((outcome.fields.get("latency_s") or 0) + elapsed, 3))
    if not text or NO_RELATED_INFO in text or is_refusal(text):
        return  # nothing related in the context: the refusal stands
    outcome.fields.update(initial_answer=outcome.fields["answer"], answer=text, uncertain=True, refused=False)
    outcome.answer = UNCERTAIN_NOTE + text
    read = outcome.fields.get("extra_retrievals") or outcome.retrievals  # the list the second pass was given
    used = [r for r in read if r["rank"] in cited] or read  # no or invalid citation: everything it read
    outcome.sources = sorted({_pretty_source(r["doc_key"]) for r in used})


def add_related_docs(outcome: ChatOutcome, limit: int) -> None:
    """With a refusal, offer the closest documents (one page per document) as "might help" links."""
    if limit <= 0:
        return
    seen, related = set(), []
    for r in outcome.fields.get("extra_retrievals") or outcome.retrievals:
        name = unicodedata.normalize("NFC", r["doc_key"]).partition("#p")[0]
        if name not in seen:
            seen.add(name)
            related.append(_pretty_source(r["doc_key"]))
        if len(related) == limit:
            break
    outcome.related = related
    outcome.fields["related_docs"] = related or None


def displayed_answer(answer: str | None, error: str | None, uncertain: bool) -> str:
    """The text the student saw for a stored interaction (the same rules as RagChatBackend.answer)."""
    if error:
        return USER_ERROR_MESSAGE
    return (UNCERTAIN_NOTE if uncertain else "") + (answer or "")


def stored_sources(i) -> list[str]:
    """Source labels of a stored interaction; rows saved before the column existed are rebuilt from the
    retrievals (an estimate's cited subset was not stored then, so it shows none)."""
    if i.sources is not None:
        return list(i.sources)
    if i.refused or i.error or i.uncertain:
        return []
    return sorted({_pretty_source(r.doc_key) for r in i.retrievals})


def outcome_from_result(result, relevance: list[bool] | None) -> ChatOutcome:
    answer = USER_ERROR_MESSAGE if result.error else result.answer
    fields = {
        "corrected_query": result.corrected_query,
        "query_corrections": [list(p) for p in result.query_corrections],
        "answer": result.answer,               # stored as produced, including engine error text
        "fallback_used": result.fallback_used,
        "refused": is_refusal(result.answer) or result.fallback_used,
        "initial_refused": is_refusal(result.answer) or result.fallback_used,
        "uncertain": False,
        "retrieved_chunks": result.retrieved_chunks,
        "top_score": result.top_similarity_score,
        "latency_s": result.response_time,
        "retrieval_time_s": result.retrieval_time,
        "generation_time_s": result.generation_time,
        "prompt_tokens": result.prompt_tokens,
        "completion_tokens": result.completion_tokens,
        "token_source": result.token_source,
        "tokens_per_second": result.tokens_per_second,
        "error": result.error or None,
    }
    if relevance is not None:
        fields.update(rank_metrics(relevance))
    retrievals = []
    for rank, (doc_id, src) in enumerate(zip(result.retrieved_ids, result.source_documents), 1):
        retrievals.append({
            "rank": rank, "doc_key": doc_id, "source": src.get("source"), "score": src.get("score"),
            "is_relevant": relevance[rank - 1] if relevance is not None and rank <= len(relevance) else None,
        })
    # A refusal must not look like it was based on the listed documents
    sources = [] if fields["refused"] or result.error else sorted({_pretty_source(r["doc_key"]) for r in retrievals})
    return ChatOutcome(answer=answer, fields=fields, retrievals=retrievals, sources=sources)


def _pretty_source(doc_key: str) -> str:
    """'Pravila studiranja za prvi ciklus.pdf#p5' → 'Pravila studiranja za prvi ciklus, str. 6'."""
    name, _, page = unicodedata.normalize("NFC", doc_key).partition("#p")
    name = name.removesuffix(".pdf")
    return f"{name}, str. {int(page) + 1}" if page.isdigit() else name


@lru_cache(maxsize=4)
def _official_links(manifest_path: str, mtime: float) -> dict[str, str]:
    """File name → official ibu.edu.ba link, from kb/manifest.json (written by tools/sync_ibu_docs.py)."""
    data = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    links = {d["filename"]: d["url"] for d in data.get("documents", [])}
    links.update({f["filename"]: f["url"] for f in data.get("local", []) if f.get("url")})
    return {unicodedata.normalize("NFC", k): v for k, v in links.items()}


def source_links(sources: list[str], retrievals: list[dict], manifest_path: str) -> list[dict]:
    """[{label, url}] for the chat: url is the official document link, or None (e.g. curricula, not on the site)."""
    path = Path(manifest_path)
    links = _official_links(str(path), path.stat().st_mtime) if path.exists() else {}
    by_label = {}
    for r in retrievals:
        filename, _, page = unicodedata.normalize("NFC", r["doc_key"]).partition("#p")
        url = links.get(filename)
        if url and page.isdigit() and url.lower().endswith(".pdf"):
            url += f"#page={int(page) + 1}"  # direct PDF links open at the cited page (Drive cannot)
        by_label.setdefault(_pretty_source(r["doc_key"]), url)
    return [{"label": label, "url": by_label.get(label)} for label in sources]


def resolve_config_id(requested: str, values: dict, uncertain_top_k: int | None = None,
                      correction_mode: str = "legacy", bm25_tokenizer: str = "whitespace",
                      query_translate: bool = False, pipeline: dict | None = None) -> str:
    """'auto' → e.g. 'naive-a050-groq-fc-kb544029' (changes whenever the knowledge base changes).
    'fc' = the paper's fuzzy correction, 'fcc' = conservative correction, 'nofc' = none.
    '-stem' = stemmed BM25, '-tr' = also searched with an English translation.
    '-unc' = second pass over the main top_k chunks; '-unc12' = second pass over a wider top 12.
    pipeline (profile other than the paper's) adds e.g. '-bgem3-rr-gl' (embedding model, reranker on,
    query glossary on);
    the remaining switches are hashed into prompt_version."""
    if requested and requested != "auto":
        return requested
    fc = ("fcc" if correction_mode == "conservative" else "fc") if values["query_correction"] else "nofc"
    unc = ""
    if values.get("uncertain_answers"):
        wide = uncertain_top_k and uncertain_top_k > values["top_k"]
        unc = f"-unc{uncertain_top_k}" if wide else "-unc"
    extra = ("-stem" if bm25_tokenizer == "stemmed" else "") + ("-tr" if query_translate else "")
    if pipeline and pipeline.get("profile") != "paper":
        emb = re.sub(r"[^a-z0-9]", "", pipeline["embedding"].rsplit("/", 1)[-1].lower())[:8]
        extra += f"-{emb}" + ("-rr" if pipeline.get("reranker") not in (None, "none") else "")
        extra += "-gl" if pipeline.get("glossary") else ""
    return (f'{values["rag_type"]}-a{round(values["alpha"] * 100):03d}-{values["model_key"]}-{fc}{unc}{extra}'
            f'-kb{values["kb_version"][:6]}')


def sync_system_config(db: Session, config_id: str, values: dict) -> SystemConfig:
    """Insert the pilot configuration, or verify it is unchanged. A silent change would mix data."""
    row = db.get(SystemConfig, config_id)
    if row is None:
        row = SystemConfig(id=config_id, **values)
        db.add(row)
        db.commit()
        return row
    changed = {k: (getattr(row, k), v) for k, v in values.items() if getattr(row, k) != v}
    if changed:
        raise RuntimeError(
            f"Configuration '{config_id}' already exists with different values {changed}. "
            "Use a new PILOT_CONFIG_ID so data from the two configurations stay separate.")
    return row
