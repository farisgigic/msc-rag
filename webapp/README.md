# IBU RAG pilot — student testing web app

A web app in which IBU students sign in with their `@stu.ibu.edu.ba` Google account, test the RAG chatbot from `chatbot/`, complete scenario tasks, rate answers, and earn participation points. The researcher monitors participation and exports research data in the admin area.

Design and rationale: [`../IMPLEMENTATION_ROADMAP.md`](../IMPLEMENTATION_ROADMAP.md). The chatbot code in `chatbot/` is imported unchanged.

## Status (24 November 2026)

Implemented and tested:

- **Phase 2 (authentication):** Google OIDC with server-side checks (`email_verified`, `hd`, email suffix), consent gate, server-side sessions, CSRF, admin allowlist.
- **Phase 3 (chat):** chat via the existing `RAGEngine`, with frozen configuration tracking.
- **Phase 4 (research data):** research logging, scenario tasks with Hit@k/MRR, feedback, SUS questionnaire.
- **Phase 5 (points):** idempotent points with caps.
- **Phase 6 (frontend):** student and admin pages in IBU style.
- **Exports:** pseudonymous research ZIP and a separate participation CSV, both audited.

**Still open before a real pilot** (roadmap Section 19.2):

| Item | Where it lives |
|---|---|
| Ethics / data-protection approval of the consent text | `templates/_consent_text.html` (marked DRAFT; `[brackets]` = fill in) |
| Pilot configuration decision (model, Naive/Parent, α, fuzzy correction) | `PILOT_*` settings; default = paper configuration |
| LLM budget (Groq free tier ≈ 115 questions/day) | `DAILY_TOKEN_BUDGET`, `MAX_QUESTIONS_PER_DAY` |
| Review of the 50 scenario task texts | `data/scenario_tasks.json` (DRAFT) |
| Review of the Bosnian SUS wording | `questionnaire.py` (DRAFT) |
| Google OAuth client, hosting, domain | `.env`, `docker-compose.yml` |

Production refuses to start while `CONSENT_APPROVED=false`, while dev login is enabled, or while `SESSION_SECRET`, `ADMIN_EMAILS`, the Google client or an `https` URL is missing.

## Run locally

From the project root, using the existing venv:

```bash
cp webapp/.env.example webapp/.env     # set ADMIN_EMAILS to your address; DEV_LOGIN_ENABLED=true
PYTHONHASHSEED=0 chatbot/venv/bin/uvicorn webapp.main:app --reload
```

Open http://localhost:8000. Without `GOOGLE_CLIENT_ID`, "Prijava" goes to the **dev login**. Any `@stu.ibu.edu.ba` address becomes a student, an address in `ADMIN_EMAILS` becomes an admin, and anything else is rejected, exactly as with Google.

- The LLM keys come from `chatbot/.env`.
- Every question costs about 1,700 tokens.
- `/healthz` reports whether the RAG engine loaded.

To test real Google sign-in locally, create an OAuth client of type "Web application" with the redirect URI `http://localhost:8000/auth/callback`. Put the ID and secret in `webapp/.env`.

## Tests

```bash
chatbot/venv/bin/python -m pytest webapp/tests -q
```

- 52 fast tests run with a fake chatbot (no tokens). They cover:
  - sign-in rules;
  - consent gate;
  - CSRF;
  - access control (students cannot open admin pages or other students' data);
  - XSS escaping;
  - points idempotency and caps;
  - scenario metrics;
  - exports without personal data;
  - production safety checks.
- `test_rag_preservation.py` loads the real engine (retrieval only, no tokens). It checks that per-question Hit@5 and reciprocal rank match the paper's Experiment A, for Naive α = 0.5 and Parent α = 0.25.
- To run against PostgreSQL: `TEST_DATABASE_URL=postgresql+psycopg://user@host:port/db pytest webapp/tests`.

## Database

- Local development creates tables automatically (SQLite, `webapp/dev.db`).
- Production uses Alembic:

```bash
DATABASE_URL=postgresql+psycopg://... chatbot/venv/bin/alembic -c webapp/alembic.ini upgrade head
```

The Docker image runs this on start. After changing `models.py`:

```bash
alembic -c webapp/alembic.ini revision --autogenerate -m "..."
```

## Deploy (Docker Compose: app + PostgreSQL + Caddy with automatic HTTPS)

1. Build the knowledge-base indexes: `cd chatbot && python ingest.py`. They are copied into the image.
2. Create `webapp/.env` from `.env.example` with production values:
   - `APP_ENV=production`
   - `PUBLIC_BASE_URL=https://<domain>`
   - `SITE_DOMAIN`, `POSTGRES_PASSWORD`
   - the Google client
   - `ADMIN_EMAILS`
   - LLM keys
   - `CONSENT_APPROVED=true` only after approval
3. Point the domain's DNS at the server, then, from the project root:

```bash
docker compose -f webapp/docker-compose.yml --env-file webapp/.env up -d --build
```

## Knowledge base updates (documents and curricula)

- Put official PDFs directly in `chatbot/data/pravilnici/`. Subfolders are ignored. Documents that are excluded on purpose (duplicates, staff-only rulebooks, the Statut) are kept in `chatbot/data/izuzeti_dokumenti/`.
- Curricula are named `Kurikulum - <Program> (<prvi ciklus|drugi ciklus|integrisani studij>).pdf`. Their semester tables are hard to retrieve directly, so a script copies them into short, searchable summaries (`chatbot/data/faq_html/Kurikulum - … - semestar N.html`). A semester whose table cannot be read reliably is skipped; its PDF stays searchable.
- After adding or changing documents, run from the project root:

```bash
chatbot/venv/bin/python webapp/tools/curriculum_summaries.py
cd chatbot && PYTHONHASHSEED=0 venv/bin/python ingest.py
```

  Then restart the server. The configuration name (`…-kb<fingerprint>`) changes by itself.
- The paper's original knowledge base is backed up in `chatbot/kb_backup_paper_2026-11-10/`.

## Notes for researchers

- **Reproducibility:** `PYTHONHASHSEED=0` is set in the image. `hybrid_search()` orders chunks with identical scores by Python set order, which depends on the hash seed. Across seeds this never changes Hit@5. Of the paper's ten Experiment A configurations, only Parent α = 0 MRR moves (0.449 vs. 0.461).
- **Configuration drift:** every interaction stores `config_id`. The app refuses to start if the settings, the system prompt or the index files change under an existing `PILOT_CONFIG_ID`.
- **Exclusions:** admin test traffic and withdrawn students are excluded from the research export.

## Layout

```
webapp/
  main.py            app factory, security headers, startup (seed rules/scenarios, load engine)
  config.py          settings (env / webapp/.env) and production safety checks
  auth.py            Google OIDC + dev login; security.py: claim checks, sessions, CSRF
  deps.py            require_login / require_participant / require_admin / verify_csrf
  chat_service.py    adapter to chatbot/rag_engine.py; config fingerprinting
  research.py        refusal/relevance (copies of the paper's code, tested identical), PII scrubbing
  routes_student.py  pages + /api/chat, /api/feedback, questionnaire, consent, withdrawal
  routes_admin.py    admin pages, block/points/purge actions, exports
  points.py, scenarios.py, questionnaire.py, exports.py, models.py, db.py
  templates/, static/, data/scenario_tasks.json, migrations/, tests/
```
