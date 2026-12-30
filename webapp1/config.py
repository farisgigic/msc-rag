"""
Settings for the student testing web app (see IMPLEMENTATION_ROADMAP.md, Section 16.4).

All values come from environment variables or webapp1/.env. API keys for the LLMs stay in
chatbot/.env, which rag_engine.py loads itself.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

WEBAPP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = WEBAPP_DIR.parent
CHATBOT_DIR = PROJECT_DIR / "chatbot"
KB_DIR = WEBAPP_DIR / "kb"  # own knowledge base, filled by tools/sync_ibu_docs.py (never chatbot/'s)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=WEBAPP_DIR / ".env", extra="ignore")

    # ── Runtime ──
    app_env: str = Field("development", description="development | test | production")
    public_base_url: str = "http://localhost:8001"
    database_url: str = f"sqlite:///{WEBAPP_DIR / 'dev.db'}"
    session_secret: str = "dev-only-change-me"           # signs the OAuth state cookie
    session_idle_minutes: int = 120
    session_max_days: int = 7

    # ── Google sign-in (roadmap Section 6) ──
    google_client_id: str = ""
    google_client_secret: str = ""
    allowed_student_domain: str = "stu.ibu.edu.ba"
    admin_emails: str = ""                               # comma-separated
    dev_login_enabled: bool = False                      # development only, never production

    # ── Consent (roadmap Section 15) ──
    consent_version: str = "draft-v2"
    consent_approved: bool = False                       # must be true in production

    # ── Pilot configuration (roadmap Section 19.2, item 3: still a decision) ──
    # Default = the paper's fixed configuration for Experiments B–D.
    # "auto" names the configuration from its values and the knowledge-base fingerprint, so rebuilding
    # the indexes with new documents automatically starts a new, separately tracked configuration.
    pilot_config_id: str = "auto"
    pilot_model: str = "groq"                            # groq | gemini
    pilot_rag_type: str = "naive"                        # naive | parent
    pilot_alpha: float = 0.5
    pilot_query_correction: bool = True
    # legacy = the paper's fuzzy correction (permutation scorer: "hocu" → "couch", "biro" → "boris");
    # conservative = chatbot/'s current mode (no permutations, no shortening, keeps known word forms).
    # The paper profile pins legacy inside query_processor, so the web app sets it explicitly.
    pilot_correction_mode: Literal["legacy", "conservative"] = "conservative"
    # BM25 tokens: whitespace = the paper's (no stemming: "pauze" ≠ "pauza"); stemmed = chatbot/'s current
    # (index rebuilt in memory at startup from the same chunks, no re-ingest).
    pilot_bm25_tokenizer: Literal["whitespace", "stemmed"] = "stemmed"
    # Also search with an English translation of a Bosnian question (one short extra LLM call per question):
    # helps the English-only MiniLM embeddings and the English curricula.
    pilot_query_translate: bool = False
    # When the strict prompt refuses but chunks were retrieved, ask once more for a clearly labelled
    # best-effort estimate based only on the retrieved context. Off = the paper's behaviour.
    pilot_uncertain_answers: bool = False
    # The second pass reads a wider retrieved list than the main answer (the main top_k often misses the
    # related rule). Part of the configuration id ('-unc12'), so a change starts a new configuration.
    pilot_uncertain_top_k: int = 12
    # When the final answer is a refusal, list up to this many closest documents as "might help" links (0 = off)
    pilot_related_docs: int = 3

    # ── Limits (roadmap Sections 8 and 15) ──
    max_question_chars: int = 1000
    min_seconds_between_questions: float = 5.0
    max_questions_per_day: int = 60
    daily_token_budget: int = 150_000                    # across all users; Groq free tier ≈ 200k/day
    scenarios_enabled: bool = False                      # off: one free chat; on: assigned scenario tasks
    scenarios_per_student: int = 7                       # 6 answerable + 1 unanswerable
    questionnaire_min_feedback: int = 5                  # scenarios off: rated answers before the questionnaire

    # Follow-up questions ("A za master?") are rewritten into standalone questions from the last turns of the
    # same chat (one short LLM call, only when the question looks like a follow-up). 0 = off.
    pilot_history_turns: int = 2
    # Add the rulebook terms for student wording to the search query ("midterm" → "parcijalni ispit");
    # webapp1/query_glossary.py. The LLM still receives the original question.
    pilot_query_glossary: bool = True

    # ── Retrieval pipeline of the kb/ index (must match how it was built; chatbot/.env is never used for these) ──
    # current = chatbot/'s optimised pipeline (structural chunks, stemmed BM25, RRF, bge-reranker-v2-m3,
    # language routing, query rewrite; chatbot/results/optimization_log.md). paper = the paper's pipeline,
    # which needs the MiniLM index in kb/chroma_db + kb/parent_docs_store.
    # Pipeline switches (RERANKER, RERANK_CANDIDATES, REFUSAL_THRESHOLD, ...) can be overridden by environment
    # variables of the same name; chatbot/settings.py reads them when RAG_PROFILE=current.
    embedding_model: str = "BAAI/bge-m3"
    rag_profile: str = "current"

    # ── Paths ──
    # bge-m3 + structural chunking build (tools/sync_ibu_docs.py); the paper's MiniLM build is kb/chroma_db
    chroma_path: str = str(KB_DIR / "chroma_bgem3")
    parent_store_path: str = str(KB_DIR / "store_bgem3")
    kb_manifest_path: str = str(KB_DIR / "manifest.json")  # filename → official ibu.edu.ba link
    eval_questions_path: str = str(CHATBOT_DIR / "data" / "eval_questions.json")
    scenario_tasks_path: str = str(WEBAPP_DIR / "data" / "scenario_tasks.json")

    @property
    def admin_email_set(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    def check_production_safety(self) -> None:
        """Refuse to start in production with unsafe settings."""
        if not self.is_production:
            return
        problems = []
        if self.dev_login_enabled:
            problems.append("DEV_LOGIN_ENABLED must be false")
        if not self.consent_approved:
            problems.append("CONSENT_APPROVED must be true (approved consent text)")
        if self.session_secret == "dev-only-change-me" or len(self.session_secret) < 32:
            problems.append("SESSION_SECRET must be a random string of 32+ characters")
        if not (self.google_client_id and self.google_client_secret):
            problems.append("GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET are required")
        if not self.admin_email_set:
            problems.append("ADMIN_EMAILS is empty")
        if not self.public_base_url.startswith("https://"):
            problems.append("PUBLIC_BASE_URL must use https")
        if problems:
            raise RuntimeError("Unsafe production configuration: " + "; ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()
