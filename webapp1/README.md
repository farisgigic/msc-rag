# IBU RAG pilot — proposal 2 (`webapp1/`): sources from ibu.edu.ba

`webapp1/` is a copy of `webapp/` (proposal 1), with two differences:

1. **Its own knowledge base in `webapp1/kb/`, synced from the official page**
   https://www.ibu.edu.ba/laws-and-regulations by `tools/sync_ibu_docs.py`. `chatbot/` and `webapp/` are never written.
2. **Clickable sources.** Each source under an answer links to the official document (Google Drive or the ibu.edu.ba
   file server; direct PDFs open at the cited page). Curricula are not published on the site, so they have no link.

| | `webapp/` (proposal 1) | `webapp1/` (proposal 2) |
|---|---|---|
| Knowledge base | `chatbot/chroma_db`, files saved by hand | `webapp1/kb/`, downloaded from ibu.edu.ba |
| Sources in chat | plain text | links to the official documents |
| Port / database / cookie | 8000 / `webapp/dev.db` / `ibu_session` | 8001 / `webapp1/dev.db` / `ibu1_session` |

```bash
# run (from the project root)
PYTHONHASHSEED=0 chatbot/venv/bin/uvicorn webapp1.main:app --port 8001 --reload --reload-dir webapp1
chatbot/venv/bin/python -m pytest webapp1/tests

# knowledge base
chatbot/venv/bin/python webapp1/tools/sync_ibu_docs.py --check   # what is new / missing on the page
chatbot/venv/bin/python webapp1/tools/sync_ibu_docs.py           # download, manifest, re-index (only if changed)
```

**Which documents:** `kb/sources.json` — `include` (23 rulebooks, the same files as `chatbot/`'s KB, matched by
SHA-256), `exclude` (55: laws, strategies, reports, employee-only rules, Statut), `local` (curricula and the student
discipline rulebook, whose Drive link requires an IBU login; its official link is still cited). A document that
appears on the page later is reported as NEW and is not added until you move it to `include` or `exclude`.

**Retrieval pipeline (since 2026-12-29):** the app and the sync script pin `EMBEDDING_MODEL=BAAI/bge-m3`,
`RAG_PROFILE=current` and the index paths `kb/chroma_bgem3` + `kb/store_bgem3` from `config.py`
(`chatbot/.env` never applies to `webapp1/kb`). `current` is `chatbot/`'s optimised pipeline: structural chunks
(articles, cleaned PDF text, document/program/cycle metadata), stemmed BM25, RRF fusion, `bge-reranker-v2-m3`,
refusal on the reranker score, language routing for English questions, prompt v2 with citations, and rewriting of
follow-up questions from the last `PILOT_HISTORY_TURNS` turns of the chat. Its switches can be overridden with
environment variables of the same name (`RERANKER=none`, `RERANK_CANDIDATES`, `REFUSAL_THRESHOLD`, ...).
The configuration id names the pipeline (`…-stem-bgem3-rr-kb…`); the other switches are hashed into
`prompt_version`. Memory: ~4.5 GB per worker (B3 / P1v3 or larger on Azure).
The paper's pipeline is still available: `RAG_PROFILE=paper`, `EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2`,
`CHROMA_PATH=…/kb/chroma_db`, `PARENT_STORE_PATH=…/kb/parent_docs_store`, `PILOT_BM25_TOKENIZER=whitespace`.

**Reproducibility:** `kb/manifest.json` records each document's official link, SHA-256 and download date. Re-indexing
changes the KB fingerprint and therefore `config_id` — do not sync during a pilot phase.

---

## Original README (proposal 1)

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
cp webapp1/.env.example webapp1/.env     # set ADMIN_EMAILS to your address; DEV_LOGIN_ENABLED=true
PYTHONHASHSEED=0 chatbot/venv/bin/uvicorn webapp1.main:app --port 8001 --reload --reload-dir webapp1
```

Open http://localhost:8001. Without `GOOGLE_CLIENT_ID`, "Prijava" goes to the **dev login**. Any `@stu.ibu.edu.ba` address becomes a student, an address in `ADMIN_EMAILS` becomes an admin, and anything else is rejected, exactly as with Google.

- The LLM keys come from `chatbot/.env`.
- Every question costs about 1,700 tokens.
- `/healthz` reports whether the RAG engine loaded.

To test real Google sign-in locally, create an OAuth client of type "Web application" with the redirect URI `http://localhost:8001/auth/callback`. Put the ID and secret in `webapp1/.env`.

## Tests

```bash
PYTHONHASHSEED=0 chatbot/venv/bin/python -m pytest webapp1/tests -q
```

- 91 fast tests run with a fake chatbot (no tokens). They cover:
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
- To run against PostgreSQL: `TEST_DATABASE_URL=postgresql+psycopg://user@host:port/db pytest webapp1/tests`.

## Database

- Local development creates tables automatically (SQLite, `webapp1/dev.db`).
- Production uses Alembic:

```bash
DATABASE_URL=postgresql+psycopg://... chatbot/venv/bin/alembic -c webapp1/alembic.ini upgrade head
```

The Docker image runs this on start. After changing `models.py`:

```bash
alembic -c webapp1/alembic.ini revision --autogenerate -m "..."
```

## Deploy (Docker Compose: app + PostgreSQL + Caddy with automatic HTTPS)

1. Build the knowledge-base indexes: `webapp1/tools/sync_ibu_docs.py --force-ingest` (writes `webapp1/kb/chroma_bgem3` + `store_bgem3`). They are copied into the image.
2. Create `webapp1/.env` from `.env.example` with production values:
   - `APP_ENV=production`
   - `PUBLIC_BASE_URL=https://<domain>`
   - `SITE_DOMAIN`, `POSTGRES_PASSWORD`
   - the Google client
   - `ADMIN_EMAILS`
   - LLM keys
   - `CONSENT_APPROVED=true` only after approval
3. Point the domain's DNS at the server, then, from the project root:

```bash
docker compose -f webapp1/docker-compose.yml --env-file webapp1/.env up -d --build
```

## Knowledge base updates (documents and curricula)

- Put official PDFs directly in `chatbot/data/pravilnici/`. Subfolders are ignored. Documents that are excluded on purpose (duplicates, staff-only rulebooks, the Statut) are kept in `chatbot/data/izuzeti_dokumenti/`.
- Curricula are named `Kurikulum - <Program> (<prvi ciklus|drugi ciklus|integrisani studij>).pdf`. Their semester tables are hard to retrieve directly, so a script copies them into short, searchable summaries (`chatbot/data/faq_html/Kurikulum - … - semestar N.html`). A semester whose table cannot be read reliably is skipped; its PDF stays searchable.
- After adding or changing documents, run from the project root:

```bash
chatbot/venv/bin/python webapp1/tools/curriculum_summaries.py
PYTHONHASHSEED=0 chatbot/venv/bin/python webapp1/tools/sync_ibu_docs.py --force-ingest
```

  (`sync_ibu_docs.py` indexes `webapp1/kb/data` into the paths from `config.py`; add
  `EMBED_CACHE_FROM=webapp1/kb/chroma_bgem3` to reuse the vectors of unchanged chunks — it reads
  `<parent>/store/index_meta.json`, so point it at a copy laid out as `…/chroma` + `…/store`.)

  Then restart the server. The configuration name (`…-kb<fingerprint>`) changes by itself.
- The paper's original knowledge base is backed up in `chatbot/kb_backup_paper_2026-11-10/`.

## Notes for researchers

- **Reproducibility:** `PYTHONHASHSEED=0` is set in the image. `hybrid_search()` orders chunks with identical scores by Python set order, which depends on the hash seed. Across seeds this never changes Hit@5. Of the paper's ten Experiment A configurations, only Parent α = 0 MRR moves (0.449 vs. 0.461).
- **Configuration drift:** every interaction stores `config_id`. The app refuses to start if the settings, the system prompt or the index files change under an existing `PILOT_CONFIG_ID`.
- **Exclusions:** admin test traffic and withdrawn students are excluded from the research export.

## Layout

```
webapp1/
  main.py            app factory, security headers, startup (seed rules/scenarios, load engine)
  config.py          settings (env / webapp1/.env) and production safety checks
  auth.py            Google OIDC + dev login; security.py: claim checks, sessions, CSRF
  deps.py            require_login / require_participant / require_admin / verify_csrf
  chat_service.py    adapter to chatbot/rag_engine.py; config fingerprinting
  research.py        refusal/relevance (copies of the paper's code, tested identical), PII scrubbing
  routes_student.py  pages + /api/chat, /api/feedback, questionnaire, consent, withdrawal
  routes_admin.py    admin pages, block/points/purge actions, exports
  points.py, scenarios.py, questionnaire.py, exports.py, models.py, db.py
  templates/, static/, data/scenario_tasks.json, migrations/, tests/
```
