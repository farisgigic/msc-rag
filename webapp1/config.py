"""
Settings for the student testing web app (see IMPLEMENTATION_ROADMAP.md, Section 16.4).

All values come from environment variables or webapp1/.env. API keys for the LLMs stay in
chatbot/.env, which rag_engine.py loads itself.
"""

from functools import lru_cache
from pathlib import Path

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
    # When the strict prompt refuses but chunks were retrieved, ask once more for a clearly labelled
    # best-effort estimate based only on the retrieved context. Off = the paper's behaviour.
    pilot_uncertain_answers: bool = False

    # ── Limits (roadmap Sections 8 and 15) ──
    max_question_chars: int = 1000
    min_seconds_between_questions: float = 5.0
    max_questions_per_day: int = 60
    daily_token_budget: int = 150_000                    # across all users; Groq free tier ≈ 200k/day
    scenarios_enabled: bool = False                      # off: one free chat; on: assigned scenario tasks
    scenarios_per_student: int = 7                       # 6 answerable + 1 unanswerable
    questionnaire_min_feedback: int = 5                  # scenarios off: rated answers before the questionnaire

    # ── Retrieval pipeline of the kb/ index (must match how it was built; chatbot/.env is never used for these) ──
    # The index in kb/ is the paper's MiniLM build; chatbot/'s own defaults (bge-m3 + reranker) would not fit it.
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    rag_profile: str = "paper"

    # ── Paths ──
    chroma_path: str = str(KB_DIR / "chroma_db")
    parent_store_path: str = str(KB_DIR / "parent_docs_store")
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
