"""
Database models (roadmap Section 10).

Personal data (email, name, Google subject) lives only in `users`. Every research table
references users by id; research exports use the random `participant_id` instead.
"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON, Boolean, DateTime, Float, ForeignKey, Integer, SmallInteger, String, Text,
    UniqueConstraint, Index, Uuid, false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from webapp1.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


UserStatus = ("registered", "consented", "active", "completed", "withdrawn", "blocked")


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    participant_id: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    google_sub: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)  # stored lowercased
    display_name: Mapped[str | None] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="student")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="registered")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @property
    def has_consented(self) -> bool:
        return self.status in ("consented", "active", "completed")


class Consent(Base):
    __tablename__ = "consents"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    consent_version: Mapped[str] = mapped_column(String(64), nullable=False)
    accepted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class WebSession(Base):
    """Server-side login session. Only the SHA-256 hash of the cookie token is stored."""
    __tablename__ = "web_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    csrf_token: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    user: Mapped[User] = relationship()


class SystemConfig(Base):
    """A frozen chatbot configuration. Every interaction records which one answered it."""
    __tablename__ = "system_configs"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    model_key: Mapped[str] = mapped_column(String(16), nullable=False)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    rag_type: Mapped[str] = mapped_column(String(16), nullable=False)
    alpha: Mapped[float] = mapped_column(Float, nullable=False)
    top_k: Mapped[int] = mapped_column(Integer, nullable=False)
    similarity_threshold: Mapped[float] = mapped_column(Float, nullable=False)
    query_correction: Mapped[bool] = mapped_column(Boolean, nullable=False)
    uncertain_answers: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False)
    kb_version: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ChatSession(Base):
    __tablename__ = "chat_sessions"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    scenario_id: Mapped[str | None] = mapped_column(ForeignKey("scenarios.id"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    client_info: Mapped[str | None] = mapped_column(String(16))  # 'mobile' | 'desktop'


class Scenario(Base):
    __tablename__ = "scenarios"
    id: Mapped[str] = mapped_column(String(8), primary_key=True)  # P01..P40, U01..U10
    task_text: Mapped[str] = mapped_column(Text, nullable=False)
    answerable: Mapped[bool] = mapped_column(Boolean, nullable=False)
    ground_truth: Mapped[dict] = mapped_column(JSON, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ScenarioAssignment(Base):
    __tablename__ = "scenario_assignments"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    scenario_id: Mapped[str] = mapped_column(ForeignKey("scenarios.id"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    scenario: Mapped[Scenario] = relationship()


class Interaction(Base):
    __tablename__ = "interactions"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    chat_session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    scenario_id: Mapped[str | None] = mapped_column(ForeignKey("scenarios.id"))
    config_id: Mapped[str] = mapped_column(ForeignKey("system_configs.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    corrected_query: Mapped[str | None] = mapped_column(Text)
    rewritten_query: Mapped[str | None] = mapped_column(Text)            # follow-up rewritten from chat history
    query_corrections: Mapped[list | None] = mapped_column(JSON)
    answer: Mapped[str | None] = mapped_column(Text)
    fallback_used: Mapped[bool | None] = mapped_column(Boolean)
    refused: Mapped[bool | None] = mapped_column(Boolean)                 # final answer is a refusal
    initial_refused: Mapped[bool | None] = mapped_column(Boolean)         # the strict (paper) prompt refused
    uncertain: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    initial_answer: Mapped[str | None] = mapped_column(Text)              # the refusal replaced by an estimate
    extra_prompt_tokens: Mapped[int | None] = mapped_column(Integer)      # second (uncertain) pass
    extra_completion_tokens: Mapped[int | None] = mapped_column(Integer)
    extra_time_s: Mapped[float | None] = mapped_column(Float)
    extra_error: Mapped[str | None] = mapped_column(Text)
    extra_retrievals: Mapped[list | None] = mapped_column(JSON)          # wider list read by the second pass
    related_docs: Mapped[list | None] = mapped_column(JSON)              # "might help" documents shown with a refusal
    sources: Mapped[list | None] = mapped_column(JSON)                   # source labels shown under the answer
    retrieved_chunks: Mapped[int | None] = mapped_column(Integer)
    top_score: Mapped[float | None] = mapped_column(Float)
    latency_s: Mapped[float | None] = mapped_column(Float)
    retrieval_time_s: Mapped[float | None] = mapped_column(Float)
    generation_time_s: Mapped[float | None] = mapped_column(Float)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer)
    completion_tokens: Mapped[int | None] = mapped_column(Integer)
    token_source: Mapped[str | None] = mapped_column(String(32))
    tokens_per_second: Mapped[float | None] = mapped_column(Float)
    hit_at_1: Mapped[bool | None] = mapped_column(Boolean)
    hit_at_3: Mapped[bool | None] = mapped_column(Boolean)
    hit_at_5: Mapped[bool | None] = mapped_column(Boolean)
    reciprocal_rank: Mapped[float | None] = mapped_column(Float)
    error: Mapped[str | None] = mapped_column(Text)
    valid_for_points: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    points_visible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    retrievals: Mapped[list["Retrieval"]] = relationship(cascade="all, delete-orphan", order_by="Retrieval.rank")
    feedback: Mapped["Feedback | None"] = relationship(back_populates="interaction", uselist=False)

    __table_args__ = (Index("ix_interactions_user_created", "user_id", "created_at"),
                      Index("ix_interactions_scenario", "scenario_id"))


class Retrieval(Base):
    __tablename__ = "retrievals"
    interaction_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("interactions.id", ondelete="CASCADE"), primary_key=True)
    rank: Mapped[int] = mapped_column(Integer, primary_key=True)
    doc_key: Mapped[str] = mapped_column(String(300), nullable=False)
    source: Mapped[str | None] = mapped_column(String(300))
    score: Mapped[float | None] = mapped_column(Float)
    is_relevant: Mapped[bool | None] = mapped_column(Boolean)


class Feedback(Base):
    __tablename__ = "feedback"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    interaction_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("interactions.id", ondelete="CASCADE"), unique=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    form_version: Mapped[str | None] = mapped_column(String(8))  # v2 = research form; NULL = legacy rows
    resolved: Mapped[str | None] = mapped_column(String(8))       # yes | partly | no (support efficiency)
    correct: Mapped[str | None] = mapped_column(String(16))       # yes | partly | no | dont_know (RQ2, RQ3)
    issues: Mapped[list | None] = mapped_column(JSON)             # subset of research.FEEDBACK_ISSUES (RQ1, RQ2)
    alternative: Mapped[str | None] = mapped_column(String(20))   # research.FEEDBACK_ALTERNATIVES (deflection)
    comment: Mapped[str | None] = mapped_column(Text)
    # legacy v1 form (kept so earlier rows stay readable)
    helpful: Mapped[bool | None] = mapped_column(Boolean)
    addressed_question: Mapped[bool | None] = mapped_column(Boolean)
    rating: Mapped[int | None] = mapped_column(SmallInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    interaction: Mapped[Interaction] = relationship(back_populates="feedback")


class QuestionnaireResponse(Base):
    __tablename__ = "questionnaire_responses"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    questionnaire_version: Mapped[str] = mapped_column(String(32), nullable=False)
    answers: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PointRule(Base):
    __tablename__ = "point_rules"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    description: Mapped[str] = mapped_column(String(200), nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    max_per_day: Mapped[int | None] = mapped_column(Integer)
    max_per_user: Mapped[int | None] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PointEvent(Base):
    """Append-only points ledger. The unique key makes every award idempotent."""
    __tablename__ = "point_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    rule_key: Mapped[str] = mapped_column(ForeignKey("point_rules.key"), nullable=False)
    rule_version: Mapped[int] = mapped_column(Integer, nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_type: Mapped[str] = mapped_column(String(20), nullable=False)
    reference_id: Mapped[str] = mapped_column(String(80), nullable=False)
    note: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (UniqueConstraint("user_id", "rule_key", "reference_id", name="uq_point_award"),
                      Index("ix_point_events_user", "user_id"))


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    details: Mapped[dict | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class LoginFailure(Base):
    """Rejected sign-ins: only the reason and the email domain, never the full address."""
    __tablename__ = "login_failures"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    email_domain: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
