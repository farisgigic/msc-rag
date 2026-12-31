"""Student pages and the chat/feedback API (roadmap Sections 7–9 and 12)."""

import uuid
from urllib.parse import urlsplit
from datetime import datetime, time, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from webapp1 import points, scenarios
from webapp1.chat_service import USER_ERROR_MESSAGE, ChatBackend, displayed_answer, source_links, stored_sources
from webapp1.config import Settings, get_settings
from webapp1.db import get_db
from webapp1.deps import Auth, optional_auth, require_login, require_participant, verify_csrf
from webapp1.i18n import LANG_COOKIE, LANGS, get_lang, translate
from webapp1.models import (ChatSession, Consent, Feedback, Interaction, QuestionnaireResponse,
                           Retrieval, Scenario, ScenarioAssignment, utcnow)
from webapp1.questionnaire import CHOICE_ITEMS, QUESTIONNAIRE_VERSION, SUS_ITEMS, TRUST_ITEM, parse_answers
from webapp1.research import (FEEDBACK_ALTERNATIVES, FEEDBACK_CORRECT, FEEDBACK_FORM_VERSION, FEEDBACK_ISSUES,
                             FEEDBACK_RESOLVED)
from webapp1.security import SESSION_COOKIE, revoke_all_sessions
from webapp1.templating import render_markdown, templates

router = APIRouter()


def get_backend(request: Request) -> ChatBackend:
    backend = getattr(request.app.state, "chat_backend", None)
    if backend is None:
        raise HTTPException(503, "Chatbot trenutno nije dostupan.")
    return backend


def _ctx(auth: Auth | None, **extra) -> dict:
    return {"user": auth.user if auth else None, "csrf_token": auth.csrf_token if auth else "", **extra}


def _today_start() -> datetime:
    return datetime.combine(datetime.now(timezone.utc).date(), time.min, tzinfo=timezone.utc)


# ── Public pages ──
@router.get("/")
def landing(request: Request, auth: Auth | None = Depends(optional_auth)):
    return templates.TemplateResponse(request, "landing.html", _ctx(auth))


@router.get("/lang/{code}")
def set_language(code: str, next: str = "/", settings: Settings = Depends(get_settings)):
    """Interface language switch (top bar). Only same-site paths are accepted as the return target."""
    if code not in LANGS:
        raise HTTPException(404)
    target = next if next.startswith("/") and not next.startswith(("//", "/\\")) else "/"
    response = RedirectResponse(target, status_code=303)
    response.set_cookie(LANG_COOKIE, code, max_age=365 * 86400, samesite="lax", path="/",
                        secure=settings.public_base_url.startswith("https://"))
    return response


# Pages a signed-out visitor can go back to; the rest would only bounce to sign-in.
_PUBLIC_BACK_PATHS = {"/", "/withdrawn"}


def _privacy_back_url(request: Request, auth: Auth | None) -> str:
    """Back link for /privacy: the same-site page the visitor came from, else their home page."""
    ref = urlsplit(request.headers.get("referer", ""))
    path = ref.path or "/"
    if (ref.netloc == request.url.netloc and path.startswith("/") and not path.startswith("//")
            and path != "/privacy" and not path.startswith(("/auth/", "/lang/"))
            and (auth or path in _PUBLIC_BACK_PATHS)):
        return path + (f"?{ref.query}" if ref.query else "")
    if not auth:
        return "/"
    if auth.user.role == "admin":
        return "/admin"
    return "/dashboard" if auth.user.has_consented else "/consent"


@router.get("/privacy")
def privacy(request: Request, auth: Auth | None = Depends(optional_auth)):
    return templates.TemplateResponse(request, "privacy.html", _ctx(auth, back_url=_privacy_back_url(request, auth)))


# ── Consent (roadmap Section 15.1: nothing is logged before consent) ──
@router.get("/consent")
def consent_form(request: Request, auth: Auth = Depends(require_login)):
    if auth.user.has_consented or auth.user.role == "admin":
        return RedirectResponse("/dashboard" if auth.user.role != "admin" else "/admin", status_code=303)
    return templates.TemplateResponse(request, "consent.html", _ctx(auth))


@router.post("/consent")
def consent_submit(request: Request, decision: str = Form(...), auth: Auth = Depends(verify_csrf),
                   db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    user = db.merge(auth.user)
    accepted = decision == "accept"
    db.add(Consent(user_id=user.id, consent_version=settings.consent_version, accepted=accepted))
    if not accepted:
        db.commit()
        revoke_all_sessions(db, user.id)
        response = RedirectResponse("/?declined=1", status_code=303)
        response.delete_cookie(SESSION_COOKIE, path="/")
        return response
    if user.status in ("registered", "withdrawn"):
        user.status = "consented"
    db.commit()
    points.award(db, user.id, "first_login", "once", "once")
    if settings.scenarios_enabled:
        scenarios.assign_scenarios(db, user.id, settings)
    return RedirectResponse("/dashboard", status_code=303)


@router.post("/withdraw")
def withdraw(auth: Auth = Depends(verify_csrf), db: Session = Depends(get_db)):
    user = db.merge(auth.user)
    if user.role != "admin":
        user.status = "withdrawn"
        db.commit()
    revoke_all_sessions(db, user.id)
    response = RedirectResponse("/withdrawn", status_code=303)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@router.get("/withdrawn")
def withdrawn_page(request: Request):
    return templates.TemplateResponse(request, "withdrawn.html", _ctx(None))


def questionnaire_unlocked(db: Session, user_id, settings: Settings) -> bool:
    """Scenarios on: all assigned scenarios done. Scenarios off: enough answers rated."""
    if settings.scenarios_enabled:
        assigned = scenarios.assignments(db, user_id)
        return bool(assigned) and all(a.completed_at for a in assigned)
    rated = db.scalar(select(func.count()).select_from(Feedback).where(Feedback.user_id == user_id))
    return rated >= settings.questionnaire_min_feedback


# ── Student dashboard ──
@router.get("/dashboard")
def dashboard(request: Request, auth: Auth = Depends(require_participant), db: Session = Depends(get_db),
              settings: Settings = Depends(get_settings)):
    uid = auth.user.id
    stats = {
        "points": points.total(db, uid),
        "questions": db.scalar(select(func.count()).select_from(Interaction).where(Interaction.user_id == uid)),
        "sessions": db.scalar(select(func.count()).select_from(ChatSession).where(ChatSession.user_id == uid)),
        "feedback": db.scalar(select(func.count()).select_from(Feedback).where(Feedback.user_id == uid)),
    }
    assigned = scenarios.assignments(db, uid)
    done = sum(1 for a in assigned if a.completed_at)
    questionnaire_done = db.scalar(select(QuestionnaireResponse.id).where(QuestionnaireResponse.user_id == uid)) is not None
    return templates.TemplateResponse(request, "dashboard.html", _ctx(
        auth, stats=stats, assigned=assigned, done=done, questionnaire_done=questionnaire_done,
        questionnaire_unlocked=questionnaire_unlocked(db, uid, settings)))


# ── Chat pages ──
HISTORY_LIMIT = 50  # questions of the last chat shown when the chat page is opened again


def _restore_chat(db: Session, user_id, scenario_id: str | None, settings: Settings) -> tuple[ChatSession | None, list]:
    """The participant's latest chat (free chat or this scenario) and its last questions, ready to render:
    the same answer text, sources and related documents the student saw, and whether it was rated."""
    chat = db.scalar(select(ChatSession).where(ChatSession.user_id == user_id, ChatSession.scenario_id == scenario_id)
                     .order_by(ChatSession.started_at.desc()).limit(1))
    if chat is None:
        return None, []
    rows = list(reversed(db.scalars(select(Interaction).where(Interaction.chat_session_id == chat.id)
                                    .order_by(Interaction.created_at.desc()).limit(HISTORY_LIMIT)).all()))
    messages = []
    for i in rows:
        retrievals = [{"doc_key": r.doc_key} for r in i.retrievals] + list(i.extra_retrievals or [])
        messages.append({
            "id": str(i.id), "question": i.question,
            "answer_html": render_markdown(displayed_answer(i.answer, i.error, i.uncertain)),
            "sources": source_links(stored_sources(i), retrievals, settings.kb_manifest_path),
            "related": source_links(list(i.related_docs or []), retrievals, settings.kb_manifest_path),
            "failed": bool(i.error), "uncertain": bool(i.uncertain), "rated": i.feedback is not None,
        })
    return chat, messages


def _chat_context(db: Session, auth: Auth, settings: Settings, new: bool, scenario=None, assignment=None) -> dict:
    chat, history = (None, []) if new else _restore_chat(db, auth.user.id, scenario.id if scenario else None, settings)
    return _ctx(auth, scenario=scenario, assignment=assignment, history=history,
                chat_session_id=str(chat.id) if chat and history else "")


@router.get("/chat")
def chat_page(request: Request, new: bool = False, auth: Auth = Depends(require_participant),
              db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    return templates.TemplateResponse(request, "chat.html", _chat_context(db, auth, settings, new))


@router.get("/scenarios/{scenario_id}")
def scenario_page(scenario_id: str, request: Request, new: bool = False, auth: Auth = Depends(require_participant),
                  db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    if not settings.scenarios_enabled:
        raise HTTPException(404)
    assignment = db.get(ScenarioAssignment, {"user_id": auth.user.id, "scenario_id": scenario_id})
    if assignment is None:
        raise HTTPException(404)
    return templates.TemplateResponse(request, "chat.html", _chat_context(
        db, auth, settings, new, scenario=assignment.scenario, assignment=assignment))


# ── Chat API ──
class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1)
    chat_session_id: uuid.UUID | None = None
    scenario_id: str | None = None
    client: str | None = None  # 'mobile' | 'desktop'


def _check_limits(db: Session, user_id, settings: Settings) -> None:
    last = db.scalar(select(func.max(Interaction.created_at)).where(Interaction.user_id == user_id))
    if last is not None:
        last = last if last.tzinfo else last.replace(tzinfo=timezone.utc)
        if (utcnow() - last).total_seconds() < settings.min_seconds_between_questions:
            raise HTTPException(429, "Sačekajte nekoliko sekundi prije sljedećeg pitanja.")
    today = _today_start()
    asked = db.scalar(select(func.count()).select_from(Interaction)
                      .where(Interaction.user_id == user_id, Interaction.created_at >= today))
    if asked >= settings.max_questions_per_day:
        raise HTTPException(429, "Dostigli ste dnevni broj pitanja. Hvala! Nastavite sutra.")
    used = db.scalar(select(func.coalesce(func.sum(func.coalesce(Interaction.prompt_tokens, 0) + func.coalesce(Interaction.completion_tokens, 0) + func.coalesce(Interaction.extra_prompt_tokens, 0) + func.coalesce(Interaction.extra_completion_tokens, 0)), 0))
                     .where(Interaction.created_at >= today))
    if used >= settings.daily_token_budget:
        raise HTTPException(503, "Testiranje je za danas pauzirano (dostignut dnevni limit). Pokušajte sutra.")


def _chat_history(db: Session, chat_id, turns: int) -> list[dict]:
    """The last `turns` answered questions of this chat, oldest first, as role/content messages."""
    if turns <= 0:
        return []
    rows = db.scalars(select(Interaction).where(Interaction.chat_session_id == chat_id, Interaction.error.is_(None))
                      .order_by(Interaction.created_at.desc()).limit(turns)).all()
    history = []
    for i in reversed(rows):
        history += [{"role": "user", "content": i.question}, {"role": "assistant", "content": i.answer or ""}]
    return history


@router.post("/api/chat")
def api_chat(body: ChatRequest, request: Request, auth: Auth = Depends(require_participant), _: Auth = Depends(verify_csrf),
             db: Session = Depends(get_db), settings: Settings = Depends(get_settings),
             backend: ChatBackend = Depends(get_backend)):
    user = auth.user
    question = " ".join(body.question.split())
    if not question:
        raise HTTPException(422, "Pitanje je prazno.")
    if len(question) > settings.max_question_chars:
        raise HTTPException(422, translate("Pitanje može imati najviše {n} znakova.", get_lang(request))
                            .format(n=settings.max_question_chars))
    _check_limits(db, user.id, settings)

    scenario = None
    if body.scenario_id:
        if not settings.scenarios_enabled:
            raise HTTPException(404, "Scenarij nije pronađen.")
        if db.get(ScenarioAssignment, {"user_id": user.id, "scenario_id": body.scenario_id}) is None:
            raise HTTPException(404, "Scenarij nije pronađen.")
        scenario = db.get(Scenario, body.scenario_id)

    chat = db.get(ChatSession, body.chat_session_id) if body.chat_session_id else None
    if chat is None or chat.user_id != user.id or chat.scenario_id != (scenario.id if scenario else None):
        client = body.client if body.client in ("mobile", "desktop") else None
        chat = ChatSession(user_id=user.id, scenario_id=scenario.id if scenario else None, client_info=client)
        db.add(chat)
        db.commit()

    earns_points = points.question_earns_points(db, user.id, question)
    try:
        outcome = backend.answer(question, scenario.ground_truth if scenario else None,
                                 _chat_history(db, chat.id, settings.pilot_history_turns))
        answer, fields, retrievals, sources = outcome.answer, outcome.fields, outcome.retrievals, outcome.sources
        related = outcome.related
    except Exception as exc:  # the engine normally returns errors in RAGResult; this is a last resort
        db.rollback()  # a failed query (e.g. the history) aborts the transaction; the error row must still be saved
        answer, retrievals, sources, related = USER_ERROR_MESSAGE, [], [], []
        fields = {"error": f"{type(exc).__name__}: {exc}"[:300]}

    interaction = Interaction(chat_session_id=chat.id, user_id=user.id, config_id=request.app.state.config_id,
                              scenario_id=scenario.id if scenario else None, question=question,
                              valid_for_points=earns_points, **fields)
    interaction.retrievals = [Retrieval(**r) for r in retrievals]
    if not fields.get("error"):
        interaction.sources = sources  # shown again when the chat is reopened
    db.add(interaction)
    if user.role == "student" and user.status == "consented":
        db.merge(user).status = "active"
    db.commit()

    awarded = 0
    if user.role == "student":
        awarded += points.award(db, user.id, "daily_session", "date", datetime.now(timezone.utc).date().isoformat())
        if earns_points and not fields.get("error"):
            awarded += points.award(db, user.id, "question", "interaction", str(interaction.id))

    return {
        "interaction_id": str(interaction.id),
        "chat_session_id": str(chat.id),
        "answer_html": str(render_markdown(answer)),
        # links can point into the wider second-pass list as well as the stored top_k
        "sources": source_links(sources, retrievals + (fields.get("extra_retrievals") or []), settings.kb_manifest_path),
        "related": source_links(related, retrievals + (fields.get("extra_retrievals") or []), settings.kb_manifest_path),
        "failed": bool(fields.get("error")),
        "uncertain": bool(fields.get("uncertain")),
        "points_awarded": awarded,
    }


class FeedbackRequest(BaseModel):
    interaction_id: uuid.UUID
    resolved: Literal[FEEDBACK_RESOLVED]
    correct: Literal[FEEDBACK_CORRECT]
    issues: list[Literal[FEEDBACK_ISSUES]] = Field(default_factory=list, max_length=len(FEEDBACK_ISSUES))
    alternative: Literal[FEEDBACK_ALTERNATIVES]
    comment: str | None = Field(None, max_length=2000)


@router.post("/api/feedback")
def api_feedback(body: FeedbackRequest, auth: Auth = Depends(require_participant), _: Auth = Depends(verify_csrf),
                 db: Session = Depends(get_db)):
    user = auth.user
    interaction = db.get(Interaction, body.interaction_id)
    if interaction is None or interaction.user_id != user.id:
        raise HTTPException(404, "Odgovor nije pronađen.")
    if interaction.feedback is not None:
        raise HTTPException(409, "Ovaj odgovor ste već ocijenili.")
    db.add(Feedback(interaction_id=interaction.id, user_id=user.id, form_version=FEEDBACK_FORM_VERSION,
                    resolved=body.resolved, correct=body.correct, issues=sorted(set(body.issues)),
                    alternative=body.alternative, comment=(body.comment or "").strip() or None))
    db.commit()

    awarded, scenario_done = 0, False
    if user.role == "student":
        # Points never depend on the rating values (roadmap Section 8.3)
        awarded += points.award(db, user.id, "feedback", "interaction", str(interaction.id))
        if interaction.scenario_id and scenarios.mark_completed(db, user.id, interaction.scenario_id):
            scenario_done = True
            awarded += points.award(db, user.id, "scenario_completed", "scenario", interaction.scenario_id)
            if all(a.completed_at for a in scenarios.assignments(db, user.id)):
                awarded += points.award(db, user.id, "scenario_set_completed", "once", "once")
    return {"ok": True, "points_awarded": awarded, "scenario_completed": scenario_done}


# ── Final questionnaire ──
@router.get("/questionnaire")
def questionnaire_form(request: Request, auth: Auth = Depends(require_participant), db: Session = Depends(get_db),
                       settings: Settings = Depends(get_settings)):
    done = db.scalar(select(QuestionnaireResponse.id).where(QuestionnaireResponse.user_id == auth.user.id))
    if done is None and not questionnaire_unlocked(db, auth.user.id, settings):
        return RedirectResponse("/dashboard", status_code=303)
    return templates.TemplateResponse(request, "questionnaire.html", _ctx(auth, items=SUS_ITEMS, choices=CHOICE_ITEMS, trust_item=TRUST_ITEM,
                                                                             done=done is not None))


@router.post("/questionnaire")
async def questionnaire_submit(request: Request, auth: Auth = Depends(require_participant),
                               _: Auth = Depends(verify_csrf), db: Session = Depends(get_db),
                               settings: Settings = Depends(get_settings)):
    user = auth.user
    if db.scalar(select(QuestionnaireResponse.id).where(QuestionnaireResponse.user_id == user.id)):
        return RedirectResponse("/dashboard", status_code=303)
    if not questionnaire_unlocked(db, user.id, settings):
        raise HTTPException(403, "Upitnik još nije otključan.")
    form = await request.form()
    lang = get_lang(request)
    answers, errors = parse_answers(form, lambda text: translate(text, lang))
    if errors:
        return templates.TemplateResponse(request, "questionnaire.html",
                                          _ctx(auth, items=SUS_ITEMS, choices=CHOICE_ITEMS, trust_item=TRUST_ITEM,
                                               done=False, errors=errors, values=form),
                                          status_code=422)
    answers["ui_lang"] = lang  # the language the questionnaire was shown in (SUS wording differs)
    db.add(QuestionnaireResponse(user_id=user.id, questionnaire_version=QUESTIONNAIRE_VERSION, answers=answers))
    if user.role == "student":
        db.merge(user).status = "completed"
    db.commit()
    if user.role == "student":
        points.award(db, user.id, "questionnaire", "once", "once")
    return RedirectResponse("/dashboard?questionnaire=1", status_code=303)
