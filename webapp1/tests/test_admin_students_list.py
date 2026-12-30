"""Admin student list: server-side sorting, pagination, administrators always first."""

import re
import uuid

from webapp1.db import SessionLocal
from webapp1.models import PointEvent, PointRule, User
from webapp1.tests.conftest import login

ADMIN = "admin@ibu.edu.ba"


def _seed(n: int) -> None:
    with SessionLocal() as db:
        rule = db.query(PointRule).first()
        for i in range(n):
            u = User(participant_id=f"P{i:04d}", google_sub=f"sub-{uuid.uuid4()}", email=f"s{i:02d}@stu.ibu.edu.ba",
                     display_name=f"Student {i:02d}", role="student", status="active")
            db.add(u)
            db.flush()
            db.add(PointEvent(user_id=u.id, rule_key=rule.key, rule_version=rule.version, points=i,
                              reference_type="test", reference_id=str(u.id)))
        db.commit()


def _emails(html: str) -> list[str]:
    return re.findall(r"<td>([^<@]+@[^<]+)</td>", html)


def test_admins_first_with_any_sort_and_pagination(client):
    login(client, ADMIN)
    _seed(30)
    for sort, dir_ in [("email", "asc"), ("email", "desc"), ("points", "desc"), ("created", "asc")]:
        emails = _emails(client.get(f"/admin/students?sort={sort}&dir={dir_}").text)
        assert emails[0] == ADMIN, (sort, dir_, emails[:3])
        assert len(emails) == 25
    # page 1: admin + s00..s23 by email; page 2: s24..s29 (no admin there)
    p1 = _emails(client.get("/admin/students?sort=email&dir=asc&page=1").text)
    p2 = _emails(client.get("/admin/students?sort=email&dir=asc&page=2").text)
    assert p1[1:4] == ["s00@stu.ibu.edu.ba", "s01@stu.ibu.edu.ba", "s02@stu.ibu.edu.ba"]
    assert p2 == [f"s{i:02d}@stu.ibu.edu.ba" for i in range(24, 30)]
    html = client.get("/admin/students?sort=email&dir=asc&page=2").text
    assert "Prikazano 26–31 od 31" in html and 'aria-current="page">2<' in html


def test_sort_by_points_and_page_size(client):
    login(client, ADMIN)
    _seed(30)
    emails = _emails(client.get("/admin/students?sort=points&dir=desc&per=50").text)
    assert len(emails) == 31 and emails[0] == ADMIN
    assert emails[1:3] == ["s29@stu.ibu.edu.ba", "s28@stu.ibu.edu.ba"]
    # unknown values fall back to defaults instead of failing
    assert client.get("/admin/students?sort=drop&dir=x&per=7&page=99").status_code == 200


def test_search_keeps_sort(client):
    login(client, ADMIN)
    _seed(30)
    html = client.get("/admin/students?q=s1&sort=email&dir=desc").text
    assert _emails(html)[:2] == ["s19@stu.ibu.edu.ba", "s18@stu.ibu.edu.ba"]
    assert "q=s1" in html  # sort links keep the search
