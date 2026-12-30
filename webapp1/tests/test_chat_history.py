"""Chat memory: the latest chat is shown again after a reload or a new visit, and continues."""

import re

from webapp1.tests.conftest import csrf_of, login

STUDENT = "ime.prezime@stu.ibu.edu.ba"
OTHER = "drugi.student@stu.ibu.edu.ba"


def _ask(client, question, token, session=None):
    r = client.post("/api/chat", json={"question": question, "chat_session_id": session},
                    headers={"X-CSRF-Token": token})
    assert r.status_code == 200, r.text
    return r.json()


def _session_attr(html):
    return re.search(r'data-session="([^"]*)"', html).group(1)


def test_reload_shows_the_previous_chat_and_continues_it(client, backend):
    login(client, STUDENT)
    token = csrf_of(client, "/chat")
    first = _ask(client, "Koliko traje jedan čas na bachelor studiju?", token)
    _ask(client, "Ima li parking za studente?", token, first["chat_session_id"])

    html = client.get("/chat").text
    assert "Koliko traje jedan čas na bachelor studiju?" in html and "Ima li parking za studente?" in html
    assert "<strong>45 minuta</strong>" in html and "&lt;script&gt;" in html and "<script>alert" not in html
    assert "Pravila studiranja za prvi ciklus, str. 6" in html       # sources come back with their link
    assert html.count('class="fb-slot"') == 2 and "Novi razgovor" in html
    assert _session_attr(html) == first["chat_session_id"]          # the next question continues this chat

    # a rated answer shows as rated after the reload
    client.post("/api/feedback", json={"interaction_id": first["interaction_id"], "resolved": "yes", "correct": "yes",
                                       "alternative": "student_services"}, headers={"X-CSRF-Token": token})
    html = client.get("/chat").text
    assert html.count('class="fb-slot"') == 1 and "Ocijenjeno ✓" in html


def test_new_chat_starts_empty_and_becomes_the_restored_one(client, backend):
    login(client, STUDENT)
    token = csrf_of(client, "/chat")
    old = _ask(client, "Koliko traje jedan čas na bachelor studiju?", token)
    html = client.get("/chat?new=1").text
    assert "Koliko traje jedan čas" not in html and _session_attr(html) == ""
    new = _ask(client, "Kako dobiti stipendiju?", token)  # no session id → a new chat
    assert new["chat_session_id"] != old["chat_session_id"]
    html = client.get("/chat").text
    assert "Kako dobiti stipendiju?" in html and "Koliko traje jedan čas" not in html


def test_history_is_private(client, backend):
    login(client, STUDENT)
    _ask(client, "Koliko traje jedan čas na bachelor studiju?", csrf_of(client, "/chat"))
    client.post("/auth/logout")
    login(client, OTHER)
    html = client.get("/chat").text
    assert "Koliko traje jedan čas" not in html and _session_attr(html) == ""
