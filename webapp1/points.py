"""
Participation points (roadmap Section 8). Rules are recommendations and editable by the admin.

Every award is a row in the append-only `point_events` ledger. The unique key
(user_id, rule_key, reference_id) makes awards idempotent; caps stop point farming.
Points never depend on what a student answers or how they rate an answer.
"""

import re
from datetime import datetime, time, timezone

from rapidfuzz import fuzz
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from webapp1.models import Interaction, PointEvent, PointRule

DEFAULT_RULES = [
    # key, description, points, max_per_day, max_per_user
    ("first_login", "Prva prijava i saglasnost", 10, None, 1),
    ("daily_session", "Prva sesija u danu", 5, 1, 7),
    ("question", "Postavljeno pitanje", 2, 20, None),
    ("feedback", "Ocjena odgovora", 3, None, None),
    ("scenario_completed", "Završen scenarij", 15, None, None),
    ("scenario_set_completed", "Završeni svi scenariji", 30, None, 1),
    ("questionnaire", "Završni upitnik", 25, None, 1),
    ("adjustment", "Ručna korekcija (administrator)", 0, None, None),
]


def seed_rules(db: Session) -> None:
    existing = set(db.scalars(select(PointRule.key)))
    for key, desc, pts, per_day, per_user in DEFAULT_RULES:
        if key not in existing:
            db.add(PointRule(key=key, description=desc, points=pts, max_per_day=per_day, max_per_user=per_user))
    db.commit()


def _start_of_day_utc(now: datetime) -> datetime:
    return datetime.combine(now.date(), time.min, tzinfo=timezone.utc)


def award(db: Session, user_id, rule_key: str, reference_type: str, reference_id: str,
          now: datetime | None = None) -> int:
    """Award points for one event. Returns the points added (0 if capped, inactive or duplicate)."""
    rule = db.get(PointRule, rule_key)
    if rule is None or not rule.active or rule.points == 0:
        return 0
    now = now or datetime.now(timezone.utc)
    base = select(func.count()).select_from(PointEvent).where(
        PointEvent.user_id == user_id, PointEvent.rule_key == rule_key)
    if rule.max_per_user is not None and db.scalar(base) >= rule.max_per_user:
        return 0
    if rule.max_per_day is not None and db.scalar(
            base.where(PointEvent.created_at >= _start_of_day_utc(now))) >= rule.max_per_day:
        return 0
    try:
        with db.begin_nested():
            db.add(PointEvent(user_id=user_id, rule_key=rule_key, rule_version=rule.version,
                              points=rule.points, reference_type=reference_type,
                              reference_id=str(reference_id), created_at=now))
        db.commit()
    except IntegrityError:
        db.rollback()
        return 0  # already awarded for this reference
    return rule.points


def adjust(db: Session, user_id, points: int, note: str, admin_ref: str) -> None:
    """Admin correction: a signed ledger entry, never an edit of existing rows."""
    rule = db.get(PointRule, "adjustment")
    db.add(PointEvent(user_id=user_id, rule_key="adjustment", rule_version=rule.version if rule else 1,
                      points=points, reference_type="adjustment", reference_id=admin_ref, note=note[:300]))
    db.commit()


def total(db: Session, user_id) -> int:
    return int(db.scalar(select(func.coalesce(func.sum(PointEvent.points), 0))
                         .where(PointEvent.user_id == user_id)) or 0)


# ── Validity filter for question points (roadmap Section 8.1) ──
_WORD = re.compile(r"\w+", re.UNICODE)


def question_earns_points(db: Session, user_id, question: str) -> bool:
    """At least 3 words and 15 characters, and not a near-duplicate of the user's last 10 questions."""
    text = " ".join(question.lower().split())
    if len(text) < 15 or len(_WORD.findall(text)) < 3:
        return False
    recent = db.scalars(select(Interaction.question).where(Interaction.user_id == user_id)
                        .order_by(Interaction.created_at.desc()).limit(10))
    return all(fuzz.ratio(text, " ".join(q.lower().split())) < 90 for q in recent)
