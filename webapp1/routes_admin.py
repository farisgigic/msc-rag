"""
Administrator area (roadmap Section 14). Every route requires the admin role and answers 404
otherwise. Views of personal data and all exports are written to the audit log.
"""

import statistics
import uuid
from datetime import datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from urllib.parse import urlencode

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from webapp1 import exports, points
from webapp1.config import Settings, get_settings
from webapp1.db import get_db
from webapp1.deps import Auth, require_admin, verify_csrf
from webapp1.models import (AuditLog, ChatSession, Consent, Feedback, Interaction, LoginFailure, PointEvent, PointRule,
                           WebSession,
                           QuestionnaireResponse, ScenarioAssignment, SystemConfig, User)
from webapp1.questionnaire import CHOICE_ITEMS
from webapp1.research import (FEEDBACK_ALTERNATIVES, FEEDBACK_CORRECT, FEEDBACK_ISSUES, FEEDBACK_RESOLVED,
                             question_lang)
from webapp1.security import new_participant_id, revoke_all_sessions
from webapp1.templating import templates

router = APIRouter(prefix="/admin")


def audit(db: Session, auth: Auth, action: str, **details) -> None:
    db.add(AuditLog(actor_user_id=auth.user.id, action=action, details=details or None))
    db.commit()


def _ctx(auth: Auth, **extra) -> dict:
    return {"user": auth.user, "csrf_token": auth.csrf_token, **extra}


def _pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    values = sorted(values)
    return values[min(len(values) - 1, int(round(q * (len(values) - 1))))]


def _student_ids(db: Session):
    return select(User.id).where(User.role == "student")


@router.get("")
def overview(request: Request, auth: Auth = Depends(require_admin), db: Session = Depends(get_db),
             settings: Settings = Depends(get_settings)):
    now = datetime.now(timezone.utc)
    day = now - timedelta(hours=24)
    today = datetime.combine(now.date(), time.min, tzinfo=timezone.utc)
    status_counts = dict(db.execute(select(User.status, func.count()).where(User.role == "student")
                                    .group_by(User.status)).all())
    recent = list(db.scalars(select(Interaction.latency_s).where(Interaction.created_at >= day,
                                                                 Interaction.latency_s.is_not(None))))
    n_day = db.scalar(select(func.count()).select_from(Interaction).where(Interaction.created_at >= day))
    n_err = db.scalar(select(func.count()).select_from(Interaction).where(Interaction.created_at >= day,
                                                                          Interaction.error.is_not(None)))
    tokens_today = db.scalar(select(func.coalesce(func.sum(func.coalesce(Interaction.prompt_tokens, 0) + func.coalesce(Interaction.completion_tokens, 0) + func.coalesce(Interaction.extra_prompt_tokens, 0) + func.coalesce(Interaction.extra_completion_tokens, 0)), 0))
                             .where(Interaction.created_at >= today))
    data = {
        "status_counts": status_counts,
        "students": sum(status_counts.values()),
        "questions_total": db.scalar(select(func.count()).select_from(Interaction)
                                     .where(Interaction.user_id.in_(_student_ids(db)))),
        "questions_today": db.scalar(select(func.count()).select_from(Interaction).where(Interaction.created_at >= today)),
        "median_latency": statistics.median(recent) if recent else None,
        "error_rate": (n_err / n_day) if n_day else None,
        "tokens_today": tokens_today,
        "token_budget": settings.daily_token_budget,
        "config": db.get(SystemConfig, request.app.state.config_id) if request.app.state.config_id else None,
    }
    return templates.TemplateResponse(request, "admin/overview.html", _ctx(auth, data=data))


# Sortable columns of the student list: query value → SQL expression (aggregates are correlated subqueries,
# so sorting and paging happen in the database and there is no query per row)
_Q_COUNT = (select(func.count()).select_from(Interaction).where(Interaction.user_id == User.id)
            .correlate(User).scalar_subquery())
_S_COUNT = (select(func.count()).select_from(ChatSession).where(ChatSession.user_id == User.id)
            .correlate(User).scalar_subquery())
_DONE = (select(func.count()).select_from(ScenarioAssignment).where(
    ScenarioAssignment.user_id == User.id, ScenarioAssignment.completed_at.is_not(None)).correlate(User).scalar_subquery())
_ASSIGNED = (select(func.count()).select_from(ScenarioAssignment).where(ScenarioAssignment.user_id == User.id)
             .correlate(User).scalar_subquery())
_POINTS = (select(func.coalesce(func.sum(PointEvent.points), 0)).where(PointEvent.user_id == User.id)
           .correlate(User).scalar_subquery())
STUDENT_SORTS = {
    "participant": User.participant_id, "email": User.email, "name": func.lower(func.coalesce(User.display_name, "")),
    "status": User.status, "created": User.created_at, "last_seen": User.last_seen_at,
    "sessions": _S_COUNT, "questions": _Q_COUNT, "points": _POINTS,
}
STUDENT_PAGE_SIZES = (25, 50, 100)


@router.get("/students")
def students(request: Request, q: str = "", sort: str = "created", dir: str = "desc", page: int = 1, per: int = 25,
             auth: Auth = Depends(require_admin), db: Session = Depends(get_db)):
    sort = sort if sort in STUDENT_SORTS else "created"
    dir = "asc" if dir == "asc" else "desc"
    per = per if per in STUDENT_PAGE_SIZES else STUDENT_PAGE_SIZES[0]
    where = []
    if q:
        like = f"%{q.lower()}%"
        where.append(or_(User.email.ilike(like), User.participant_id.ilike(like), User.display_name.ilike(like)))
    total = db.scalar(select(func.count()).select_from(User).where(*where)) or 0
    pages = max(1, -(-total // per))
    page = min(max(page, 1), pages)
    col = STUDENT_SORTS[sort]
    key = col.asc() if dir == "asc" else col.desc()
    # Administrators always come first (top of page 1), whatever the sort; nulls (never seen) last
    stmt = (select(User, _S_COUNT, _Q_COUNT, _DONE, _ASSIGNED, _POINTS).where(*where)
            .order_by(case((User.role == "admin", 0), else_=1), key.nulls_last(), User.id)
            .offset((page - 1) * per).limit(per))
    rows = [{"u": u, "sessions": s_, "questions": q_, "done": d_, "assigned": a_, "points": int(p_)}
            for u, s_, q_, d_, a_, p_ in db.execute(stmt)]

    state = {"q": q, "sort": sort, "dir": dir, "per": per, "page": page}

    def url(**changes) -> str:
        params = {**state, **changes}
        return "/admin/students?" + urlencode({k: v for k, v in params.items() if v not in ("", None)})

    def sort_url(column: str) -> str:  # same column flips the direction; a new column starts descending
        return url(sort=column, dir=("asc" if sort == column and dir == "desc" else "desc"), page=1)

    audit(db, auth, "view_students", query=q or None)
    return templates.TemplateResponse(request, "admin/students.html", _ctx(
        auth, rows=rows, q=q, statuses=EDITABLE_STATUSES, sort=sort, dir=dir, page=page, pages=pages, per=per,
        total=total, first=(page - 1) * per + 1 if total else 0, last=min(page * per, total),
        page_sizes=STUDENT_PAGE_SIZES, url=url, sort_url=sort_url,
        msg=request.query_params.get("msg"), err=request.query_params.get("err")))


@router.get("/students/{user_id}")
def student_detail(user_id: uuid.UUID, request: Request, auth: Auth = Depends(require_admin),
                   db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404)
    interactions = list(db.scalars(select(Interaction).where(Interaction.user_id == u.id)
                                   .order_by(Interaction.created_at.desc()).limit(200)))
    ledger = list(db.scalars(select(PointEvent).where(PointEvent.user_id == u.id).order_by(PointEvent.created_at.desc())))
    audit(db, auth, "view_student", participant_id=u.participant_id)
    return templates.TemplateResponse(request, "admin/student_detail.html", _ctx(
        auth, u=u, interactions=interactions, ledger=ledger, total=points.total(db, u.id)))


@router.post("/students/{user_id}/status")
def set_status(user_id: uuid.UUID, action: str = Form(...), auth: Auth = Depends(require_admin),
               _: Auth = Depends(verify_csrf), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if u is None or u.role == "admin":
        raise HTTPException(404)
    if action == "block":
        u.status = "blocked"
        revoke_all_sessions(db, u.id)
    elif action == "unblock" and u.status == "blocked":
        u.status = "active" if db.scalar(select(Interaction.id).where(Interaction.user_id == u.id).limit(1)) else "consented"
    else:
        raise HTTPException(422)
    db.commit()
    audit(db, auth, f"student_{action}", participant_id=u.participant_id)
    return RedirectResponse(f"/admin/students/{u.id}", status_code=303)


@router.post("/students/{user_id}/points")
def adjust_points(user_id: uuid.UUID, amount: int = Form(...), note: str = Form(...),
                  auth: Auth = Depends(require_admin), _: Auth = Depends(verify_csrf), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if u is None or not note.strip() or amount == 0:
        raise HTTPException(422, "Iznos i razlog su obavezni.")
    points.adjust(db, u.id, amount, note.strip(), admin_ref=str(uuid.uuid4()))
    audit(db, auth, "adjust_points", participant_id=u.participant_id, amount=amount, note=note.strip()[:300])
    return RedirectResponse(f"/admin/students/{u.id}", status_code=303)


@router.post("/students/{user_id}/purge")
def purge_research_data(user_id: uuid.UUID, confirm: str = Form(""), auth: Auth = Depends(require_admin),
                        _: Auth = Depends(verify_csrf), db: Session = Depends(get_db)):
    """Delete a participant's research data (withdrawal). Keeps the account row and the points ledger."""
    u = db.get(User, user_id)
    if u is None or confirm != u.participant_id:
        raise HTTPException(422, "Upišite participant ID za potvrdu.")
    for model in (Feedback, QuestionnaireResponse):
        for row in db.scalars(select(model).where(model.user_id == u.id)):
            db.delete(row)
    for row in db.scalars(select(Interaction).where(Interaction.user_id == u.id)):
        db.delete(row)
    for row in db.scalars(select(ChatSession).where(ChatSession.user_id == u.id)):
        db.delete(row)
    db.commit()
    audit(db, auth, "purge_research_data", participant_id=u.participant_id)
    return RedirectResponse(f"/admin/students/{u.id}", status_code=303)


# ── Student CRUD (create / edit / delete) ──
EDITABLE_STATUSES = ("registered", "consented", "active", "completed", "withdrawn", "blocked")


def _back(msg: str, error: bool = False) -> RedirectResponse:
    from urllib.parse import quote
    return RedirectResponse(f"/admin/students?{'err' if error else 'msg'}={quote(msg)}", status_code=303)


@router.post("/students/new")
def create_student(email: str = Form(...), display_name: str = Form(""), auth: Auth = Depends(require_admin),
                   _: Auth = Depends(verify_csrf), db: Session = Depends(get_db),
                   settings: Settings = Depends(get_settings)):
    """Pre-register a student. The Google account is linked on the student's first sign-in."""
    email = email.strip().lower()
    local, _, domain = email.rpartition("@")
    if not local or domain != settings.allowed_student_domain:
        return _back(f"Email mora završavati sa @{settings.allowed_student_domain}.", error=True)
    if db.scalar(select(User.id).where(User.email == email)):
        return _back(f"Student {email} već postoji.", error=True)
    pid = new_participant_id()
    while db.scalar(select(User.id).where(User.participant_id == pid)):
        pid = new_participant_id()
    db.add(User(participant_id=pid, google_sub=f"pending:{email}", email=email,
                display_name=display_name.strip()[:200] or None, role="student", status="registered"))
    db.commit()
    audit(db, auth, "create_student", participant_id=pid)
    return _back(f"Student {email} je dodan ({pid}). Može se prijaviti svojim Google računom.")


@router.post("/students/{user_id}/edit")
def edit_student(user_id: uuid.UUID, display_name: str = Form(""), status: str = Form(...),
                 points_total: str = Form(""), note: str = Form(""), auth: Auth = Depends(require_admin),
                 _: Auth = Depends(verify_csrf), db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if u is None or u.role == "admin":
        raise HTTPException(404)
    if status not in EDITABLE_STATUSES:
        return _back("Nepoznat status.", error=True)
    changes = {}
    name = display_name.strip()[:200] or None
    if name != u.display_name:
        changes["display_name"] = True  # the name itself is not written to the audit log
        u.display_name = name
    if status != u.status:
        changes["status"] = [u.status, status]
        u.status = status
    current = points.total(db, u.id)
    if points_total.strip():
        try:
            target = int(points_total)
        except ValueError:
            return _back("Bodovi moraju biti cijeli broj.", error=True)
        if target != current:
            if not note.strip():
                return _back("Za promjenu bodova upišite razlog.", error=True)
            points.adjust(db, u.id, target - current, note.strip(), admin_ref=str(uuid.uuid4()))
            changes["points"] = [current, target]
    db.commit()
    if changes.get("status") and status == "blocked":
        revoke_all_sessions(db, u.id)
    if changes:
        audit(db, auth, "edit_student", participant_id=u.participant_id, changes=changes,
              note=note.strip()[:300] or None)
        return _back(f"Promjene za {u.participant_id} su sačuvane.")
    return _back("Nije bilo promjena.")


@router.post("/students/{user_id}/delete")
def delete_student(user_id: uuid.UUID, confirm: str = Form(""), auth: Auth = Depends(require_admin),
                   _: Auth = Depends(verify_csrf), db: Session = Depends(get_db)):
    """Delete the student and everything linked to them (points, sessions, questions, ratings, questionnaire)."""
    u = db.get(User, user_id)
    if u is None or u.role == "admin":
        raise HTTPException(404)
    if confirm.strip().upper() != u.participant_id:
        return _back("Brisanje nije potvrđeno: upišite tačan participant ID.", error=True)
    pid = u.participant_id
    # Child rows go first so the delete works on any database (the foreign keys also cascade)
    for model in (Feedback, QuestionnaireResponse, PointEvent, ScenarioAssignment, Consent, WebSession):
        for row in db.scalars(select(model).where(model.user_id == u.id)):
            db.delete(row)
    for row in db.scalars(select(Interaction).where(Interaction.user_id == u.id)):
        db.delete(row)  # retrievals cascade with the interaction
    for row in db.scalars(select(ChatSession).where(ChatSession.user_id == u.id)):
        db.delete(row)
    db.flush()
    db.delete(u)
    db.commit()
    audit(db, auth, "delete_student", participant_id=pid)
    return _back(f"Student {pid} je obrisan zajedno s bodovima i svim podacima.")


@router.get("/metrics")
def metrics(request: Request, auth: Auth = Depends(require_admin), db: Session = Depends(get_db)):
    base = select(Interaction).where(Interaction.user_id.in_(_student_ids(db)))
    rows = list(db.scalars(base))
    scen = [i for i in rows if i.scenario_id and i.hit_at_5 is not None]
    unans = [i for i in rows if i.scenario_id and i.scenario_id.startswith("U")]
    free = [i for i in rows if not i.scenario_id]

    def rate(items, attr):
        vals = [getattr(i, attr) for i in items if getattr(i, attr) is not None]
        return (sum(1 for v in vals if v) / len(vals)) if vals else None

    lat = [i.latency_s for i in rows if i.latency_s is not None]
    fb = list(db.scalars(select(Feedback).where(Feedback.user_id.in_(_student_ids(db)))))
    fb2 = [f for f in fb if f.form_version]  # research form (v2)
    by_config = db.execute(select(Interaction.config_id, func.count()).where(Interaction.user_id.in_(_student_ids(db)))
                           .group_by(Interaction.config_id)).all()
    data = {
        "n": len(rows), "n_scenario": len(scen), "n_unanswerable": len(unans), "n_free": len(free),
        "hit1": rate(scen, "hit_at_1"), "hit3": rate(scen, "hit_at_3"), "hit5": rate(scen, "hit_at_5"),
        "mrr": (sum(i.reciprocal_rank or 0 for i in scen) / len(scen)) if scen else None,
        "refusal_answerable_hit": rate([i for i in scen if i.hit_at_5], "refused"),
        "refusal_answerable_miss": rate([i for i in scen if not i.hit_at_5], "refused"),
        "refusal_unanswerable": rate(unans, "refused"),
        "refusal_free": rate(free, "refused"),
        "lat_median": statistics.median(lat) if lat else None, "lat_p90": _pct(lat, 0.9), "lat_max": max(lat) if lat else None,
        "fb_n": len(fb), "fb_v2": len(fb2),
        "fb_resolved": {k: sum(1 for f in fb2 if f.resolved == k) for k in FEEDBACK_RESOLVED},
        "fb_correct": {k: sum(1 for f in fb if f.correct == k) for k in FEEDBACK_CORRECT},
        "fb_correct_lang": {lang: {k: sum(1 for f in fb2 if f.correct == k and question_lang(f.interaction.question) == lang)
                                   for k in FEEDBACK_CORRECT} for lang in ("bs", "en")},
        "fb_issues": {k: sum(1 for f in fb2 if k in (f.issues or [])) for k in FEEDBACK_ISSUES},
        "fb_alternative": {k: sum(1 for f in fb2 if f.alternative == k) for k in FEEDBACK_ALTERNATIVES},
        "by_config": by_config,
        "initial_refusals": sum(1 for i in rows if i.initial_refused),
        "uncertain_n": sum(1 for i in rows if i.uncertain),
        "uncertain_scen_hit": rate([i for i in scen if i.uncertain], "hit_at_5"),
        "uncertain_fb_correct": {k: sum(1 for f in fb if f.correct == k and f.interaction.uncertain)
                                 for k in FEEDBACK_CORRECT},
        "missed": [i for i in scen if not i.hit_at_5][-20:],
    }
    qs = [q.answers for q in db.scalars(select(QuestionnaireResponse).where(QuestionnaireResponse.user_id.in_(_student_ids(db))))]
    sus = [a["sus_score"] for a in qs if a.get("sus_score") is not None]
    trust = [a["trust"] for a in qs if a.get("trust") is not None]
    data["sus_mean"], data["sus_n"] = (statistics.mean(sus) if sus else None), len(sus)
    data["trust_mean"], data["trust_n"] = (statistics.mean(trust) if trust else None), len(trust)
    data["q_choices"] = [(question, [(label, sum(1 for a in qs if a.get(field) == v)) for v, label in options])
                         for field, question, options, _ in CHOICE_ITEMS]
    audit(db, auth, "view_metrics")
    return templates.TemplateResponse(request, "admin/metrics.html", _ctx(auth, d=data))


@router.get("/errors")
def errors(request: Request, auth: Auth = Depends(require_admin), db: Session = Depends(get_db)):
    errs = list(db.scalars(select(Interaction).where(Interaction.error.is_not(None))
                           .order_by(Interaction.created_at.desc()).limit(100)))
    fails = db.execute(select(LoginFailure.reason, LoginFailure.email_domain, func.count())
                       .group_by(LoginFailure.reason, LoginFailure.email_domain)).all()
    log = list(db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(100)))
    return templates.TemplateResponse(request, "admin/errors.html", _ctx(auth, errs=errs, fails=fails, log=log))


@router.get("/points")
def point_rules(request: Request, auth: Auth = Depends(require_admin), db: Session = Depends(get_db)):
    rules = list(db.scalars(select(PointRule).order_by(PointRule.key)))
    return templates.TemplateResponse(request, "admin/points.html", _ctx(auth, rules=rules))


@router.post("/points/{key}")
def update_rule(key: str, points_value: int = Form(...), max_per_day: str = Form(""), max_per_user: str = Form(""),
                active: str = Form(""), auth: Auth = Depends(require_admin), _: Auth = Depends(verify_csrf),
                db: Session = Depends(get_db)):
    rule = db.get(PointRule, key)
    if rule is None or key == "adjustment":
        raise HTTPException(404)
    to_int = lambda s: int(s) if s.strip() else None  # noqa: E731
    new = (points_value, to_int(max_per_day), to_int(max_per_user), active == "on")
    old = (rule.points, rule.max_per_day, rule.max_per_user, rule.active)
    if new != old:
        rule.points, rule.max_per_day, rule.max_per_user, rule.active = new
        rule.version += 1
        rule.updated_at = datetime.now(timezone.utc)
        db.commit()
        audit(db, auth, "update_point_rule", key=key, old=list(old), new=list(new), version=rule.version)
    return RedirectResponse("/admin/points", status_code=303)


@router.get("/exports")
def exports_page(request: Request, auth: Auth = Depends(require_admin)):
    return templates.TemplateResponse(request, "admin/exports.html", _ctx(auth))


@router.post("/exports/research.zip")
def export_research(auth: Auth = Depends(require_admin), _: Auth = Depends(verify_csrf), db: Session = Depends(get_db)):
    data = exports.research_zip(db)
    audit(db, auth, "export_research", bytes=len(data))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
    return Response(data, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="ibu-rag-research-{stamp}.zip"',
                             "Cache-Control": "no-store"})


@router.post("/exports/participation.csv")
def export_participation(auth: Auth = Depends(require_admin), _: Auth = Depends(verify_csrf),
                         db: Session = Depends(get_db)):
    data = exports.participation_csv(db)
    audit(db, auth, "export_participation", bytes=len(data))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
    return Response(data, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="ibu-rag-participation-{stamp}.csv"',
                             "Cache-Control": "no-store"})
