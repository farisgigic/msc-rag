"""
Sign-in checks, server-side sessions and CSRF (roadmap Sections 6.2–6.4).

The domain rule is enforced here, on the server, on claims from an ID token that Authlib
has already validated (signature, issuer, audience, expiry, nonce).
"""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from webapp1.config import Settings
from webapp1.models import User, WebSession, utcnow

SESSION_COOKIE = "ibu1_session"
# Crockford-style alphabet without ambiguous characters (0/O, 1/I/L)
_PID_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


@dataclass(frozen=True)
class ClaimCheck:
    ok: bool
    role: str = ""
    reason: str = ""  # machine-readable reason for rejections


def _as_bool(value) -> bool:
    # Google sends a JSON boolean; tolerate the string form some libraries produce
    return value is True or (isinstance(value, str) and value.lower() == "true")


def check_google_claims(claims: dict, settings: Settings) -> ClaimCheck:
    """Decide whether a validated Google ID token may sign in, and with which role."""
    email = str(claims.get("email", "")).strip().lower()
    if not email or "@" not in email or not claims.get("sub"):
        return ClaimCheck(False, reason="missing_email")
    if not _as_bool(claims.get("email_verified")):
        return ClaimCheck(False, reason="email_not_verified")

    # Admins: explicit allowlist, checked at every login
    if email in settings.admin_email_set:
        return ClaimCheck(True, role="admin")

    domain = settings.allowed_student_domain.lower()
    local, _, email_domain = email.rpartition("@")
    hosted_domain = str(claims.get("hd", "")).lower()
    if email_domain != domain or not local:
        return ClaimCheck(False, reason="wrong_domain")
    # `hd` is present only for Google Workspace accounts; personal Gmail has none
    if hosted_domain != domain:
        return ClaimCheck(False, reason="not_workspace_account")
    return ClaimCheck(True, role="student")


def email_domain(email: str) -> str:
    return email.rpartition("@")[2].lower()[:255] if "@" in email else ""


def new_participant_id() -> str:
    return "P-" + "".join(secrets.choice(_PID_ALPHABET) for _ in range(6))


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, user: User, settings: Settings) -> str:
    """Create a server-side session and return the raw cookie token."""
    token = secrets.token_urlsafe(32)
    now = utcnow()
    db.add(WebSession(
        token_hash=_hash_token(token), user_id=user.id, csrf_token=secrets.token_urlsafe(24),
        created_at=now, last_used_at=now, expires_at=now + timedelta(days=settings.session_max_days),
    ))
    db.commit()
    return token


def _aware(dt: datetime) -> datetime:
    # SQLite returns naive datetimes; treat them as UTC
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def load_session(db: Session, token: str | None, settings: Settings) -> WebSession | None:
    if not token:
        return None
    ws = db.get(WebSession, _hash_token(token))
    if ws is None or ws.revoked:
        return None
    now = utcnow()
    if _aware(ws.expires_at) <= now or now - _aware(ws.last_used_at) > timedelta(minutes=settings.session_idle_minutes):
        ws.revoked = True
        db.commit()
        return None
    if ws.user.status == "blocked":
        return None
    # Refresh at most once a minute to limit writes
    if now - _aware(ws.last_used_at) > timedelta(seconds=60):
        ws.last_used_at = now
        ws.user.last_seen_at = now
        db.commit()
    return ws


def revoke_session(db: Session, token: str | None) -> None:
    if not token:
        return
    ws = db.get(WebSession, _hash_token(token))
    if ws:
        ws.revoked = True
        db.commit()


def revoke_all_sessions(db: Session, user_id) -> None:
    for ws in db.scalars(select(WebSession).where(WebSession.user_id == user_id, WebSession.revoked.is_(False))):
        ws.revoked = True
    db.commit()


def csrf_valid(ws: WebSession, provided: str | None) -> bool:
    return bool(provided) and hmac.compare_digest(ws.csrf_token, provided)
