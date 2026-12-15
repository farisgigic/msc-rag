"""
Google sign-in (OpenID Connect, authorization code flow) via Authlib (roadmap Section 6).

The `hd` request parameter only pre-selects the IBU account in Google's chooser; the decision is
made by security.check_google_claims() on the validated ID token.
"""

from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from webapp1.config import Settings, get_settings
from webapp1.db import get_db
from webapp1.models import LoginFailure, User
from webapp1.security import (SESSION_COOKIE, check_google_claims, create_session, email_domain,
                             new_participant_id, revoke_session)
from webapp1.templating import templates

router = APIRouter(prefix="/auth")
oauth = OAuth()
_registered = False


def _google(settings: Settings):
    global _registered
    if not _registered:
        oauth.register(
            name="google",
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_id=settings.google_client_id, client_secret=settings.google_client_secret,
            client_kwargs={"scope": "openid email profile"},
        )
        _registered = True
    return oauth.google


@router.get("/login")
async def login(request: Request, settings: Settings = Depends(get_settings)):
    if not settings.google_client_id:
        if settings.dev_login_enabled and not settings.is_production:
            return RedirectResponse("/auth/dev-login", status_code=303)
        raise HTTPException(503, "Google prijava nije konfigurisana.")
    redirect_uri = settings.public_base_url.rstrip("/") + "/auth/callback"
    return await _google(settings).authorize_redirect(
        request, redirect_uri, hd=settings.allowed_student_domain, prompt="select_account")


@router.get("/callback")
async def callback(request: Request, db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    try:
        token = await _google(settings).authorize_access_token(request)
    except OAuthError:
        return RedirectResponse("/auth/error?reason=oauth_failed", status_code=303)
    claims = token.get("userinfo") or {}
    return complete_login(db, settings, dict(claims))


def complete_login(db: Session, settings: Settings, claims: dict) -> RedirectResponse:
    """Shared by Google and dev login: check claims, upsert the user, start a session."""
    check = check_google_claims(claims, settings)
    if not check.ok:
        db.add(LoginFailure(reason=check.reason, email_domain=email_domain(str(claims.get("email", "")))))
        db.commit()
        return RedirectResponse(f"/auth/error?reason={check.reason}", status_code=303)

    email = str(claims["email"]).lower()
    user = db.scalar(select(User).where(User.google_sub == str(claims["sub"])))
    if user is None:
        user = db.scalar(select(User).where(User.email == email))
    if user is None:
        pid = new_participant_id()
        while db.scalar(select(User.id).where(User.participant_id == pid)):
            pid = new_participant_id()
        user = User(participant_id=pid, google_sub=str(claims["sub"]), email=email,
                    display_name=(claims.get("name") or "")[:200] or None, role=check.role)
        db.add(user)
    else:
        if user.status == "blocked":
            return RedirectResponse("/auth/error?reason=blocked", status_code=303)
        if user.google_sub.startswith("pending:"):  # pre-registered by an admin
            user.google_sub = str(claims["sub"])
        user.role = check.role  # admin access follows ADMIN_EMAILS at every login
        user.email = email
    db.commit()

    token = create_session(db, user, settings)
    target = "/admin" if user.role == "admin" else ("/dashboard" if user.has_consented else "/consent")
    response = RedirectResponse(target, status_code=303)
    response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax",
                        secure=settings.public_base_url.startswith("https://"),
                        max_age=settings.session_max_days * 86400, path="/")
    return response


@router.post("/logout")
async def logout(request: Request, db: Session = Depends(get_db)):
    revoke_session(db, request.cookies.get(SESSION_COOKIE))
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


ERROR_MESSAGES = {
    "wrong_domain": "Učešće je moguće samo sa studentskim IBU računom (@stu.ibu.edu.ba). "
                    "Odjavite se iz ličnog Google računa i prijavite se studentskim.",
    "not_workspace_account": "Ovaj račun nije IBU studentski Google račun. Prijavite se sa adresom @stu.ibu.edu.ba.",
    "email_not_verified": "Google nije potvrdio vašu email adresu. Pokušajte ponovo sa studentskim računom.",
    "missing_email": "Google nije poslao email adresu. Pokušajte ponovo.",
    "blocked": "Vaš pristup je onemogućen. Kontaktirajte istraživača.",
    "oauth_failed": "Prijava nije uspjela ili je prekinuta. Pokušajte ponovo.",
}


@router.get("/error")
async def auth_error(request: Request, reason: str = ""):
    message = ERROR_MESSAGES.get(reason, "Prijava nije uspjela.")
    return templates.TemplateResponse(request, "auth_error.html", {"message": message}, status_code=403)


# ── Local development only: sign in without Google ──
def _dev_only(settings: Settings = Depends(get_settings)) -> Settings:
    if not settings.dev_login_enabled or settings.is_production:
        raise HTTPException(404)
    return settings


@router.get("/dev-login")
async def dev_login_form(request: Request, settings: Settings = Depends(_dev_only)):
    return templates.TemplateResponse(request, "dev_login.html", {"domain": settings.allowed_student_domain})


@router.post("/dev-login")
async def dev_login(email: str = Form(...), name: str = Form(""), db: Session = Depends(get_db),
                    settings: Settings = Depends(_dev_only)):
    email = email.strip().lower()
    domain = email_domain(email)
    claims = {"sub": f"dev-{email}", "email": email, "email_verified": True, "name": name or None}
    if domain == settings.allowed_student_domain:
        claims["hd"] = domain  # simulates a Workspace account
    return complete_login(db, settings, claims)
