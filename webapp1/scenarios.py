"""
Testing scenarios built from the paper's ground-truth set (roadmap Section 9.3).

The student sees only an information need (webapp1/data/scenario_tasks.json) and asks in their own
words. Ground truth comes from chatbot/data/eval_questions.json, so Hit@k and MRR are computed
exactly as in the paper.
"""

import json
import random
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from webapp1.config import Settings
from webapp1.models import Scenario, ScenarioAssignment

GROUND_TRUTH_KEYS = ("answerable", "relevant_files", "relevant_contains", "relevant_doc_ids",
                     "source_page", "expected_answer", "answer_keyphrases")


def seed_scenarios(db: Session, settings: Settings) -> int:
    """Insert or update scenarios from the two JSON files. Returns the number of scenarios."""
    questions = json.loads(open(settings.eval_questions_path, encoding="utf-8").read())["questions"]
    tasks = json.loads(open(settings.scenario_tasks_path, encoding="utf-8").read())["tasks"]
    count = 0
    for q in questions:
        task = tasks.get(q["id"], "").strip()
        if not task:
            continue
        gt = {k: q.get(k) for k in GROUND_TRUTH_KEYS}
        row = db.get(Scenario, q["id"])
        if row is None:
            db.add(Scenario(id=q["id"], task_text=task, answerable=q["answerable"], ground_truth=gt))
        else:
            row.task_text, row.answerable, row.ground_truth = task, q["answerable"], gt
        count += 1
    db.commit()
    return count


def assign_scenarios(db: Session, user_id, settings: Settings, rng: random.Random | None = None) -> list[str]:
    """Give a student a balanced set: the least-assigned answerable and unanswerable scenarios."""
    existing = list(db.scalars(select(ScenarioAssignment.scenario_id)
                               .where(ScenarioAssignment.user_id == user_id)))
    if existing:
        return existing
    rng = rng or random.Random()
    load = dict(db.execute(select(ScenarioAssignment.scenario_id, func.count())
                           .group_by(ScenarioAssignment.scenario_id)).all())
    active = list(db.scalars(select(Scenario).where(Scenario.active.is_(True))))

    def pick(pool: list[Scenario], n: int) -> list[Scenario]:
        rng.shuffle(pool)  # random tie-break among equally used scenarios
        return sorted(pool, key=lambda s: load.get(s.id, 0))[:n]

    n_total = settings.scenarios_per_student
    chosen = pick([s for s in active if not s.answerable], 1 if n_total > 1 else 0)
    chosen += pick([s for s in active if s.answerable], n_total - len(chosen))
    rng.shuffle(chosen)
    for pos, s in enumerate(chosen):
        db.add(ScenarioAssignment(user_id=user_id, scenario_id=s.id, position=pos))
    db.commit()
    return [s.id for s in chosen]


def assignments(db: Session, user_id) -> list[ScenarioAssignment]:
    return list(db.scalars(select(ScenarioAssignment).where(ScenarioAssignment.user_id == user_id)
                           .order_by(ScenarioAssignment.position)))


def mark_completed(db: Session, user_id, scenario_id: str) -> bool:
    """Mark a scenario completed. Returns True only the first time."""
    a = db.get(ScenarioAssignment, {"user_id": user_id, "scenario_id": scenario_id})
    if a is None or a.completed_at is not None:
        return False
    a.completed_at = datetime.now(timezone.utc)
    db.commit()
    return True
