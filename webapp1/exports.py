"""
Data exports (roadmap Section 14).

research_zip():       pseudonymous research data keyed by participant_id. No email, name or Google id;
                      free text is scrubbed. Only students who consented and did not withdraw.
participation_csv():  participant list WITH emails, for awarding credit. Never mix with research data.
"""

import csv
import io
import json
import zipfile
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from webapp1 import points
from webapp1.models import (ChatSession, Feedback, Interaction, QuestionnaireResponse, Retrieval,
                           ScenarioAssignment, SystemConfig, User)
from webapp1.questionnaire import CHOICE_ITEMS
from webapp1.research import FEEDBACK_ISSUES, question_lang, scrub_pii

CHOICE_FIELDS = [c[0] for c in CHOICE_ITEMS]

RESEARCH_STATUSES = ("consented", "active", "completed")

INTERACTION_COLUMNS = [
    "interaction_id", "participant_id", "chat_session_id", "scenario_id", "config_id", "created_at",
    "question", "question_lang", "rewritten_query", "corrected_query", "query_corrections", "answer", "fallback_used", "refused",
    "initial_refused", "uncertain", "initial_answer", "extra_prompt_tokens", "extra_completion_tokens", "extra_time_s",
    "extra_error", "extra_retrievals", "related_docs",
    "retrieved_chunks", "top_score", "latency_s", "retrieval_time_s", "generation_time_s",
    "prompt_tokens", "completion_tokens", "token_source", "tokens_per_second",
    "hit_at_1", "hit_at_3", "hit_at_5", "reciprocal_rank", "error", "valid_for_points", "points_visible",
]

DATA_DICTIONARY = """IBU RAG pilot — research export
Generated: {generated}
Rows include only students who consented and did not withdraw. Admin test traffic is excluded.
participant_id is a random pseudonym; the mapping to identities is not part of this export.
Free text (questions, answers, comments) was scrubbed for e-mail addresses, phone numbers and long digit sequences.

interactions.csv   one row per question. Timings in seconds. tokens from the provider API when token_source=api.
                   hit_at_k / reciprocal_rank only for answerable scenario questions (same relevance rule as the paper).
                   refused = final answer is the fixed refusal (REFUSAL_RE) or a retrieval fallback.
                   initial_refused = the strict (paper) prompt refused; uncertain = a second pass replaced that
                   refusal with a labelled estimate (initial_answer keeps the refusal; extra_* = second call).
                   extra_retrievals = JSON [{{rank, doc_key, score}}] the second pass read (wider than retrievals.csv
                   in '-uncN' configurations). related_docs = documents offered as "might help" links with a refusal.
retrievals.csv     ranked retrieved chunks per interaction (doc_key = file#p<0-based page>); is_relevant for scenarios.
feedback.csv       student feedback per answer. form_version=v2 rows use the research form below; rows with an empty
                   form_version come from the earlier form (legacy_* columns) and should be analysed separately.
                     resolved     yes/partly/no         did the answer solve the student's question
                                                        -> support efficiency (first-contact resolution rate)
                     correct      yes/partly/no/dont_know  perceived correctness -> RQ2; split by question_lang -> RQ3
                     issue_*      0/1, only asked when resolved != yes or correct in (partly, no):
                                  wrong_info (hallucination, RQ2), incomplete (chunking/context, RQ1/RQ2),
                                  off_topic (retrieval miss, RQ1), false_refusal (refusal calibration, RQ1/RQ2),
                                  unclear (answer clarity, RQ2)
                     alternative  student_services/professor/website_docs/colleague/none
                                  where the student would otherwise have asked -> deflected support contacts
feedback_analysis.csv  one row per v2-rated answer: the interaction (language, refusal, retrieval score, top-1
                   source, latency) joined with the student's ratings. Start the analysis here.
                   question_lang is a word-list heuristic (bs/en/unknown); check a sample by hand.
questionnaire.csv  one row per participant (version sus-bs-draft-v1; v0 rows lack the profile items).
                     ui_lang         bs/en  language the questionnaire was shown in (en = original SUS wording);
                                            rows from before the language switch are bs
                     study_cycle     bachelor/master/phd                      -> segmentation
                     ss_frequency    never/1_2_semester/more                  -> support baseline (how often students
                     ss_wait         same_day/1_2_days/3plus_days/unknown        contact Student Services, how long they wait)
                     preferred_lang  bs/en/same                               -> RQ3 moderator
                     would_use       yes/unsure/no  instead of Student Services -> support deflection
                     sus1..sus10 (1–5), sus_score (0–100, Brooke 1996; benchmark 68), trust (1–5, RQ2), satisfaction (1–5)
                     n_questions, en_question_share, n_rated_v2, resolved_yes_share, correct_yes_share:
                     computed from the same participant's chat, to correlate attitudes with experienced quality.
scenarios.csv      scenario assignment and completion per participant.
system_configs.csv the frozen chatbot configurations (prompt_version / kb_version are content hashes).
"""


def _csv(rows: list[list], header: list[str]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")  # BOM so Excel shows č/ć/š correctly


def _research_users(db: Session) -> dict:
    return {u.id: u.participant_id for u in db.scalars(
        select(User).where(User.role == "student", User.status.in_(RESEARCH_STATUSES)))}


ISSUE_COLUMNS = [f"issue_{k}" for k in FEEDBACK_ISSUES]
FEEDBACK_COLUMNS = ["interaction_id", "participant_id", "form_version", "resolved", "correct", "issues", *ISSUE_COLUMNS,
                    "alternative", "comment", "legacy_helpful", "legacy_addressed_question", "legacy_rating", "created_at"]
ANALYSIS_COLUMNS = ["interaction_id", "participant_id", "created_at", "config_id", "question_lang", "question",
                    "refused", "initial_refused", "uncertain", "retrieved_chunks", "top_score", "top1_source",
                    "latency_s", "resolved", "correct", *ISSUE_COLUMNS, "alternative"]


def _issue_flags(f: Feedback) -> list:
    """One 0/1 column per issue; blank for legacy rows that never asked."""
    if f.form_version is None:
        return [None] * len(FEEDBACK_ISSUES)
    return [int(k in (f.issues or [])) for k in FEEDBACK_ISSUES]


def _analysis_rows(db: Session, feedback: list[Feedback], interactions: dict, pid: dict) -> list[list]:
    """One flat row per answer rated with the v2 form: system behaviour + student judgement, ready for pandas/SPSS."""
    rated = [f for f in feedback if f.form_version and f.interaction_id in interactions]
    top1 = {r.interaction_id: r.source for r in db.scalars(
        select(Retrieval).where(Retrieval.rank == 1, Retrieval.interaction_id.in_([f.interaction_id for f in rated])))} if rated else {}
    rows = []
    for f in rated:
        i = interactions[f.interaction_id]
        rows.append([str(i.id), pid[f.user_id], i.created_at.isoformat(), i.config_id, question_lang(i.question),
                     scrub_pii(i.question), i.refused, i.initial_refused, i.uncertain, i.retrieved_chunks, i.top_score,
                     top1.get(i.id), i.latency_s, f.resolved, f.correct, *_issue_flags(f), f.alternative])
    return rows


QUESTIONNAIRE_COLUMNS = ["participant_id", "version", "ui_lang", *CHOICE_FIELDS, *[f"sus{i}" for i in range(1, 11)], "sus_score",
                         "trust", "satisfaction", "comment", "created_at",
                         "n_questions", "en_question_share", "n_rated_v2", "resolved_yes_share", "correct_yes_share"]


def _share(items: list, pred) -> float | None:
    return round(sum(1 for x in items if pred(x)) / len(items), 4) if items else None


def _questionnaire_rows(db: Session, ids: list, pid: dict, interactions: list, feedback: list) -> list[list]:
    """One row per participant: answers + what they experienced in the chat (to correlate attitude with behaviour)."""
    rows = []
    for q in (db.scalars(select(QuestionnaireResponse).where(QuestionnaireResponse.user_id.in_(ids))) if ids else []):
        a = q.answers
        mine = [i for i in interactions if i.user_id == q.user_id]
        rated = [f for f in feedback if f.user_id == q.user_id and f.form_version]
        rows.append([pid[q.user_id], q.questionnaire_version, a.get("ui_lang", "bs"), *[a.get(c) for c in CHOICE_FIELDS], *a.get("sus", []),
                     a.get("sus_score"), a.get("trust"), a.get("satisfaction"), scrub_pii(a.get("comment")),
                     q.created_at.isoformat(), len(mine), _share(mine, lambda i: question_lang(i.question) == "en"),
                     len(rated), _share(rated, lambda f: f.resolved == "yes"), _share(rated, lambda f: f.correct == "yes")])
    return rows


def research_zip(db: Session) -> bytes:
    pid = _research_users(db)
    ids = list(pid)
    interactions = list(db.scalars(select(Interaction).where(Interaction.user_id.in_(ids))
                                   .order_by(Interaction.created_at))) if ids else []
    i_ids = [i.id for i in interactions]

    i_rows = []
    for i in interactions:
        row = {c: getattr(i, c, None) for c in INTERACTION_COLUMNS if hasattr(i, c)}
        row.update(interaction_id=str(i.id), participant_id=pid[i.user_id], chat_session_id=str(i.chat_session_id),
                   created_at=i.created_at.isoformat(), question=scrub_pii(i.question),
                   question_lang=question_lang(i.question),
                   rewritten_query=scrub_pii(i.rewritten_query), corrected_query=scrub_pii(i.corrected_query), answer=scrub_pii(i.answer),
                   initial_answer=scrub_pii(i.initial_answer),
                   query_corrections=json.dumps(i.query_corrections or [], ensure_ascii=False),
                   extra_retrievals=json.dumps(i.extra_retrievals, ensure_ascii=False) if i.extra_retrievals else None,
                   related_docs=";".join(i.related_docs or []) or None)
        i_rows.append([row.get(c) for c in INTERACTION_COLUMNS])

    r_rows = [[str(r.interaction_id), r.rank, r.doc_key, r.source, r.score, r.is_relevant]
              for r in db.scalars(select(Retrieval).where(Retrieval.interaction_id.in_(i_ids))
                                  .order_by(Retrieval.interaction_id, Retrieval.rank))] if i_ids else []
    feedback = list(db.scalars(select(Feedback).where(Feedback.user_id.in_(ids)).order_by(Feedback.created_at))) if ids else []
    f_rows = [[str(f.interaction_id), pid[f.user_id], f.form_version, f.resolved, f.correct, ";".join(f.issues or []),
               *_issue_flags(f), f.alternative, scrub_pii(f.comment), f.helpful, f.addressed_question, f.rating,
               f.created_at.isoformat()] for f in feedback]
    a_rows = _analysis_rows(db, feedback, {i.id: i for i in interactions}, pid)
    q_rows = _questionnaire_rows(db, ids, pid, interactions, feedback)
    s_rows = [[pid[a.user_id], a.scenario_id, a.position, a.assigned_at.isoformat(),
               a.completed_at.isoformat() if a.completed_at else ""]
              for a in db.scalars(select(ScenarioAssignment).where(ScenarioAssignment.user_id.in_(ids)))] if ids else []
    c_rows = [[c.id, c.model_key, c.model_name, c.rag_type, c.alpha, c.top_k, c.similarity_threshold,
               c.query_correction, c.uncertain_answers, c.prompt_version, c.kb_version, c.created_at.isoformat()]
              for c in db.scalars(select(SystemConfig))]

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("README.txt", DATA_DICTIONARY.format(generated=datetime.now(timezone.utc).isoformat()))
        z.writestr("interactions.csv", _csv(i_rows, INTERACTION_COLUMNS))
        z.writestr("retrievals.csv", _csv(r_rows, ["interaction_id", "rank", "doc_key", "source", "score", "is_relevant"]))
        z.writestr("feedback.csv", _csv(f_rows, FEEDBACK_COLUMNS))
        z.writestr("feedback_analysis.csv", _csv(a_rows, ANALYSIS_COLUMNS))
        z.writestr("questionnaire.csv", _csv(q_rows, QUESTIONNAIRE_COLUMNS))
        z.writestr("scenarios.csv", _csv(s_rows, ["participant_id", "scenario_id", "position", "assigned_at", "completed_at"]))
        z.writestr("system_configs.csv", _csv(c_rows, ["config_id", "model_key", "model_name", "rag_type", "alpha", "top_k",
                                                       "similarity_threshold", "query_correction", "uncertain_answers", "prompt_version",
                                                       "kb_version", "created_at"]))
    return out.getvalue()


def participation_csv(db: Session) -> bytes:
    """Contains personal data. For awarding participation credit only."""
    rows = []
    for u in db.scalars(select(User).where(User.role == "student").order_by(User.created_at)):
        questions = db.scalar(select(func.count()).select_from(Interaction).where(Interaction.user_id == u.id))
        sessions = db.scalar(select(func.count()).select_from(ChatSession).where(ChatSession.user_id == u.id))
        done = db.scalar(select(func.count()).select_from(ScenarioAssignment).where(
            ScenarioAssignment.user_id == u.id, ScenarioAssignment.completed_at.is_not(None)))
        assigned = db.scalar(select(func.count()).select_from(ScenarioAssignment).where(ScenarioAssignment.user_id == u.id))
        rows.append([u.participant_id, u.email, u.display_name, u.status, u.created_at.isoformat(),
                     u.last_seen_at.isoformat() if u.last_seen_at else "", sessions, questions,
                     f"{done}/{assigned}", points.total(db, u.id)])
    return _csv(rows, ["participant_id", "email", "name", "status", "registered", "last_seen", "sessions",
                       "questions", "scenarios_completed", "points"])
