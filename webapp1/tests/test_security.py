"""Unit tests for the sign-in decision (roadmap Section 6.2) and production safety checks."""

import pytest

from webapp1.config import Settings
from webapp1.security import check_google_claims, new_participant_id

S = Settings(admin_emails="Admin@ibu.edu.ba", allowed_student_domain="stu.ibu.edu.ba")


def claims(email, verified=True, hd="stu.ibu.edu.ba", sub="123"):
    c = {"sub": sub, "email": email, "email_verified": verified}
    if hd is not None:
        c["hd"] = hd
    return c


def test_valid_student():
    r = check_google_claims(claims("ime.prezime@stu.ibu.edu.ba"), S)
    assert r.ok and r.role == "student"


def test_uppercase_email_is_normalized():
    assert check_google_claims(claims("IME.Prezime@STU.IBU.EDU.BA", hd="STU.IBU.EDU.BA"), S).ok


@pytest.mark.parametrize("email,hd,reason", [
    ("someone@gmail.com", None, "wrong_domain"),
    ("someone@ibu.edu.ba", "ibu.edu.ba", "wrong_domain"),
    ("x@stu.ibu.edu.ba.evil.com", "stu.ibu.edu.ba.evil.com", "wrong_domain"),
    ("x@evil-stu.ibu.edu.ba", "evil-stu.ibu.edu.ba", "wrong_domain"),
    ("@stu.ibu.edu.ba", "stu.ibu.edu.ba", "wrong_domain"),
    ("ime.prezime@stu.ibu.edu.ba", None, "not_workspace_account"),   # no hd claim
    ("ime.prezime@stu.ibu.edu.ba", "gmail.com", "not_workspace_account"),
])
def test_rejected_domains(email, hd, reason):
    r = check_google_claims(claims(email, hd=hd), S)
    assert not r.ok and r.reason == reason


@pytest.mark.parametrize("verified", [False, "false", None, 0])
def test_unverified_email_rejected(verified):
    r = check_google_claims(claims("ime.prezime@stu.ibu.edu.ba", verified=verified), S)
    assert not r.ok and r.reason == "email_not_verified"


def test_string_true_accepted():
    assert check_google_claims(claims("ime.prezime@stu.ibu.edu.ba", verified="true"), S).ok


def test_missing_sub_or_email():
    assert check_google_claims({"email": "a@stu.ibu.edu.ba", "email_verified": True}, S).reason == "missing_email"
    assert check_google_claims({"sub": "1", "email_verified": True}, S).reason == "missing_email"


def test_admin_allowlist_case_insensitive_and_needs_verification():
    assert check_google_claims(claims("admin@ibu.edu.ba", hd="ibu.edu.ba"), S).role == "admin"
    assert not check_google_claims(claims("admin@ibu.edu.ba", verified=False, hd="ibu.edu.ba"), S).ok


def test_participant_id_format():
    ids = {new_participant_id() for _ in range(500)}
    assert len(ids) == 500
    assert all(len(i) == 8 and i.startswith("P-") and not set(i[2:]) & set("01OIL") for i in ids)


def test_production_requires_safe_settings():
    unsafe = Settings(app_env="production", dev_login_enabled=True, session_secret="dev-only-change-me",
                      admin_emails="", google_client_id="", public_base_url="http://localhost:8000")
    with pytest.raises(RuntimeError) as e:
        unsafe.check_production_safety()
    msg = str(e.value)
    for needle in ("DEV_LOGIN_ENABLED", "CONSENT_APPROVED", "SESSION_SECRET", "GOOGLE_CLIENT_ID", "ADMIN_EMAILS", "https"):
        assert needle in msg


def test_production_ok_when_configured():
    Settings(app_env="production", dev_login_enabled=False, consent_approved=True, session_secret="s" * 40,
             google_client_id="id", google_client_secret="secret", admin_emails="a@ibu.edu.ba",
             public_base_url="https://pilot.example.org").check_production_safety()


def test_database_url_normalization():
    from webapp1.db import normalize_url
    assert normalize_url("postgres://u:p@h:5432/db") == "postgresql+psycopg://u:p@h:5432/db"
    assert normalize_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_url("postgresql+psycopg://u@h/db") == "postgresql+psycopg://u@h/db"
    assert normalize_url("sqlite:///x.db") == "sqlite:///x.db"
