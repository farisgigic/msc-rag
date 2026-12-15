"""Jinja2 setup and safe Markdown rendering of model answers (roadmap Section 12)."""

from fastapi.templating import Jinja2Templates
from markdown_it import MarkdownIt
from markupsafe import Markup

from webapp.config import WEBAPP_DIR, get_settings
from webapp.i18n import LANGS, get_lang, gettext

# html=False: raw HTML in model output is escaped, never rendered (XSS protection).
# markdown-it's default link validation already rejects javascript:, vbscript: and data: URLs.
_md = MarkdownIt("commonmark", {"html": False, "linkify": False, "breaks": True}).enable("table")


def render_markdown(text: str | None) -> Markup:
    return Markup(_md.render(text or ""))


def static_url(path: str) -> str:
    """/static/<path>?v=<mtime>: browsers fetch the new file as soon as it changes, instead of a cached copy."""
    try:
        version = int((WEBAPP_DIR / "static" / path).stat().st_mtime)
    except OSError:
        return f"/static/{path}"
    return f"/static/{path}?v={version}"


def _settings_context(request) -> dict:
    # The settings of the app serving this request (create_app may be given non-default settings)
    return {"settings": getattr(request.app.state, "settings", None) or get_settings()}


def _lang_context(request) -> dict:
    return {"lang": get_lang(request), "langs": LANGS, "_": gettext(request)}


templates = Jinja2Templates(directory=str(WEBAPP_DIR / "templates"), context_processors=[_settings_context, _lang_context])
templates.env.filters["markdown"] = render_markdown
templates.env.globals["static_url"] = static_url
