"""Admin student management: create, edit (name, status, points via ledger), delete with everything linked."""

from sqlalchemy import func, select

from webapp1 import points
from webapp1.db import SessionLocal
from webapp1.models import AuditLog, ChatSession, Consent, Feedback, Interaction, PointEvent, Retrieval, User, WebSession
from webapp1.tests.conftest import csrf_of, login

ADMIN = "admin@ibu.edu.ba"
STUDENT = "ime.prezime@stu.ibu.edu.ba"


def _student_with_activity(client):
    login(client, STUDENT)
    token = csrf_of(client, "/chat")
    iid = client.post("/api/chat", json={"question": "Koliko traje jedan čas na bachelor studiju?"},
                      headers={"X-CSRF-Token": token}).json()["interaction_id"]
    client.post("/api/feedback", json={"interaction_id": iid, "resolved": "yes", "correct": "yes", "alternative": "student_services"}, headers={"X-CSRF-Token": token})
    client.post("/auth/logout")
    with SessionLocal() as db:
        return db.scalar(select(User).where(User.email == STUDENT))


def _admin(client):
    login(client, ADMIN)
    return csrf_of(client, "/admin/students")


def test_students_page_has_actions(client):
    _student_with_activity(client)
    tok = _admin(client)
    html = client.get("/admin/students").text
    assert "Dodaj studenta" in html and "js-edit" in html and "js-delete" in html and tok


def test_create_student_and_link_on_first_login(client):
    tok = _admin(client)
    r = client.post("/admin/students/new", data={"email": "Novi.Student@stu.ibu.edu.ba", "display_name": "Novi",
                                                 "csrf_token": tok}, follow_redirects=False)
    assert r.status_code == 303 and "msg=" in r.headers["location"]
    for bad in ("someone@gmail.com", "novi.student@stu.ibu.edu.ba"):  # wrong domain, duplicate
        r = client.post("/admin/students/new", data={"email": bad, "csrf_token": tok}, follow_redirects=False)
        assert "err=" in r.headers["location"]
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == "novi.student@stu.ibu.edu.ba"))
        assert u.google_sub.startswith("pending:") and u.status == "registered" and u.display_name == "Novi"
        pid = u.participant_id
    client.post("/auth/logout")
    # first real sign-in links the Google account to the pre-registered row (same participant id)
    client.post("/auth/dev-login", data={"email": "novi.student@stu.ibu.edu.ba"})
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == "novi.student@stu.ibu.edu.ba"))
        assert u.google_sub == "dev-novi.student@stu.ibu.edu.ba" and u.participant_id == pid
        assert db.scalar(select(func.count()).select_from(User).where(User.email.like("novi%"))) == 1


def test_edit_name_status_and_points(client):
    u = _student_with_activity(client)
    tok = _admin(client)
    with SessionLocal() as db:
        before = points.total(db, u.id)
    # points change without a reason is refused
    r = client.post(f"/admin/students/{u.id}/edit", data={"display_name": "X", "status": u.status,
                    "points_total": str(before + 50), "note": "", "csrf_token": tok}, follow_redirects=False)
    assert "err=" in r.headers["location"]
    r = client.post(f"/admin/students/{u.id}/edit", data={"display_name": "Novo Ime", "status": "completed",
                    "points_total": str(before + 50), "note": "bonus za prijavu greške", "csrf_token": tok},
                    follow_redirects=False)
    assert "msg=" in r.headers["location"]
    with SessionLocal() as db:
        x = db.get(User, u.id)
        assert x.display_name == "Novo Ime" and x.status == "completed" and points.total(db, u.id) == before + 50
        adj = db.scalar(select(PointEvent).where(PointEvent.user_id == u.id, PointEvent.rule_key == "adjustment"))
        assert adj.points == 50 and adj.note == "bonus za prijavu greške"
        assert db.scalar(select(AuditLog).where(AuditLog.action == "edit_student")) is not None
    # setting the total lower works the same way (negative correction)
    client.post(f"/admin/students/{u.id}/edit", data={"display_name": "Novo Ime", "status": "completed",
                "points_total": "0", "note": "reset", "csrf_token": tok})
    with SessionLocal() as db:
        assert points.total(db, u.id) == 0


def test_block_via_edit_signs_student_out(client):
    u = _student_with_activity(client)
    tok = _admin(client)
    client.post(f"/admin/students/{u.id}/edit", data={"display_name": "", "status": "blocked", "points_total": "",
                "csrf_token": tok})
    with SessionLocal() as db:
        assert db.get(User, u.id).status == "blocked"
        assert db.scalar(select(func.count()).select_from(WebSession)
                         .where(WebSession.user_id == u.id, WebSession.revoked.is_(False))) == 0


def test_delete_removes_student_points_and_data(client):
    u = _student_with_activity(client)
    tok = _admin(client)
    with SessionLocal() as db:
        assert points.total(db, u.id) > 0
    # wrong confirmation keeps everything
    r = client.post(f"/admin/students/{u.id}/delete", data={"confirm": "P-WRONG", "csrf_token": tok}, follow_redirects=False)
    assert "err=" in r.headers["location"]
    r = client.post(f"/admin/students/{u.id}/delete", data={"confirm": u.participant_id.lower(), "csrf_token": tok},
                    follow_redirects=False)
    assert "msg=" in r.headers["location"]
    with SessionLocal() as db:
        assert db.get(User, u.id) is None
        for model in (PointEvent, Interaction, Feedback, ChatSession, Consent, WebSession):
            assert db.scalar(select(func.count()).select_from(model).where(model.user_id == u.id)) == 0, model
        assert db.scalar(select(func.count()).select_from(Retrieval)) == 0
        log = db.scalar(select(AuditLog).where(AuditLog.action == "delete_student"))
        assert log.details == {"participant_id": u.participant_id}  # no email in the audit log
    # the student can sign up again later as a new participant
    client.post("/auth/logout")
    assert login(client, STUDENT).headers["location"] == "/dashboard"


def test_admin_accounts_cannot_be_edited_or_deleted(client):
    tok = _admin(client)
    with SessionLocal() as db:
        admin_id = db.scalar(select(User.id).where(User.email == ADMIN))
    assert client.post(f"/admin/students/{admin_id}/delete", data={"confirm": "x", "csrf_token": tok}).status_code == 404
    assert client.post(f"/admin/students/{admin_id}/edit", data={"status": "blocked", "csrf_token": tok}).status_code == 404


def test_crud_requires_admin_and_csrf(client):
    u = _student_with_activity(client)
    login(client, STUDENT)
    tok = csrf_of(client)
    for path in ("/admin/students/new", f"/admin/students/{u.id}/edit", f"/admin/students/{u.id}/delete"):
        assert client.post(path, data={"email": "a@stu.ibu.edu.ba", "status": "active", "confirm": "x",
                                       "csrf_token": tok}).status_code == 404
    client.post("/auth/logout")
    _admin(client)
    r = client.post(f"/admin/students/{u.id}/delete", data={"confirm": u.participant_id})  # no CSRF token
    assert r.status_code == 403
