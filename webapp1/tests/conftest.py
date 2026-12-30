"""
Test setup: a throwaway SQLite database, dev login enabled, and a fake chat backend
(no LLM calls). Environment variables must be set before webapp1 modules are imported.
"""

import json
import os
import re
import tempfile

_TMP = tempfile.mkdtemp(prefix="ibu-webapp1-test-")
# TEST_DATABASE_URL lets the suite run against PostgreSQL; default is a throwaway SQLite file.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_TMP}/test.db")
# kb/manifest.json stand-in: one document has an official link, the other (like the curricula) has none
TEST_DOC_URL = "https://drive.google.com/file/d/TESTID/view"
with open(f"{_TMP}/manifest.json", "w", encoding="utf-8") as _f:
    json.dump({"documents": [{"filename": "Pravila studiranja za prvi ciklus.pdf", "url": TEST_DOC_URL}],
               "local": [{"filename": "IBU_Studentski_vodic.pdf", "url": None}]}, _f)
os.environ.update({
    "KB_MANIFEST_PATH": f"{_TMP}/manifest.json",
    "APP_ENV": "test",
    "DEV_LOGIN_ENABLED": "true",
    "ADMIN_EMAILS": "admin@ibu.edu.ba",
    "SESSION_SECRET": "test-secret-" + "x" * 32,
    "GOOGLE_CLIENT_ID": "",
    "MIN_SECONDS_BETWEEN_QUESTIONS": "0",
    "PILOT_CONFIG_ID": "test-config",
    "SCENARIOS_ENABLED": "true",   # most flow tests cover scenario mode; see client_noscen for one-chat mode
    "QUESTIONNAIRE_MIN_FEEDBACK": "2",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from webapp1.chat_service import ChatOutcome  # noqa: E402
from webapp1.config import get_settings  # noqa: E402
from webapp1.db import Base, engine  # noqa: E402
from webapp1.main import create_app  # noqa: E402

FAKE_CONFIG = {
    "model_key": "groq", "model_name": "fake-model", "rag_type": "naive", "alpha": 0.5, "top_k": 5,
    "similarity_threshold": 0.3, "query_correction": True, "uncertain_answers": False,
    "prompt_version": "p1", "kb_version": "k1",
}


class FakeBackend:
    """Deterministic stand-in for RagChatBackend."""

    def __init__(self):
        self.calls = []

    def config_values(self) -> dict:
        return dict(FAKE_CONFIG)

    def answer(self, question: str, ground_truth: dict | None, history: list[dict] | None = None) -> ChatOutcome:
        self.calls.append((question, ground_truth))
        self.histories = getattr(self, "histories", []) + [history]
        refused = "parking" in question.lower()
        answer = ("Nažalost, nemam tu informaciju u bazi." if refused
                  else "Čas traje **45 minuta**. <script>alert(1)</script>")
        relevant = bool(ground_truth and ground_truth.get("answerable"))
        fields = {
            "corrected_query": question, "query_corrections": [], "answer": answer, "fallback_used": False,
            "refused": refused, "retrieved_chunks": 2, "top_score": 0.9, "latency_s": 0.5,
            "retrieval_time_s": 0.03, "generation_time_s": 0.47, "prompt_tokens": 100, "completion_tokens": 20,
            "token_source": "api", "tokens_per_second": 42.0, "error": None,
        }
        if relevant:
            fields.update(hit_at_1=True, hit_at_3=True, hit_at_5=True, reciprocal_rank=1.0)
        retrievals = [
            {"rank": 1, "doc_key": "Pravila studiranja za prvi ciklus.pdf#p5", "source": "x", "score": 0.9,
             "is_relevant": True if relevant else None},
            {"rank": 2, "doc_key": "IBU_Studentski_vodic.pdf#p2", "source": "y", "score": 0.5,
             "is_relevant": False if relevant else None},
        ]
        return ChatOutcome(answer=answer, fields=fields, retrievals=retrievals,
                           sources=["Pravila studiranja za prvi ciklus, str. 6"])


@pytest.fixture
def backend():
    return FakeBackend()


@pytest.fixture
def client(backend):
    Base.metadata.drop_all(engine)
    app = create_app(get_settings(), backend=backend, load_backend=False)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def client_noscen(backend):
    """App in one-chat mode (no scenarios), as configured for the pilot."""
    Base.metadata.drop_all(engine)
    settings = get_settings().model_copy(update={"scenarios_enabled": False})
    app = create_app(settings, backend=backend, load_backend=False)
    with TestClient(app) as c:
        yield c


def csrf_of(client: TestClient, path: str = "/dashboard") -> str:
    html = client.get(path).text
    m = re.search(r'name="csrf-token" content="([^"]+)"', html)
    assert m, f"no CSRF meta tag on {path}"
    return m.group(1)


def login(client: TestClient, email: str, consent: bool = True):
    r = client.post("/auth/dev-login", data={"email": email, "name": "Test Student"}, follow_redirects=False)
    if consent and r.status_code == 303 and r.headers["location"] == "/consent":
        token = csrf_of(client, "/consent")
        r = client.post("/consent", data={"decision": "accept", "csrf_token": token}, follow_redirects=False)
    return r
