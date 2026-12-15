"""
Request dependencies that enforce authentication, consent, roles and CSRF on every route
(roadmap Section 6.4). Pages redirect; API routes return JSON errors.
"""

from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from webapp1.config import Settings, get_settings
from webapp1.db import get_db
from webapp1.models import User, WebSession
from webapp1.security import SESSION_COOKIE, csrf_valid, load_session


@dataclass
class Auth:
    session: WebSession
    user: User

    @property
    def csrf_token(self) -> str:
        return self.session.csrf_token


def _redirect(url: str) -> HTTPException:
    return HTTPException(status_code=303, headers={"Location": url})


def optional_auth(request: Request, db: Session = Depends(get_db),
                  settings: Settings = Depends(get_settings)) -> Auth | None:
    ws = load_session(db, request.cookies.get(SESSION_COOKIE), settings)
    return Auth(ws, ws.user) if ws else None


def _is_api(request: Request) -> bool:
    return request.url.path.startswith("/api/")


def require_login(request: Request, auth: Auth | None = Depends(optional_auth)) -> Auth:
    if auth is None:
        if _is_api(request):
            raise HTTPException(401, "Niste prijavljeni.")
        raise _redirect("/")
    return auth


def require_participant(request: Request, auth: Auth = Depends(require_login)) -> Auth:
    """A signed-in user who may use the chatbot: a consented student, or an admin (for testing)."""
    user = auth.user
    if user.role == "admin":
        return auth
    if not user.has_consented:  # includes 'withdrawn': they may consent again
        if _is_api(request):
            raise HTTPException(403, "Potrebna je saglasnost za učešće.")
        raise _redirect("/consent")
    return auth


def require_admin(auth: Auth | None = Depends(optional_auth)) -> Auth:
    # 404, not 403: the admin area is not discoverable for students
    if auth is None or auth.user.role != "admin":
        raise HTTPException(404)
    return auth


async def verify_csrf(request: Request, auth: Auth = Depends(require_login)) -> Auth:
    """For state-changing requests: header X-CSRF-Token (fetch) or form field csrf_token."""
    provided = request.headers.get("x-csrf-token")
    if not provided and request.headers.get("content-type", "").startswith(
            ("application/x-www-form-urlencoded", "multipart/form-data")):
        form = await request.form()
        provided = form.get("csrf_token")
    if not csrf_valid(auth.session, provided):
        raise HTTPException(403, "Neispravan sigurnosni token. Osvježite stranicu.")
    return auth
