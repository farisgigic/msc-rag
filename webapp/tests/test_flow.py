"""End-to-end tests of the student and admin flows with the fake backend (roadmap Section 17)."""

import csv
import io
import uuid
import zipfile

from sqlalchemy import select

from webapp import points
from webapp.db import SessionLocal
from webapp.models import Feedback, Interaction, PointEvent, ScenarioAssignment, User
from webapp.tests.conftest import csrf_of, login

STUDENT = "ime.prezime@stu.ibu.edu.ba"
PROFILE = {"study_cycle": "bachelor", "ss_frequency": "1_2_semester", "ss_wait": "3plus_days", "preferred_lang": "bs",
           "would_use": "yes", "trust": "4"}
OTHER = "drugi.student@stu.ibu.edu.ba"
ADMIN = "admin@ibu.edu.ba"


def _chat(client, question, scenario_id=None, token=None):
    token = token or csrf_of(client, "/chat")
    return client.post("/api/chat", json={"question": question, "scenario_id": scenario_id},
                       headers={"X-CSRF-Token": token})


# ── Authentication and access control ──
def test_landing_is_public(client):
    r = client.get("/")
    assert r.status_code == 200 and "Prijava studentskim Google računom" in r.text


def test_language_switch(client):
    r = client.get("/lang/en?next=/privacy", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/privacy" and client.cookies["lang"] == "en"
    page = client.get("/").text
    assert '<html lang="en">' in page and "Sign in with your student Google account" in page
    assert "Study information and consent" in client.get("/privacy").text
    login(client, STUDENT)
    assert "Rate the answer" in client.get("/chat").text and "Open chat" in client.get("/dashboard").text
    assert client.post("/api/chat", json={"question": "x"}).json()["detail"].startswith("Invalid security token")
    for bad in ("//evil.example", "https://evil.example", "/\\evil.example"):
        assert client.get(f"/lang/bs?next={bad}", follow_redirects=False).headers["location"] == "/"
    assert client.get("/lang/de", follow_redirects=False).status_code == 404
    assert "Otvori chat" in client.get("/dashboard").text  # back to Bosnian


def test_questionnaire_in_english(client_noscen):
    client = client_noscen
    client.get("/lang/en")
    login(client, STUDENT)
    token = csrf_of(client, "/chat")
    for q in ("Koliko traje jedan čas na bachelor studiju?", "Koja je cijena diplome za prvi ciklus?"):
        iid = _chat(client, q, token=token).json()["interaction_id"]
        client.post("/api/feedback", json={"interaction_id": iid, "resolved": "yes", "correct": "yes", "alternative": "student_services"}, headers={"X-CSRF-Token": token})
    token = csrf_of(client, "/questionnaire")
    page = client.get("/questionnaire").text
    assert "I thought the system was easy to use." in page and "Which study cycle are you in?" in page
    form = {f"sus{i}": "4" for i in range(1, 11)} | {"satisfaction": "5", "csrf_token": token}
    assert "Please answer the question: Which study cycle are you in?" in client.post("/questionnaire", data=form).text
    assert client.post("/questionnaire", data=form | PROFILE, follow_redirects=False).status_code == 303
    with SessionLocal() as db:
        from webapp.models import QuestionnaireResponse
        assert db.scalar(select(QuestionnaireResponse)).answers["ui_lang"] == "en"


def test_gmail_rejected_server_side(client):
    r = client.post("/auth/dev-login", data={"email": "someone@gmail.com"}, follow_redirects=False)
    assert r.status_code == 303 and "wrong_domain" in r.headers["location"]
    assert "ibu_session" not in client.cookies
    with SessionLocal() as db:
        assert db.scalar(select(User).where(User.email == "someone@gmail.com")) is None


def test_protected_pages_redirect_and_api_401(client):
    for path in ("/dashboard", "/chat", "/consent"):
        r = client.get(path, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/"
    assert client.post("/api/chat", json={"question": "x"}).status_code == 401


def test_new_student_must_consent_first(client):
    r = login(client, STUDENT, consent=False)
    assert r.headers["location"] == "/consent"
    r = client.get("/dashboard", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/consent"
    token = csrf_of(client, "/consent")
    assert client.post("/api/chat", json={"question": "Koliko traje čas?"},
                       headers={"X-CSRF-Token": token}).status_code == 403
    with SessionLocal() as db:
        assert db.scalar(select(Interaction)) is None  # nothing logged before consent


def test_declining_consent_signs_out(client):
    login(client, STUDENT, consent=False)
    token = csrf_of(client, "/consent")
    r = client.post("/consent", data={"decision": "decline", "csrf_token": token}, follow_redirects=False)
    assert r.headers["location"].startswith("/?declined")
    assert client.get("/dashboard", follow_redirects=False).headers["location"] == "/"


def test_consent_awards_points_and_assigns_scenarios(client):
    r = login(client, STUDENT)
    assert r.headers["location"] == "/dashboard"
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == STUDENT))
        assert u.status == "consented" and points.total(db, u.id) == 10
        assigned = list(db.scalars(select(ScenarioAssignment).where(ScenarioAssignment.user_id == u.id)))
        assert len(assigned) == 7
        assert sum(1 for a in assigned if a.scenario_id.startswith("U")) == 1


def test_admin_area_is_404_for_students(client):
    login(client, STUDENT)
    for path in ("/admin", "/admin/students", "/admin/metrics", "/admin/exports"):
        assert client.get(path).status_code == 404
    token = csrf_of(client)
    assert client.post("/admin/exports/research.zip", data={"csrf_token": token}).status_code == 404


def test_csrf_required(client):
    login(client, STUDENT)
    assert client.post("/api/chat", json={"question": "Koliko traje jedan čas?"}).status_code == 403
    assert client.post("/api/chat", json={"question": "Koliko traje jedan čas?"},
                       headers={"X-CSRF-Token": "wrong"}).status_code == 403


def test_logout_revokes_session(client):
    login(client, STUDENT)
    client.post("/auth/logout")
    assert client.get("/dashboard", follow_redirects=False).headers["location"] == "/"


# ── Chat, feedback, scenarios, points ──
def test_chat_stores_interaction_and_sanitizes(client, backend):
    login(client, STUDENT)
    r = _chat(client, "Koliko traje jedan čas na bachelor studiju?")
    assert r.status_code == 200, r.text
    body = r.json()
    assert "<strong>45 minuta</strong>" in body["answer_html"]
    assert "<script>" not in body["answer_html"] and "&lt;script&gt;" in body["answer_html"]
    assert body["sources"] and body["points_awarded"] == 2 + 5  # question + first session of the day
    with SessionLocal() as db:
        i = db.get(Interaction, __import__("uuid").UUID(body["interaction_id"]))
        assert i.config_id == "test-config" and i.prompt_tokens == 100 and len(i.retrievals) == 2
        assert i.scenario_id is None and i.hit_at_5 is None


def test_question_validity_and_daily_session_points(client):
    login(client, STUDENT)
    token = csrf_of(client, "/chat")
    assert _chat(client, "Koliko traje jedan čas na bachelor studiju?", token=token).json()["points_awarded"] == 7
    # near-duplicate and too-short questions are answered but earn no points
    assert _chat(client, "Koliko traje jedan čas na bachelor studiju??", token=token).json()["points_awarded"] == 0
    assert _chat(client, "čas?", token=token).json()["points_awarded"] == 0


def test_question_length_limit(client):
    login(client, STUDENT)
    assert _chat(client, "a" * 1001).status_code == 422


def test_scenario_flow_and_feedback(client, backend):
    login(client, STUDENT)
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == STUDENT))
        sid = db.scalar(select(ScenarioAssignment.scenario_id).where(
            ScenarioAssignment.user_id == u.id, ScenarioAssignment.scenario_id.like("P%")).limit(1))
    assert client.get(f"/scenarios/{sid}").status_code == 200
    body = _chat(client, "Koliko dugo traje predavanje i odmor između časova?", scenario_id=sid).json()
    assert backend.calls[-1][1]["answerable"] is True  # ground truth was passed to the backend
    token = csrf_of(client, "/chat")
    r = client.post("/api/feedback", json={"interaction_id": body["interaction_id"], "resolved": "no",
                                           "correct": "no", "issues": ["off_topic"], "alternative": "none"}, headers={"X-CSRF-Token": token})
    assert r.status_code == 200 and r.json() == {"ok": True, "points_awarded": 3 + 15, "scenario_completed": True}
    # second feedback on the same answer is rejected
    r = client.post("/api/feedback", json={"interaction_id": body["interaction_id"], "resolved": "yes", "correct": "yes", "alternative": "student_services"},
                    headers={"X-CSRF-Token": token})
    assert r.status_code == 409
    with SessionLocal() as db:
        i = db.scalar(select(Interaction).where(Interaction.scenario_id == sid))
        assert i.hit_at_5 is True and i.reciprocal_rank == 1.0


def test_feedback_points_do_not_depend_on_rating(client):
    login(client, STUDENT)
    token = csrf_of(client, "/chat")
    a = _chat(client, "Koliko traje jedan čas na bachelor studiju?", token=token).json()["interaction_id"]
    b = _chat(client, "Koja je cijena diplome za prvi ciklus?", token=token).json()["interaction_id"]
    ra = client.post("/api/feedback", json={"interaction_id": a, "resolved": "yes", "correct": "yes", "alternative": "student_services"}, headers={"X-CSRF-Token": token})
    rb = client.post("/api/feedback", json={"interaction_id": b, "resolved": "no", "correct": "no", "issues": ["wrong_info"],
                                             "alternative": "none"}, headers={"X-CSRF-Token": token})
    assert ra.json()["points_awarded"] == rb.json()["points_awarded"] == 3


def test_feedback_requires_research_answers(client):
    login(client, STUDENT)
    token = csrf_of(client, "/chat")
    iid = _chat(client, "Koliko traje jedan čas na bachelor studiju?", token=token).json()["interaction_id"]
    bad = [{"rating": 5},                                                                   # old 1–5 form
           {"resolved": "yes", "correct": "yes"},                                           # alternative missing
           {"resolved": "maybe", "correct": "yes", "alternative": "none"},                  # unknown value
           {"resolved": "no", "correct": "no", "issues": ["typo"], "alternative": "none"}]  # unknown issue
    for body in bad:
        r = client.post("/api/feedback", json={"interaction_id": iid, **body}, headers={"X-CSRF-Token": token})
        assert r.status_code == 422, body
    r = client.post("/api/feedback", json={"interaction_id": iid, "resolved": "partly", "correct": "partly",
                                           "issues": ["incomplete", "incomplete"], "alternative": "professor"},
                    headers={"X-CSRF-Token": token})
    assert r.status_code == 200
    with SessionLocal() as db:
        f = db.scalar(select(Feedback).where(Feedback.interaction_id == uuid.UUID(iid)))
        assert (f.form_version, f.resolved, f.correct, f.issues, f.alternative) == ("v2", "partly", "partly", ["incomplete"], "professor")


def test_cannot_rate_or_open_other_students_data(client):
    login(client, OTHER)
    other_interaction = _chat(client, "Koliko traje jedan čas na bachelor studiju?").json()["interaction_id"]
    client.post("/auth/logout")
    login(client, STUDENT)
    token = csrf_of(client, "/chat")
    r = client.post("/api/feedback", json={"interaction_id": other_interaction, "resolved": "yes", "correct": "yes", "alternative": "student_services"},
                    headers={"X-CSRF-Token": token})
    assert r.status_code == 404
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == STUDENT))
        foreign = db.scalar(select(ScenarioAssignment.scenario_id).where(ScenarioAssignment.user_id != u.id).limit(1))
        mine = set(db.scalars(select(ScenarioAssignment.scenario_id).where(ScenarioAssignment.user_id == u.id)))
    if foreign not in mine:
        assert client.get(f"/scenarios/{foreign}").status_code == 404
        assert _chat(client, "Pitanje za tuđi scenarij ovdje?", scenario_id=foreign).status_code == 404


def test_points_are_idempotent(client):
    login(client, STUDENT)
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == STUDENT))
        assert points.award(db, u.id, "first_login", "once", "once") == 0  # already awarded at consent
        assert points.award(db, u.id, "feedback", "interaction", "abc") == 3
        assert points.award(db, u.id, "feedback", "interaction", "abc") == 0
        assert db.scalar(select(__import__("sqlalchemy").func.count()).select_from(PointEvent)
                         .where(PointEvent.user_id == u.id, PointEvent.rule_key == "feedback")) == 1


def test_withdrawal(client):
    login(client, STUDENT)
    token = csrf_of(client)
    r = client.post("/withdraw", data={"csrf_token": token}, follow_redirects=False)
    assert r.headers["location"] == "/withdrawn"
    login(client, STUDENT, consent=False)
    assert client.get("/chat", follow_redirects=False).headers["location"] == "/consent"


def test_questionnaire(client_noscen):
    client = client_noscen
    login(client, STUDENT)
    token = csrf_of(client, "/chat")
    for q in ("Koliko traje jedan čas na bachelor studiju?", "Koja je cijena diplome za prvi ciklus?"):
        iid = _chat(client, q, token=token).json()["interaction_id"]
        client.post("/api/feedback", json={"interaction_id": iid, "resolved": "yes", "correct": "yes", "alternative": "student_services"}, headers={"X-CSRF-Token": token})
    token = csrf_of(client, "/questionnaire")
    page = client.get("/questionnaire").text
    assert "Na kojem si ciklusu studija?" in page and "Vjerujem odgovorima asistenta." in page
    form = {f"sus{i}": "4" for i in range(1, 11)} | {"satisfaction": "5", "csrf_token": token}
    assert client.post("/questionnaire", data=form, follow_redirects=False).status_code == 422  # profile missing
    r = client.post("/questionnaire", data=form | PROFILE, follow_redirects=False)
    assert r.status_code == 303
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == STUDENT))
        # first login 10 + daily session 5 + 2 questions × 2 + 2 feedback × 3 + questionnaire 25
        assert u.status == "completed" and points.total(db, u.id) == 10 + 5 + 4 + 6 + 25
    # export: answers + the participant's chat aggregates in one row
    client.post("/auth/logout")
    login(client, ADMIN)
    assert "Povjerenje u odgovore" in client.get("/admin/metrics").text
    token = csrf_of(client, "/admin")
    z = zipfile.ZipFile(io.BytesIO(client.post("/admin/exports/research.zip", data={"csrf_token": token}).content))
    [row] = csv.DictReader(io.StringIO(z.read("questionnaire.csv").decode("utf-8-sig")))
    assert (row["version"], row["ui_lang"], row["study_cycle"], row["ss_wait"], row["trust"], row["would_use"]) == (
        "sus-bs-draft-v1", "bs", "bachelor", "3plus_days", "4", "yes")
    assert (row["n_questions"], row["n_rated_v2"], row["resolved_yes_share"], row["en_question_share"]) == ("2", "2", "1.0", "0.0")


# ── Admin ──
def test_admin_dashboard_and_exports(client):
    login(client, STUDENT)
    _chat(client, "Koliko traje jedan čas na bachelor studiju? Moj mail je ime.prezime@stu.ibu.edu.ba")
    client.post("/auth/logout")
    r = login(client, ADMIN)
    assert r.headers["location"] == "/admin"
    for path in ("/admin", "/admin/students", "/admin/metrics", "/admin/errors", "/admin/points", "/admin/exports"):
        assert client.get(path).status_code == 200, path
    assert STUDENT in client.get("/admin/students").text
    token = csrf_of(client, "/admin")
    z = zipfile.ZipFile(io.BytesIO(client.post("/admin/exports/research.zip", data={"csrf_token": token}).content))
    blob = b"".join(z.read(n) for n in z.namelist()).decode("utf-8-sig")
    assert "interactions.csv" in z.namelist() and "Koliko traje" in blob
    assert STUDENT not in blob and "Test Student" not in blob  # pseudonymous + scrubbed
    part = client.post("/admin/exports/participation.csv", data={"csrf_token": token}).content.decode("utf-8-sig")
    assert STUDENT in part
    assert "export_research" in client.get("/admin/errors").text  # audited


def test_research_export_feedback_analysis(client):
    login(client, STUDENT)
    token = csrf_of(client, "/chat")
    a = _chat(client, "Koliko traje jedan čas na bachelor studiju?", token=token).json()["interaction_id"]
    b = _chat(client, "What courses are in the first semester of Information Technology?", token=token).json()["interaction_id"]
    client.post("/api/feedback", json={"interaction_id": a, "resolved": "yes", "correct": "yes",
                                       "alternative": "student_services"}, headers={"X-CSRF-Token": token})
    client.post("/api/feedback", json={"interaction_id": b, "resolved": "no", "correct": "no",
                                       "issues": ["off_topic", "false_refusal"], "alternative": "website_docs"},
                headers={"X-CSRF-Token": token})
    client.post("/auth/logout")
    login(client, ADMIN)
    assert client.get("/admin/metrics").status_code == 200
    token = csrf_of(client, "/admin")
    z = zipfile.ZipFile(io.BytesIO(client.post("/admin/exports/research.zip", data={"csrf_token": token}).content))
    rows = {r["interaction_id"]: r for r in csv.DictReader(io.StringIO(z.read("feedback_analysis.csv").decode("utf-8-sig")))}
    assert rows[a]["question_lang"] == "bs" and rows[a]["resolved"] == "yes" and rows[a]["issue_off_topic"] == "0"
    assert rows[b]["question_lang"] == "en" and rows[b]["issue_off_topic"] == rows[b]["issue_false_refusal"] == "1"
    assert rows[b]["issue_wrong_info"] == "0" and rows[b]["alternative"] == "website_docs"
    assert "question_lang" in z.read("interactions.csv").decode("utf-8-sig").splitlines()[0]


def test_admin_test_traffic_excluded_from_research_export(client):
    login(client, ADMIN)
    _chat(client, "Admin testira chatbot ovdje sada?")
    token = csrf_of(client, "/admin")
    z = zipfile.ZipFile(io.BytesIO(client.post("/admin/exports/research.zip", data={"csrf_token": token}).content))
    assert "Admin testira" not in z.read("interactions.csv").decode("utf-8-sig")


def test_admin_block_revokes_access(client):
    login(client, STUDENT)
    client.post("/auth/logout")
    login(client, ADMIN)
    with SessionLocal() as db:
        uid = db.scalar(select(User.id).where(User.email == STUDENT))
    token = csrf_of(client, "/admin")
    assert client.post(f"/admin/students/{uid}/status", data={"action": "block", "csrf_token": token},
                       follow_redirects=False).status_code == 303
    client.post("/auth/logout")
    r = client.post("/auth/dev-login", data={"email": STUDENT}, follow_redirects=False)
    assert "blocked" in r.headers["location"]


def test_security_headers(client):
    r = client.get("/")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"


def test_dev_login_disabled_unless_enabled(client):
    from webapp.config import Settings
    from webapp.main import create_app
    from fastapi.testclient import TestClient
    app = create_app(Settings(dev_login_enabled=False), load_backend=False)
    with TestClient(app) as c:
        assert c.get("/auth/dev-login").status_code == 404


# ── One-chat mode (scenarios disabled, the pilot setting) ──
def test_no_scenarios_mode(client_noscen):
    client = client_noscen
    login(client, STUDENT)
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == STUDENT))
        assert db.scalar(select(ScenarioAssignment).where(ScenarioAssignment.user_id == u.id)) is None
    dash = client.get("/dashboard").text
    assert "Scenariji" not in dash and "Otvori chat" in dash and "Ocijeni 2 odgovora" in dash
    assert client.get("/scenarios/P01").status_code == 404
    assert _chat(client, "Pitanje za scenarij koji ne postoji?", scenario_id="P01").status_code == 404
    # questionnaire locked until 2 answers are rated
    assert client.get("/questionnaire", follow_redirects=False).headers["location"] == "/dashboard"
    token = csrf_of(client, "/chat")
    form = {f"sus{i}": "3" for i in range(1, 11)} | {"satisfaction": "3", "csrf_token": token} | PROFILE
    assert client.post("/questionnaire", data=form).status_code == 403
    for q in ("Koliko traje jedan čas na bachelor studiju?", "Koja je cijena diplome za prvi ciklus?"):
        iid = _chat(client, q, token=token).json()["interaction_id"]
        client.post("/api/feedback", json={"interaction_id": iid, "resolved": "yes", "correct": "yes", "alternative": "student_services"}, headers={"X-CSRF-Token": token})
    assert "Završni upitnik" in client.get("/dashboard").text
    assert client.get("/questionnaire").status_code == 200
