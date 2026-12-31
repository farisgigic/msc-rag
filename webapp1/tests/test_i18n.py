"""Interface language (bs | en): switch, translated pages, questionnaire language, and no untranslated keys."""

import re
from pathlib import Path

from sqlalchemy import select

from webapp1.db import SessionLocal
from webapp1.i18n import EN
from webapp1.models import QuestionnaireResponse
from webapp1.tests.conftest import csrf_of, login
from webapp1.tests.test_flow import PROFILE, STUDENT, _chat

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"


def test_every_template_string_has_a_translation():
    keys = set()
    for f in TEMPLATES.glob("*.html"):
        text = f.read_text(encoding="utf-8")
        keys |= set(re.findall(r'_\("((?:[^"\\]|\\.)*)"\)', text)) | set(re.findall(r"_\('((?:[^'\\]|\\.)*)'\)", text))
    assert keys and sorted(k for k in keys if k not in EN) == []


def test_language_switch(client):
    r = client.get("/lang/en?next=/privacy", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/privacy" and client.cookies["lang"] == "en"
    page = client.get("/").text
    assert '<html lang="en">' in page and "Sign in with your student Google account" in page
    assert "For official information, contact" in page and 'Student Services</a>' in page
    privacy = client.get("/privacy").text
    assert "Study information and consent" in privacy and "← Back" in privacy
    login(client, STUDENT)
    chat = client.get("/chat").text
    assert "Rate the answer" in chat and '"searching": "Searching the documents"' in chat
    assert "Open chat" in client.get("/dashboard").text
    assert client.post("/api/chat", json={"question": "x"}).json()["detail"].startswith("Invalid security token")
    for bad in ("//evil.example", "https://evil.example", "/\\evil.example"):
        assert client.get(f"/lang/bs?next={bad}", follow_redirects=False).headers["location"] == "/"
    assert client.get("/lang/de", follow_redirects=False).status_code == 404
    assert "Otvori chat" in client.get("/dashboard").text  # back to Bosnian


def test_error_page_translated(client):
    client.get("/lang/en")
    login(client, STUDENT)
    assert "Page not found." in client.get("/scenarios/999999").text


def test_questionnaire_in_english(client_noscen):
    client = client_noscen
    client.get("/lang/en")
    login(client, STUDENT)
    token = csrf_of(client, "/chat")
    for q in ("Koliko traje jedan čas na bachelor studiju?", "Koja je cijena diplome za prvi ciklus?"):
        iid = _chat(client, q, token=token).json()["interaction_id"]
        client.post("/api/feedback", json={"interaction_id": iid, "resolved": "yes", "correct": "yes",
                                           "alternative": "student_services"}, headers={"X-CSRF-Token": token})
    token = csrf_of(client, "/questionnaire")
    page = client.get("/questionnaire").text
    assert "I thought the system was easy to use." in page and "Which study cycle are you in?" in page
    form = {f"sus{i}": "4" for i in range(1, 11)} | {"satisfaction": "5", "csrf_token": token}
    assert "Please answer the question: Which study cycle are you in?" in client.post("/questionnaire", data=form).text
    assert client.post("/questionnaire", data=form | PROFILE, follow_redirects=False).status_code == 303
    with SessionLocal() as db:
        assert db.scalar(select(QuestionnaireResponse)).answers["ui_lang"] == "en"
