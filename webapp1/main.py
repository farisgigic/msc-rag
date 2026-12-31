"""
IBU RAG pilot web app.

Run locally (from the project root):
    chatbot/venv/bin/uvicorn webapp1.main:app --reload
See webapp1/README.md for setup, and IMPLEMENTATION_ROADMAP.md for the design.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from webapp1 import auth, points, routes_admin, routes_student, scenarios
from webapp1.chat_service import ChatBackend, resolve_config_id, sync_system_config
from webapp1.config import WEBAPP_DIR, Settings, get_settings
from webapp1.db import Base, SessionLocal, engine
from webapp1.i18n import get_lang, translate
from webapp1.templating import templates

log = logging.getLogger("webapp1")

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; "
       "frame-ancestors 'none'; base-uri 'self'; form-action 'self'")


def create_app(settings: Settings | None = None, backend: ChatBackend | None = None,
               load_backend: bool = True) -> FastAPI:
    settings = settings or get_settings()
    settings.check_production_safety()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if not settings.is_production:
            Base.metadata.create_all(engine)  # production uses Alembic migrations
        with SessionLocal() as db:
            points.seed_rules(db)
            n = scenarios.seed_scenarios(db, settings)
            log.info("Seeded %d scenarios", n)
            chat_backend = backend
            if chat_backend is None and load_backend:
                try:
                    from webapp1.chat_service import RagChatBackend
                    chat_backend = RagChatBackend(settings)
                    chat_backend.warm_up()
                except Exception:
                    log.exception("RAG engine failed to load; chat is disabled")
                    chat_backend = None
            app.state.config_id = None
            if chat_backend is not None:
                values = chat_backend.config_values()
                app.state.config_id = resolve_config_id(settings.pilot_config_id, values,
                                                         settings.pilot_uncertain_top_k,
                                                         settings.pilot_correction_mode,
                                                         settings.pilot_bm25_tokenizer,
                                                         settings.pilot_query_translate,
                                                         getattr(chat_backend, "pipeline_values", dict)())
                sync_system_config(db, app.state.config_id, values)
                log.info("Pilot configuration: %s", app.state.config_id)
            app.state.chat_backend = chat_backend
        yield

    app = FastAPI(title="IBU RAG pilot", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.dependency_overrides[get_settings] = lambda: settings  # routes see the settings this app was built with
    app.state.settings = settings                              # ... and so do the templates
    # Only used for the OAuth state/nonce during Google sign-in; login sessions are server-side.
    app.add_middleware(SessionMiddleware, secret_key=settings.session_secret, session_cookie="ibu1_oauth",
                       same_site="lax", https_only=settings.public_base_url.startswith("https://"), max_age=600)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("Content-Security-Policy", CSP)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        if settings.public_base_url.startswith("https://"):
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        if request.url.path.startswith(("/admin", "/api/")):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.exception_handler(HTTPException)
    async def html_errors(request: Request, exc: HTTPException):
        if exc.status_code < 400:
            return await http_exception_handler(request, exc)
        lang = get_lang(request)
        if request.url.path.startswith("/api/"):
            if isinstance(exc.detail, str):
                exc = HTTPException(exc.status_code, translate(exc.detail, lang), headers=exc.headers)
            return await http_exception_handler(request, exc)
        message = translate(exc.detail if exc.status_code != 404 else "Stranica nije pronađena.", lang)
        return templates.TemplateResponse(request, "error.html", {"message": message, "user": None, "csrf_token": ""},
                                          status_code=exc.status_code)

    @app.get("/healthz")
    def healthz():
        return {"ok": True, "chat": app.state.chat_backend is not None}

    app.mount("/static", StaticFiles(directory=str(WEBAPP_DIR / "static")), name="static")
    app.include_router(auth.router)
    app.include_router(routes_admin.router)
    app.include_router(routes_student.router)
    return app


app = create_app()
