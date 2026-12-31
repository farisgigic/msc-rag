"""Privacy page: back link depends on where the visitor came from and whether they are signed in."""

import re

from webapp1.tests.conftest import login

ADMIN = "admin@ibu.edu.ba"
STUDENT = "student@stu.ibu.edu.ba"


def back_url(client, referer: str | None = None) -> str:
    headers = {"referer": referer} if referer else {}
    html = client.get("/privacy", headers=headers).text
    m = re.search(r'<a class="link back-link" href="([^"]+)">', html)
    assert m, "no back link on /privacy"
    return m.group(1)


def test_signed_out_back_goes_to_landing(client):
    assert back_url(client) == "/"
    assert back_url(client, "http://testserver/") == "/"
    # a protected page would only bounce to sign-in
    assert back_url(client, "http://testserver/dashboard") == "/"


def test_student_back_follows_referer(client):
    login(client, STUDENT)
    assert back_url(client, "http://testserver/chat?new=1") == "/chat?new=1"
    assert back_url(client, "http://testserver/dashboard") == "/dashboard"
    assert back_url(client) == "/dashboard"


def test_student_without_consent_back_goes_to_consent(client):
    login(client, STUDENT, consent=False)
    assert back_url(client) == "/consent"


def test_admin_back_defaults_to_admin(client):
    login(client, ADMIN)
    assert back_url(client) == "/admin"
    assert back_url(client, "http://testserver/admin/students") == "/admin/students"


def test_foreign_or_self_referer_ignored(client):
    login(client, STUDENT)
    assert back_url(client, "https://evil.example/chat") == "/dashboard"
    assert back_url(client, "http://testserver/privacy") == "/dashboard"
    assert back_url(client, "http://testserver/auth/login") == "/dashboard"


def test_no_privacy_self_links_on_privacy_page(client):
    html = client.get("/privacy").text
    assert 'href="/privacy"' not in html
    assert 'href="/privacy"' in client.get("/").text
