# IBU RAG Chatbot: Implementation Roadmap for a Live Student Testing Platform

**Status (updated 24 November 2026):** Phases 2–6 are implemented in `webapp/` (see `webapp/README.md`). The test suite covers them, and a real end-to-end question through Groq succeeded. The pilot is **not** started: the consent text, scenario task texts and SUS wording are drafts, and Section 19.2 items 2–4 (ethics approval, pilot configuration, LLM budget) are still open. Production start is blocked in code until `CONSENT_APPROVED=true`.

**Finding during implementation:** `hybrid_search()` (`chatbot/rag_engine.py`) orders chunks with identical combined scores by Python set iteration order, which depends on `PYTHONHASHSEED`. Re-running Experiment A under five seeds changed no Hit@k value and only one MRR (Parent α = 0: 0.449 as reported vs. 0.461). The paper's conclusions are unaffected. The web app fixes the seed (`PYTHONHASHSEED=0`).
**Prepared:** 24 November 2026, from an inspection of this repository and of https://www.ibu.edu.ba/.
**Scope:** turn the research prototype in `chatbot/` into a publicly reachable web application in which IBU students sign in, test the chatbot, earn participation points, and generate research data for the Master's thesis.

Throughout the document:

- **Existing** = verified in the repository (file and line references given).
- **Proposed** = a recommendation; not implemented.
- **Unknown / Requires Investigation** = cannot be determined from the repository or the website.
- **Decision required** = must be decided by the researcher, the supervisor, or the university before implementation.

---

## 1. Executive Summary

The repository contains a working hybrid RAG pipeline (ChromaDB vector search + BM25, two chunking strategies, two hosted LLMs) with a Gradio research GUI (`chatbot/app.py`), a CLI, an experiment harness, and file-based logging (JSONL + CSV). It has **no authentication, no database, no multi-user session handling, no deployment configuration, and no version control** (the project is not a git repository).

The chatbot core is reusable as it stands: `RAGEngine.query()` already returns almost every metric the research needs (latency split into retrieval and generation time, API token counts, retrieved chunk IDs and scores, fallback flag, query corrections, errors). The Gradio app is **not** suitable as the public front end. It exposes researcher controls (model, RAG strategy, α) to every user. It shares one global `SESSION_ID` and one global engine across all visitors. Its rating function rewrites the whole daily log file and rates the *last answer of anyone*, not the user's own.

**Main recommendation:** keep Python and the existing `rag_engine.py` unchanged as a library. Add one new **FastAPI** service in a new directory, for example `webapp/`. It handles Google sign-in (OpenID Connect via Authlib, with a server-side `stu.ibu.edu.ba` check), server-side sessions, a **PostgreSQL** database, the chat API, feedback, points, and an admin area. It renders pages with Jinja2 templates and a small amount of JavaScript in an IBU-inspired style. Deploy it as one Docker container behind HTTPS on an EU-hosted VM or PaaS.

**Blocking issues to resolve before implementation:**

1. ~~Is `stu.ibu.edu.ba` a Google Workspace domain?~~ **Answered on 24 November 2026: yes.** Students sign in to Google with their `@stu.ibu.edu.ba` address, so Google Sign-In with a domain check is the chosen approach. One item remains to check in Phase 2: whether the IBU Workspace admin blocks third-party OAuth apps (see Section 6.2).
2. **Ethics and data-protection approval** for collecting student questions and feedback. Decision required by IBU, the supervisor, and the ethics/data-protection authority.
3. **LLM quota and budget.** Groq's free tier stopped the thesis experiments at about 200k tokens per day, which is roughly 115 questions at about 1,720 tokens each (see `results/run_D_groq*.log` and the project notes). A student pilot needs a paid tier or a strict per-user quota.
4. **Which system configuration students test** (model, Naive vs. Parent-Document, α, fuzzy correction on/off). This is a research-design decision, because it determines what the collected data can be compared with in the paper.

---

## 2. Research Context and Application Objectives

**Thesis / paper.** "Evaluating Hybrid Retrieval-Augmented Generation for University Regulations in a Low-Resource Language" (`documentation/IJCSMC_RAG_Paper.docx`). The offline evaluation used 50 ground-truth questions (`chatbot/data/eval_questions.json`) and found the following:

- Retrieval, not generation, is the bottleneck.
- English queries over the Bosnian corpus retrieve nothing.
- The fuzzy corrector alters 86% of correctly written queries.
- gpt-oss-120b on Groq is about three times faster than Gemini 3.8 Flash, with no evidence of a difference in correctness.

The paper's own limitations name **LLM-drafted questions** and **the lack of real users** as threats to validity (Section VIII), and its future-work section (VII-F) calls for a user study.

**What the live application adds to the research:**

| Objective | Why it matters for the thesis |
|---|---|
| Real student questions in their own words | Tests whether the offline results hold for natural phrasing. This addresses the question-wording bias the paper lists as a threat to validity. |
| Scenario tasks drawn from the ground-truth set | Real phrasings of questions with *known* relevant passages, so Hit@k and MRR can be computed on student queries as well. |
| Student feedback (helpful, correct, addressed the question, rating) | A user-perceived quality measure that the offline study lacks. |
| Latency, refusal, and error data under real load | Operational evidence for the "efficiency of user support" theme of the thesis title. |
| Participation tracking and points | Recruit and motivate testers, and document who participated. |

**Non-goals for the pilot:** replacing the student office, integrating with IBU systems (eStudent, SSO beyond Google), or serving the general public.

---

## 3. Existing Application Architecture

### 3.1 Repository structure (verified)

```
magistarski/
├── CLAUDE.md                       project notes (partly outdated: lists llama-3.1/gemini-1.5)
├── VODIC_ZA_TESTIRANJE.md          testing guide (outdated model names)
├── docs/00–07_*.md                 thesis chapters / design notes (Bosnian)
├── documentation/                  paper (.docx/.doc), build scripts, figures
└── chatbot/
    ├── app.py                      Gradio GUI ("Research Panel")
    ├── cli.py                      terminal chat, --user-group flag
    ├── rag_engine.py               RAGEngine, hybrid_search, RAGResult  ← core to reuse
    ├── ingest.py                   PDF/HTML/FAQ → ChromaDB + BM25 pickles
    ├── query_processor.py          RapidFuzz typo correction
    ├── tokenizer.py                local token estimates (fallback only)
    ├── logger.py                   JSONL logs + daily summaries
    ├── thesis_logger.py            thesis_data.csv
    ├── run_experiments.py          experiments A–D (resumable)
    ├── analyze_experiments.py      paired stats, figures, report.md; REFUSAL_RE
    ├── analyze_logs.py             log statistics (simulated data is opt-in only)
    ├── bootstrap_mrr_ci.py, validate_questions.py, merge_blind_grades.py, check_clean_correction.py
    ├── data/pravilnici/*.pdf       6 official IBU documents (knowledge base)
    ├── data/eval_questions.json    50 questions with ground truth (40 answerable, 10 unanswerable)
    ├── data/faq_ibu.json           35-item FAQ (excluded: contradicts the rulebooks)
    ├── chroma_db/ (12 MB), parent_docs_store/ (2 MB, BM25 pickles + parent docs)
    ├── weaviate_data/              leftover from an earlier Weaviate version (unused)
    ├── logs/, results/, thesis_data.csv
    ├── requirements.txt, .env, .env.example, .gitignore
    └── venv/                       Python 3.12.13 (1.6 GB)
```

### 3.2 Technology stack (verified in `venv`)

| Layer | Technology | Evidence |
|---|---|---|
| Language | Python 3.12.13 | `venv/bin/python --version` |
| UI | Gradio 6.10.0 (`gr.Blocks`, `gr.Chatbot`) | `app.py` |
| RAG framework | LangChain 1.2.13 (`langchain-chroma`, `langchain-groq`, `langchain-google-genai`, `langchain-huggingface`) | `rag_engine.py` imports |
| Vector DB | ChromaDB 1.5.5, local persistence, collections `ibu_naive` and `ibu_child` | `rag_engine.py:55,69-70` |
| Lexical search | `rank_bm25.BM25Okapi`, pickled in `parent_docs_store/bm25_*.pkl` | `rag_engine.py:267-283` |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` (local, CPU), sentence-transformers 3.0.1, torch 2.11.0 | `.env.example`, `rag_engine.py:57` |
| LLMs | Groq `openai/gpt-oss-120b`, Google `gemini-3.8-flash`, via `.env` | `rag_engine.py:60-67` |
| Persistence | Files only: `logs/YYYY-MM-DD.jsonl`, `logs/summaries/`, `thesis_data.csv`, `results/*.csv` | `logger.py`, `thesis_logger.py` |
| Config | `python-dotenv`; `.env` is git-ignored | `.gitignore` |
| Auth | **None** | — |
| Database | **None** | — |
| Deployment | **None** (no Dockerfile, no CI, no Procfile, no hosting config). `app.py` launches on `127.0.0.1:7860`, `share=False`. | `app.py` last lines |
| Version control | **None** (`git rev-parse` fails) | — |

`requirements.txt` is unpinned and stale. It still lists `langchain-weaviate` and `weaviate-client`, which are no longer used. A deployment needs a pinned lock file generated from the working `venv`.

### 3.3 Request/response lifecycle (existing)

```
User types question in Gradio
  → app.respond(message, history, model, rag_type, alpha)              app.py
  → get_engine(): one global RAGEngine, rebuilt when settings change
  → RAGEngine.query(question)                                          rag_engine.py:427
       1. correct_and_retrieve(): QueryProcessor.correct() (if use_query_correction=True, default)
          → retrieve(): hybrid_search() for naive or child collection
             vector: Chroma similarity (L2-based relevance, clamped) │ BM25: query.lower().split(), min–max normalized
             score = α·vec + (1−α)·bm25; drop < 0.3; top_k = 5 (parent: child top 10 → unique parents, 5)
       2. if no results → fixed fallback answer (no LLM call)
       3. else build_context() → [SystemMessage(SYSTEM_PROMPT), HumanMessage(context + question)]
          → _invoke_with_timeout() (daemon thread, LLM_TIMEOUT=90 s, max_retries=0)
          → token counts from response.usage_metadata (token_source="api"), else local estimate
       4. returns RAGResult
  → InteractionLogger.log() → logs/YYYY-MM-DD.jsonl + thesis_data.csv
  → answer + metadata (sources, chunks, score, duration, corrections) rendered in chat
```

The `RAGResult` fields (`rag_engine.py:90-112`) are `answer`, `response_time`, `retrieved_chunks`, `top_similarity_score`, `source_documents` (source, category, score, type, doc_id), `fallback_used`, `prompt_tokens`, `completion_tokens`, `model_name`, `rag_type`, `alpha`, `tokens_per_second`, `query_corrections`, `corrected_query`, `retrieved_ids`, `retrieval_time`, `generation_time`, `token_source` and `error`.

The system prompt (`rag_engine.py:72-84`) tells the model to answer only from the context and in the question's language. Otherwise it must reply with a fixed refusal that names the student office (`studentskasluzba@ibu.edu.ba`, +387 33 944 400). Refusals can be detected with `REFUSAL_RE` (`analyze_experiments.py:35`).

---

## 4. Current Implementation Assessment

### 4.1 Reusable as is

| Component | Assessment |
|---|---|
| `RAGEngine` / `hybrid_search` | Clean library interface (`query()`, `correct_and_retrieve()`), configurable model, rag_type, α, and query correction; hard LLM timeout. **Reuse without modification.** |
| `RAGResult` | Already carries the research metrics. Only the raw text of retrieved chunks and the per-chunk vector/BM25 sub-scores are not exposed; the combined score is. |
| Knowledge base and indexes | `chroma_db/` and `parent_docs_store/` can be rebuilt with `python ingest.py` from `data/pravilnici/`, or copied into the deployment image. |
| Ground-truth questions | `eval_questions.json` (with `relevant_files`, `relevant_contains`, `source_page`, `expected_answer`) enables scenario tasks with automatic Hit@k. |
| Refusal detection | `REFUSAL_RE` in `analyze_experiments.py`. |
| Relevance check | `is_relevant(doc, q)` in `run_experiments.py:71-84` (file match + phrase match after normalization). |

### 4.2 Not suitable for a public multi-user deployment

| Issue | Location | Consequence |
|---|---|---|
| No authentication | `app.py` | Anyone with the URL could use the chatbot and spend the API budget. |
| Global `SESSION_ID = uuid4()` at import | `app.py` (top) | All users would share one session ID. |
| One global `_current_engine` rebuilt per settings change | `app.py:get_engine` | Under concurrency, one user's settings change replaces the engine mid-request for others. |
| Research Panel visible to users | `app.py` | Students could change the model, strategy, and α, which breaks controlled data collection. |
| `rate_last()` rates the last entry in today's file and rewrites the file | `app.py:rate_last` | Wrong-answer attribution and a race condition (lost writes) with concurrent users. |
| File-based logging (JSONL/CSV appends) | `logger.py`, `thesis_logger.py` | No queries, no user linkage, concurrency risk; unsuitable for an admin dashboard. |
| Answer rendered as Markdown with model output | `app.py:respond` | Needs sanitizing (XSS) when moved to a custom web page. |
| Error messages leak config hints ("update `.env`") | `rag_engine.py:494-503` | Fine for a researcher; should be replaced by a generic user message in the web layer (the engine itself can stay unchanged). |
| Unpinned, stale `requirements.txt` | `chatbot/requirements.txt` | Non-reproducible builds. |
| No version control | repository root | No history, no safe deployment workflow. |

### 4.3 Known behavioral limitations relevant to the pilot (from the paper's results)

- **English questions** retrieve no relevant passage (Hit@5 = 0) and are always refused. Students must be told to ask in Bosnian, or the embedding model must change. Changing it would alter the system studied in the paper. Decision required.
- **The fuzzy corrector** alters 43 of 50 correctly written queries, for example "smijem" → "mjestima". It is enabled by default (`use_query_correction=True`, `rag_engine.py:216`). The web layer can pass `use_query_correction=False` without modifying the engine. Decision required.
- **The similarity threshold never rejects**, so out-of-scope questions always reach the LLM. Refusal depends on the model.
- **Knowledge base scope** is six documents: study rules for cycles 1–3, scholarships, the student guide, and academic appointments. Questions about other topics, such as parking or the cafeteria, will be refused by design. The UI must say what the assistant covers.

---

## 5. Proposed System Architecture

### 5.1 Recommendation: extend, don't rewrite

Add **one new Python web service** that imports `chatbot/rag_engine.py` as a library. Do not modify `rag_engine.py`, `ingest.py`, the experiment scripts, or `app.py`. The Gradio app stays as the researcher's local tool.

| Option | Verdict |
|---|---|
| Publish the existing Gradio app with auth (`gr.mount_gradio_app` + auth dependency, or Gradio's OAuth) | **Not recommended.** Gradio's built-in OAuth targets Hugging Face accounts. Custom pages (landing, dashboard, admin, consent) and IBU branding would fight the framework. The global-state issues above remain. |
| **FastAPI + Jinja2 templates + small vanilla JS / HTMX** in one Python service | **Recommended.** Same language and venv as the RAG core, no Node build chain, server-side rendering keeps auth checks on the server, simple to deploy as one container. |
| Separate SPA (React/Next.js) + Python API | Not justified for a pilot. It adds a second build and deploy pipeline and CORS/token handling. Reconsider only if the UI grows substantially. |
| Firebase Authentication / Firestore | Not recommended. Adds a second platform and still needs backend verification. Relational data (sessions → interactions → feedback → points) and CSV export are simpler in PostgreSQL. |

### 5.2 Components

```
                 Browser (student / admin)
                          │ HTTPS
                          ▼
            ┌────────────────────────────┐
            │ Reverse proxy (Caddy) or    │  TLS (Let's Encrypt), HSTS, gzip
            │ PaaS edge                   │
            └─────────────┬──────────────┘
                          ▼
┌───────────────────────────────────────────────────────────┐
│ webapp (FastAPI, uvicorn, 1 container)                     │
│  • auth/      Google OIDC (Authlib), domain + email_verified │
│  • pages/     Jinja2: landing, consent, dashboard, chat,     │
│               scenarios, questionnaire, admin                │
│  • api/       /api/chat, /api/feedback, /api/scenarios, ...  │
│  • services/  chat_service → RAGEngine (thread pool)         │
│               points_service, export_service, pseudonymizer  │
│  • db/        SQLAlchemy models + Alembic migrations         │
└───────┬───────────────────────────────┬───────────────────┘
        │ import                         │ SQL (TLS)
        ▼                                ▼
┌──────────────────────┐        ┌──────────────────────────┐
│ chatbot/rag_engine.py │        │ PostgreSQL (managed, EU)  │
│ chroma_db/ (read-only)│        │ users, consents, sessions,│
│ parent_docs_store/    │        │ interactions, retrievals, │
│ MiniLM (CPU)          │        │ feedback, points, audit   │
└─────────┬────────────┘        └──────────────────────────┘
          │ HTTPS
          ▼
   Groq API / Gemini API
```

**Responsibilities:**

- **webapp**: authentication, authorization, sessions, page rendering, input validation, rate limiting, calling the engine, persisting every interaction, points, admin views, exports.
- **RAG core (existing)**: retrieval and generation only. It is called through a thin adapter (`chat_service`) that:
  - holds one `RAGEngine` per allowed configuration, created at startup;
  - runs `engine.query()` in a thread pool (`run_in_threadpool`) because it is blocking;
  - maps `RAGResult` to database rows.
- **PostgreSQL**: the single source of truth for users and research data. Existing `logs/` and `thesis_data.csv` remain untouched and are **not** mixed with pilot data.
- **Hosted LLM APIs**: unchanged. Keys come from environment secrets.

**Thread-safety (Unknown / Requires Investigation):** `RAGEngine` lazily initializes `_llm`, the vector stores, and BM25 (`rag_engine.py:240-318`) without locks. Mitigation: call `engine.retrieve("warm-up")` and one LLM call at startup so all lazy members exist before concurrent requests, and run a concurrency test (Phase 7). Note that `query()` sets `self._llm = None` after an LLM error; a concurrent request could then re-initialize it. This is harmless but worth testing.

### 5.3 Proposed new directory (nothing existing moves)

```
webapp/
├── main.py                FastAPI app, middleware, routers
├── config.py              settings from env (pydantic-settings)
├── auth.py                Google OIDC, domain checks, session handling
├── deps.py                current_user, require_student, require_admin
├── chat_service.py        RAGEngine adapter (imports ../chatbot/rag_engine.py)
├── points.py, pseudonym.py, exports.py, scenarios.py
├── models.py              SQLAlchemy models
├── migrations/            Alembic
├── templates/             Jinja2 pages
├── static/                css (IBU tokens), js, images
├── tests/
├── Dockerfile, requirements.lock, .env.example
```

`chatbot/` must be importable from `webapp/`. The simplest way is to add `chatbot/` to `PYTHONPATH` in the container, or to set `CHROMA_PATH` / `PARENT_STORE_PATH` to absolute paths. `rag_engine.py` reads relative defaults (`./chroma_db`), so the working directory or the environment variables must point at `chatbot/`.

---

## 6. Authentication and Authorization

### 6.1 Recommended approach: server-side OpenID Connect (Authorization Code flow)

Use **Authlib's Starlette/FastAPI integration** with Google as the OIDC provider (`https://accounts.google.com/.well-known/openid-configuration`), scopes `openid email profile`. The backend exchanges the code and validates the ID token (signature, `iss`, `aud`, `exp`, `nonce`). Then it applies the domain rules below. Google Identity Services (the JS button) is not needed. A plain "Sign in with Google" link to `/auth/login` keeps every check on the server.

### 6.2 Domain restriction (enforced on the backend)

A user is admitted as a **student** only if **all** of these hold for the validated ID token:

1. `email_verified == true`.
2. `hd == "stu.ibu.edu.ba"`. The `hd` (hosted domain) claim is present only for Google Workspace accounts, so personal Gmail accounts have none.
3. `email.lower().endswith("@stu.ibu.edu.ba")` (defense in depth).
4. Optionally, the local part matches `^[a-z]+(\.[a-z]+)+$`, for the `name.surname` format. **Decision required:** real student addresses may contain digits or diacritic-free variants, so verify a sample before enforcing.

The `hd=stu.ibu.edu.ba` *authorization parameter* only pre-selects the account in Google's chooser. It is not a security control and is never trusted on its own.

Rejected logins see an error page ("Only IBU student accounts (@stu.ibu.edu.ba) can take part"). No user record is created, and the rejected domain (not the full address) may be counted for diagnostics.

**Unknown / Requires Investigation:**

- **Confirmed (24 November 2026):** `stu.ibu.edu.ba` accounts are Google accounts. Students sign in to Google with them.
- **Still to verify in Phase 2:** whether the IBU Workspace admin restricts third-party OAuth apps, and that the ID token actually carries `hd = "stu.ibu.edu.ba"`. First test: one sign-in with a real student account against a test OAuth client, logging the received claims (without storing them). If the admin blocks unverified third-party apps, ask IBU IT to allow the app's client ID.
- **Google Cloud OAuth consent screen.** If the Cloud project is not inside IBU's Workspace organization, the app must be "External". In "Testing" status it is limited to manually listed test users (maximum 100), so it must be set to "In production". With only the `openid email profile` scopes, Google's sensitive-scope verification should not apply. Confirm in the Google Cloud console at setup time.

### 6.3 Sessions

- Server-side session: a random session ID in a cookie (`HttpOnly`, `Secure`, `SameSite=Lax`, path `/`), with session data in PostgreSQL (`web_sessions`) or in a signed cookie (Starlette `SessionMiddleware`) holding only `user_id`, `role` and `issued_at`. Server-side storage is preferred because it allows revocation (logout everywhere, blocking a user).
- Idle timeout of 2 hours; absolute lifetime of 7 days; rotate the session ID at login.
- CSRF: `SameSite=Lax` plus a per-session CSRF token sent as a header on every state-changing `fetch`/form POST.
- Logout clears the server session; no Google token is stored. The Google access token is not needed after login and should be discarded.

### 6.4 Roles and authorization

| Role | How assigned | Access |
|---|---|---|
| `student` | Successful login with a valid `stu.ibu.edu.ba` account **and** recorded consent | Own dashboard, chat, scenarios, feedback, own points |
| `admin` | Email listed in the `ADMIN_EMAILS` environment secret (the researcher; optionally the supervisor) **and** `email_verified`. The admin domain can be `ibu.edu.ba` (staff) or a specific student address. | Everything under `/admin`, exports |
| (none) | Anyone else | Landing page, privacy notice, login only |

- Enforce roles with FastAPI dependencies (`require_student`, `require_admin`) on **every** route, API and page alike. Never rely on hiding links in the UI.
- Admin role is re-checked against `ADMIN_EMAILS` at every login; removing an address revokes access at the next request (server-side sessions).
- All `/admin` routes return 404, not 403, to non-admins (no discoverability).
- Every admin data view and export is written to `audit_log`.

---

## 7. Student Management and Participation Tracking

**Record per student** (table `users`, Section 10):

| Field | Purpose | Notes |
|---|---|---|
| `id` (UUID) | Internal key | Never shown to other students |
| `participant_id` (random, for example `P-7K3QX9`) | Pseudonymous ID used in all research tables and exports | Generated at registration; no derivation from the email |
| `email` | Login identity, contacting participants, awarding credit | PII; visible to admins only |
| `display_name` | Greeting in the UI | From the Google `name` claim; optional |
| `google_sub` | Stable Google account ID | Used for login matching (emails can change) |
| `created_at`, `last_seen_at` | Registration and activity | |
| `status` | `registered` → `consented` → `active` → `completed` / `withdrawn` / `blocked` | |
| `consent_version`, `consented_at` | Informed consent | See Section 15 |

Derived counters (number of sessions, questions, points, completed scenarios) are **computed from the event tables**, not stored as editable totals. This keeps them consistent and auditable. A cached `points_total` column may be added later for speed.

**Do not collect:** student ID numbers, phone numbers, profile photos, year of study, or faculty, unless the research design needs them (Decision required). If demographics are needed, collect them in the questionnaire as optional fields.

---

## 8. Gamification and Points System

The rules below are **recommendations, not final**. Points are a participation incentive and must not reward any particular *answer* or *rating*. Otherwise they bias the research data.

### 8.1 Proposed rules (configurable)

| Rule key | Event | Points | Limit / anti-abuse |
|---|---|---|---|
| `first_login` | First successful login + consent | 10 | Once per user |
| `daily_session` | First chat session on a calendar day | 5 | Once per day, maximum 7 days |
| `question` | A question that passes the validity filter | 2 | Maximum 20 per day; filter: ≥ 3 words, ≥ 15 characters, not a near-duplicate of the user's last 10 questions (normalized text, fuzzy ratio < 90) |
| `feedback` | Feedback submitted on an answer | 3 | One per interaction; any rating value earns the same points |
| `scenario_completed` | A predefined scenario finished (question asked + feedback given) | 15 | Once per scenario |
| `scenario_set_completed` | All scenarios in the assigned set completed | 30 | Once |
| `questionnaire` | Final questionnaire submitted | 25 | Once |

### 8.2 Storage and calculation

- `point_rules` (key, points, `max_per_user`, `max_per_day`, active, version) is editable by the admin, and its changes are audited.
- `point_events` is an append-only ledger: `user_id`, `rule_key`, `points`, `reference_type`, `reference_id`, `created_at`, `rule_version`.
- **Idempotency:** a unique constraint on `(user_id, rule_key, reference_id)`. For daily rules `reference_id` is the date; for once-only rules it is a constant. A duplicate insert fails, so points can never be awarded twice, even under retries or double clicks.
- Totals = `SUM(points)` over the ledger. Corrections are made by inserting negative "adjustment" events (admin-only, audited), never by editing rows.

### 8.3 Protecting research validity

- Points for feedback are **independent of the feedback content**. Students who rate answers "correct" earn the same as students who rate them "incorrect".
- Daily caps prevent spamming low-quality questions to farm points. Flag (do not delete) interactions that fail the validity filter, so analysis can exclude them.
- Record `points_visible` and the rule version per interaction, so the analysis can test for an incentive effect.
- If points are converted into course credit or prizes, that is an ethics question (possible coercion, fairness to non-participants). Decision required by the supervisor and the ethics body. The thesis should report the incentive scheme.

---

## 9. Research Data Collection Strategy

### 9.1 Principles

1. **No research data before consent.** Interaction logging starts only after the consent record exists.
2. **Pseudonymous research tables.** Interactions, feedback and scenarios reference `participant_id` / `user_id`, never the email. Exports for analysis contain `participant_id` only.
3. **Fixed, recorded configuration.** Every interaction stores the model, rag_type, α, query-correction flag, top_k, threshold, prompt version, and a hash of the knowledge-base index. Pilot data can then be matched to the paper's configurations.
4. **Log what `RAGResult` already provides; add only what analysis needs.**

### 9.2 What can be collected, and how

Legend for "Source": **E** = already produced by existing code (`RAGResult` or helpers), **N** = new code needed in the web layer, **F** = requires student feedback, **O** = offline post-hoc analysis.

| Data | Source | Automatic? |
|---|---|---|
| Pseudonymous student ID, session start/end, number of sessions/questions | N | Yes |
| Question text, corrected query, corrections | E (`corrected_query`, `query_corrections`) | Yes |
| Answer text | E (`answer`) | Yes |
| Retrieved document references (rank, `doc_key`, source file, page, score) | E (`retrieved_ids`, `source_documents`) | Yes |
| Retrieved chunk text | N (the adapter can call `engine.correct_and_retrieve()` itself, or re-resolve IDs; `RAGResult` does not include text) | Yes; see the storage note in 9.4 |
| Top / combined retrieval scores | E (`top_similarity_score`, per-doc `score`) | Yes; separate vector/BM25 sub-scores are **not** exposed by the existing engine |
| Retrieval time, generation time, total latency | E | Yes |
| Prompt/completion tokens, token source, tokens/s | E | Yes |
| Number of retrieved chunks, fallback flag | E | Yes |
| Model, rag_type, α | E (`model_name`, `rag_type`, `alpha`) | Yes |
| Errors and failed requests | E (`error`) + N (HTTP errors, timeouts, rate-limit rejections) | Yes |
| Refusal flag | N (apply `REFUSAL_RE` from `analyze_experiments.py`) | Yes |
| Hit@1/3/5, reciprocal rank | N (reuse `is_relevant` from `run_experiments.py`), **only for scenario questions** with ground truth | Yes |
| Helpful / correct / addressed the question / rating / comment | F | No |
| Answer correctness (expert grade) | O (researcher grading of a sample, as in the paper) | No |
| Faithfulness, answer relevance, context relevance/precision | O (LLM-as-judge, for example RAGAS, calibrated on manual grades) | Partly |
| Usability (for example the System Usability Scale) and overall satisfaction | F (questionnaire) | No |

### 9.3 Testing scenarios (proposed)

- Build scenario cards from `eval_questions.json`: show the student the **topic and the information need**, not the exact question. For example: "Find out how long a class lasts on the bachelor program and how long the break is" for P01.
- Students write the question in their own words. Store `scenario_id` with the interaction. This gives real phrasings with known `relevant_files` and `relevant_contains`, so Hit@k and MRR are computed exactly as in the paper. This directly tests the paper's question-wording threat to validity.
- Include 1–2 unanswerable scenarios (from U01–U10) to measure refusal on real phrasings.
- Assign each student a balanced random subset (for example 6 answerable + 1 unanswerable) to limit effort and spread coverage over all 40 questions.
- **Decision required:** reveal the expected answer after feedback (good for learning, but could bias later scenarios) or not. Recommendation: do not reveal.

### 9.4 Storage note on chunk text

Storing chunk text for every interaction duplicates public documents. Store `doc_key` + rank + score per retrieval, plus a hash of the index build (`kb_version`). The text can always be re-resolved from the versioned index. Keep the index files of the pilot version archived and unchanged.

---

## 10. Proposed Database Schema

PostgreSQL 15+. All timestamps are `timestamptz` (UTC). This is a **proposal**; it will be implemented as Alembic migrations in Phase 1/2.

```sql
-- Identity (PII lives only here)
CREATE TABLE users (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  participant_id   text UNIQUE NOT NULL,          -- random pseudonym, e.g. 'P-7K3QX9'
  google_sub       text UNIQUE NOT NULL,
  email            citext UNIQUE NOT NULL,
  display_name     text,
  role             text NOT NULL DEFAULT 'student' CHECK (role IN ('student','admin')),
  status           text NOT NULL DEFAULT 'registered'
                   CHECK (status IN ('registered','consented','active','completed','withdrawn','blocked')),
  created_at       timestamptz NOT NULL DEFAULT now(),
  last_seen_at     timestamptz
);

CREATE TABLE consents (
  id               bigserial PRIMARY KEY,
  user_id          uuid NOT NULL REFERENCES users(id),
  consent_version  text NOT NULL,                 -- e.g. 'v1-2026-12'
  accepted         boolean NOT NULL,
  created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE web_sessions (                       -- login sessions (server-side)
  id               text PRIMARY KEY,              -- random 256-bit token (store a hash)
  user_id          uuid NOT NULL REFERENCES users(id),
  created_at       timestamptz NOT NULL DEFAULT now(),
  last_used_at     timestamptz NOT NULL DEFAULT now(),
  expires_at       timestamptz NOT NULL,
  revoked          boolean NOT NULL DEFAULT false
);

-- Research data (pseudonymous: joins via user_id, exports use participant_id)
CREATE TABLE chat_sessions (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id          uuid NOT NULL REFERENCES users(id),
  started_at       timestamptz NOT NULL DEFAULT now(),
  ended_at         timestamptz,
  client_info      text                            -- coarse: 'mobile'/'desktop' only
);

CREATE TABLE system_configs (                     -- the frozen configurations students may hit
  id               text PRIMARY KEY,              -- e.g. 'pilot-A'
  model_key        text NOT NULL,                 -- 'groq' | 'gemini'
  model_name       text NOT NULL,
  rag_type         text NOT NULL,                 -- 'naive' | 'parent'
  alpha            numeric NOT NULL,
  top_k            int NOT NULL,
  similarity_threshold numeric NOT NULL,
  query_correction boolean NOT NULL,
  prompt_version   text NOT NULL,                 -- hash of SYSTEM_PROMPT
  kb_version       text NOT NULL                  -- hash of chroma_db + parent_docs_store build
);

CREATE TABLE scenarios (
  id               text PRIMARY KEY,              -- 'P01'..'P40', 'U01'..'U10'
  task_text        text NOT NULL,                 -- information need shown to student
  answerable       boolean NOT NULL,
  ground_truth     jsonb NOT NULL,                -- relevant_files, relevant_contains, source_page
  active           boolean NOT NULL DEFAULT true
);

CREATE TABLE scenario_assignments (
  user_id          uuid REFERENCES users(id),
  scenario_id      text REFERENCES scenarios(id),
  assigned_at      timestamptz NOT NULL DEFAULT now(),
  completed_at     timestamptz,
  PRIMARY KEY (user_id, scenario_id)
);

CREATE TABLE interactions (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  chat_session_id  uuid NOT NULL REFERENCES chat_sessions(id),
  user_id          uuid NOT NULL REFERENCES users(id),
  scenario_id      text REFERENCES scenarios(id),  -- NULL = free question
  config_id        text NOT NULL REFERENCES system_configs(id),
  created_at       timestamptz NOT NULL DEFAULT now(),
  question         text NOT NULL,
  corrected_query  text,
  query_corrections jsonb,
  answer           text,
  fallback_used    boolean,
  refused          boolean,                        -- REFUSAL_RE
  retrieved_chunks int,
  top_score        numeric,
  latency_s        numeric,
  retrieval_time_s numeric,
  generation_time_s numeric,
  prompt_tokens    int,
  completion_tokens int,
  token_source     text,
  tokens_per_second numeric,
  hit_at_1 boolean, hit_at_3 boolean, hit_at_5 boolean,  -- scenario questions only
  reciprocal_rank  numeric,
  error            text,
  http_status      int,
  valid_for_points boolean NOT NULL DEFAULT true,
  points_visible   boolean NOT NULL DEFAULT true
);

CREATE TABLE retrievals (
  interaction_id   uuid REFERENCES interactions(id) ON DELETE CASCADE,
  rank             int NOT NULL,
  doc_key          text NOT NULL,                 -- RAGResult.retrieved_ids
  source           text,
  score            numeric,
  is_relevant      boolean,                        -- scenario questions only
  PRIMARY KEY (interaction_id, rank)
);

CREATE TABLE feedback (
  id               bigserial PRIMARY KEY,
  interaction_id   uuid UNIQUE NOT NULL REFERENCES interactions(id),
  user_id          uuid NOT NULL REFERENCES users(id),
  helpful          boolean,
  correct          text CHECK (correct IN ('yes','partly','no','dont_know')),
  addressed_question boolean,
  rating           smallint CHECK (rating BETWEEN 1 AND 5),
  comment          text,
  created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE questionnaire_responses (
  id               bigserial PRIMARY KEY,
  user_id          uuid UNIQUE NOT NULL REFERENCES users(id),
  questionnaire_version text NOT NULL,
  answers          jsonb NOT NULL,                -- e.g. SUS items + satisfaction + optional demographics
  created_at       timestamptz NOT NULL DEFAULT now()
);

-- Gamification
CREATE TABLE point_rules (
  key              text PRIMARY KEY,
  points           int NOT NULL,
  max_per_user     int,
  max_per_day      int,
  active           boolean NOT NULL DEFAULT true,
  version          int NOT NULL DEFAULT 1,
  updated_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE point_events (
  id               bigserial PRIMARY KEY,
  user_id          uuid NOT NULL REFERENCES users(id),
  rule_key         text NOT NULL REFERENCES point_rules(key),
  rule_version     int NOT NULL,
  points           int NOT NULL,
  reference_type   text NOT NULL,                 -- 'interaction','feedback','scenario','date','once','adjustment'
  reference_id     text NOT NULL,
  created_at       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, rule_key, reference_id)
);

-- Accountability
CREATE TABLE audit_log (
  id               bigserial PRIMARY KEY,
  actor_user_id    uuid REFERENCES users(id),
  action           text NOT NULL,                 -- 'view_students','export_research','adjust_points',...
  details          jsonb,
  created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX ON interactions (user_id, created_at);
CREATE INDEX ON interactions (scenario_id);
CREATE INDEX ON point_events (user_id);
```

**Withdrawal:** set `users.status = 'withdrawn'` and delete or anonymize that user's interactions, feedback and questionnaire, according to the approved consent text (Decision required).

---

## 11. RAG Evaluation Metrics

| Metric | What it measures | Relevance to the research | How collected | Automatic? | Use in analysis |
|---|---|---|---|---|---|
| **Hit@k (k = 1, 3, 5)** | Whether a relevant chunk is in the top k | Same metric as the paper; enables a direct comparison of LLM-drafted vs. student phrasings | `is_relevant()` against scenario ground truth | Yes (scenario questions only) | Compare with paper Table V; McNemar per question |
| **MRR** | Rank of the first relevant chunk | Primary retrieval metric of the paper | Reciprocal rank from the same check | Yes (scenarios) | Bootstrap CIs (`bootstrap_mrr_ci.py` pattern) |
| **Retrieval precision@k / context precision** | Share of top-k chunks that are relevant | Reviewer-requested; computable without new LLM calls | Count `is_relevant` over `retrievals` | Yes (scenarios) | Complements Hit@k |
| **Recall@k** | Share of relevant passages retrieved | Meaningful only when there are several relevant units; Hit@k = Success@k here | Ground truth with multiple phrases per question | Yes (scenarios) | Report with the definition stated |
| **Refusal rate** | How often the answer is the fixed refusal | Safety/calibration finding of the paper | `REFUSAL_RE` on `answer` | Yes | Split by Hit@5 and answerable/unanswerable, as in paper Table VII |
| **Fallback rate** | No chunk above threshold | The paper found the threshold never fires; confirms whether this holds live | `fallback_used` | Yes | Descriptive |
| **Latency (total, retrieval, generation)** | Responsiveness | The "efficiency of support" part of the thesis title | `RAGResult` timings | Yes | Median/IQR; compare with paper Table VI |
| **Tokens, tokens/s** | Cost and throughput | Cost per answered question | API `usage_metadata` | Yes | Cost estimate for deployment |
| **Error rate** | Failed or timed-out calls, rate-limit hits | Reliability under real load | `error`, HTTP status | Yes | Descriptive; operational |
| **User-perceived helpfulness / correctness / relevance** | Student judgment of each answer | User-side quality, missing in the paper | Feedback widget | No (F) | Agreement with expert grades and with Hit@5 |
| **Satisfaction (1–5) and usability (SUS)** | Overall experience | User-study evidence for the thesis | Feedback + questionnaire | No (F) | Descriptive; per-config comparison if randomized |
| **Answer correctness (expert)** | Correct / partial / incorrect / refused | Same grading scheme as the paper | Researcher grades a sample offline | No (O) | Compare with student "correct" judgments |
| **Faithfulness / answer relevance / context relevance** | Grounding in the retrieved context | Hallucination analysis | Offline LLM judge (for example RAGAS) on exported interactions, validated against expert grades | Partly (O) | Report only with a calibration check |

Faithfulness and answer-relevance scores should **not** be computed live. An extra LLM call per question doubles cost and latency, and the judge's validity still has to be established offline.

---

## 12. Frontend Pages and UI/UX Design

All pages are server-rendered (Jinja2) and responsive, with a mobile-first layout. They are accessible: semantic HTML, keyboard navigation, WCAG AA contrast, visible focus states. Proposed UI language: Bosnian, with English labels optional (Decision required; note that the chatbot itself answers English questions poorly).

| Page | Route | Access | Content |
|---|---|---|---|
| Landing | `/` | public | Project title, one-paragraph explanation, what the assistant covers (the six documents), how testing works (steps 1–4), what data is collected (link to the privacy notice), "Sign in with Google (IBU student account)" button, researcher contact |
| Privacy & consent | `/privacy`, `/consent` | public / logged in | Full information sheet; consent checkbox(es); "I do not agree" exits without logging |
| Login error | `/auth/error` | public | Specific messages: non-IBU account, unverified email, consent declined, account blocked |
| Student dashboard | `/dashboard` | student | Welcome; points; sessions and questions count; scenario progress bar (for example 4 of 7); buttons "Free chat", "Next scenario", "Final questionnaire" |
| Chat | `/chat` | student | Conversation view; input limited to 1,000 characters; answer with a sources list (document + page); per-answer feedback (helpful yes/no, correct yes/partly/no/don't know, addressed question yes/no, 1–5 stars, optional comment); notice "Ask in Bosnian; covers study rules, scholarships, student guide" |
| Scenario | `/scenarios/{id}` | student | Task card (information need), embedded chat restricted to that scenario, required feedback to complete |
| Questionnaire | `/questionnaire` | student | SUS (10 items) + satisfaction + optional comments; shown after the scenario set is complete |
| Admin | `/admin/*` | admin | Section 14 |

**Chat UX details:**

- Show a typing indicator. Typical latency is 0.7–2.3 s (paper Table VI), with occasional outliers up to about 20 s, so show a "still working" message after 8 s and a clean error after the server timeout.
- Render answers as **sanitized** Markdown, for example `markdown-it` with HTML disabled, or server-side `bleach`.
- Do **not** show model name, α, scores, or token counts to students. These are researcher data, and showing them could influence feedback.
- Do not show the automatic query-correction note if correction is disabled. If it stays enabled, show it, because it changes the question.

---

## 13. IBU Branding and Visual Guidelines

Observed on https://www.ibu.edu.ba/ on 24 November 2026: the homepage HTML, the Next.js CSS bundles `b4d128129526726e.css` and `6a7f50510af96da8.css`, and the logo SVG.

| Element | Observation |
|---|---|
| Primary color | **IBU navy `#003A6D`**: the most frequent color in the CSS (341 uses); `msapplication-TileColor` and the mask-icon color; main color of the logo |
| Accent | **IBU gold `#937947`**: in the logo (vertical divider bar) and in "btn-gold-arrow" button icons; lighter gold `#BEAF91` also appears |
| Text / dark | `#161B25` (near-black, 314 uses), `#363636`, gray `#5C5F66` |
| Neutrals | `#8B8D92` (logo wordmark gray), `#D0D1D3`, `#E8E8E9`, `#F3F4F4`, `#F5F5F5` (light backgrounds) |
| Typography | **Inter** (weights 400/500/600/700/900) for body and UI; **Oswald** for a small number of display elements; both from Google Fonts |
| Buttons | Mostly square corners (`border-radius: 0` is the most frequent value), with a gold arrow icon on calls to action ("Find your program", "Apply now"); some pill and 8 px radii elsewhere |
| Navigation | Top bar with logo left; primary menu Faculties · Admission · In Focus · Explore · About; secondary links Student area, FAQ, Contact us, International/Domestic Students |
| Layout | Full-width hero sections, card grids with image + text, generous white space, multi-column footer with contacts and social links |
| Logo | Horizontal SVG wordmark in navy + gray with a gold vertical divider |

The CSS also contains Bulma framework defaults (`#485fc7`, `#f14668`, …), which are not part of the brand.

**Proposed design tokens (IBU-inspired):**

```css
:root {
  --ibu-navy: #003A6D;      /* headers, primary buttons, links */
  --ibu-gold: #937947;      /* accents, progress, points, focus ring */
  --ibu-gold-light: #BEAF91;
  --ink: #161B25;           /* body text */
  --muted: #5C5F66;
  --line: #D0D1D3;
  --surface: #FFFFFF;
  --surface-alt: #F5F5F5;   /* page sections, chat background */
  --font-body: "Inter", system-ui, sans-serif;
  --font-display: "Oswald", "Inter", sans-serif;
  --radius: 0;              /* square, like ibu.edu.ba buttons */
}
```

**Branding rules:**

- **Do not use the official IBU logo, or present the app as an official IBU service, without written permission** from IBU (marketing/communications and the supervisor). Until then, use the text title "IBU Study Assistant (research prototype)", the IBU colors and fonts, and a visible footer: "Research prototype for a Master's thesis at International Burch University. Not an official IBU service. Answers may be incomplete. Always check with the Student Office." Decision required: logo usage and hosting under an `ibu.edu.ba` subdomain.
- Check color contrast: navy on white passes WCAG AA; gold `#937947` on white is about 4.0:1, so use it for large text and accents only, not for body text.

---

## 14. Administrator Dashboard

Routes under `/admin`, protected by `require_admin` (Section 6.4). Every view and export is written to `audit_log`.

| View | Content |
|---|---|
| Overview | Registered / consented / active / completed / withdrawn counts; questions today and in total; median latency (24 h); error rate (24 h); LLM quota usage today |
| Students | Table: participant_id, email, name, registered, last seen, sessions, questions, scenarios completed, points, status; filter and search; actions: block/unblock, adjust points (with reason) |
| Student detail | Timeline of sessions and interactions (question, answer, sources, feedback), points ledger |
| Research metrics | Hit@k/MRR on scenario questions (compared with the paper's values), refusal rate by answerable/unanswerable, latency distribution, feedback distribution, top retrieved documents, questions with Hit@5 = 0 |
| Errors & activity | Recent errors (timeouts, 429s, exceptions) with interaction IDs; rate-limit rejections; login failures by reason |
| Points rules | Edit `point_rules` (versioned) |
| Exports | (1) **Research export** (CSV/Parquet, pseudonymous): interactions, retrievals, feedback, questionnaire, keyed by participant_id with no emails. (2) **Participation export** (CSV, contains emails): participant list with points and completion, for awarding credit or prizes. Kept separate so the research dataset never contains identities. |

---

## 15. Privacy, Security, and Research Ethics

### 15.1 Technical recommendations

| Topic | Recommendation |
|---|---|
| Informed consent | Shown after the first login, before any logging. Versioned text covering: purpose, what is logged (questions, answers, feedback, timing), that questions should not contain personal information, pseudonymization, who has access, retention, withdrawal, and contact. Store a `consents` row. Re-consent if the version changes. |
| Data minimization | Store only the fields in Section 10. No IP addresses in research tables; web-server access logs rotated after 14 days. Coarse device class only. |
| Free-text PII | Students may type personal data into questions or comments. Warn in the UI. Before export, run a simple scrubber for emails, phone numbers and student-ID patterns, and keep the original only in the database. |
| Pseudonymization | `participant_id` is random and stored only in `users`. Research exports join through it and drop `email`, `display_name` and `google_sub`. |
| Separation of PII | PII exists only in `users`. Optionally, keep it in a separate database schema with stricter grants. |
| Access control | Admin allowlist; least-privilege database user for the app; no direct database exposure to the internet; database credentials only in secrets. |
| Secure storage | Managed PostgreSQL with encryption at rest and TLS in transit; daily encrypted backups; EU region. |
| Sessions | See Section 6.3. Add security headers: HSTS, a CSP without inline scripts, `X-Content-Type-Options`, `Referrer-Policy`, `frame-ancestors 'none'`. |
| Abuse and cost protection | Per-user rate limit (for example 1 question per 5 s and 60 per day) and a global daily LLM token budget that switches to a "testing paused" message when reached. |
| Exports | Admin-only, audited, generated on demand; research exports pseudonymous; download over HTTPS only; no exports stored on the server. |
| Retention and deletion | Proposed: delete PII (`users.email`, `display_name`, `google_sub`) after credit is awarded or at most 6 months after the pilot ends. Keep the pseudonymous research data for the thesis period. Decision required. |
| Third-party processors | Questions and retrieved context are sent to Groq (US) and Google (Gemini API). Name them in the consent text; check their data-use and retention terms for the tier used (paid vs. free tiers differ on training use). |
| Secrets | `GROQ_API_KEY`, `GOOGLE_API_KEY`/`GEMINI_API_KEY`, `GOOGLE_CLIENT_ID/SECRET`, `SESSION_SECRET`, `DATABASE_URL`, `ADMIN_EMAILS` live in the platform's secret store, never in the repository or the image. Rotate the LLM keys that currently sit in `chatbot/.env` before going live. |

### 15.2 Decisions that require institutional approval

| Decision | Who decides |
|---|---|
| Whether the study needs ethics committee approval, and the approved consent text | IBU ethics committee / research office + supervisor |
| Legal basis and compliance with Bosnia and Herzegovina's personal-data-protection law and, if applicable, the GDPR (Unknown / Requires Investigation: which regime applies and whether a data-protection officer must be consulted) | IBU data-protection officer / legal |
| Sending student questions to US-based LLM providers | IBU data-protection officer / legal |
| Use of the IBU name, logo and an `ibu.edu.ba` subdomain | IBU marketing / IT |
| Recruiting students (mailing lists, in-class announcements) and any course credit for participation | Supervisor, faculty |
| Retention period and withdrawal handling | Ethics committee / supervisor |
| Allowing an external Google OAuth app on the student Workspace domain | IBU IT (Workspace admin) |

Do not assume that participation is covered by existing university policies, or that the planned processing is compliant by default.

---

## 16. Deployment and Hosting Strategy

### 16.1 Resource needs (from the existing stack)

- CPU-only inference of MiniLM; torch (CPU wheel) + sentence-transformers. Plan for **about 1.5–2 GB RAM per worker process** (Unknown / Requires Investigation: measure in Phase 1).
- Knowledge base on disk: `chroma_db/` (12 MB) + `parent_docs_store/` (2 MB), read-only at runtime.
- LLM work is remote; latency is dominated by the provider.

### 16.2 Recommended option: one container on an EU VM (or a container PaaS)

| Option | Pros | Cons |
|---|---|---|
| **EU VM (for example 2 vCPU / 4 GB) + Docker Compose (webapp + Caddy) + managed PostgreSQL** | Predictable cost, full control, automatic HTTPS via Caddy, persistent disk | You maintain the OS and updates |
| Container PaaS (for example Render, Railway, Fly.io) + its managed Postgres | Simple deploys, HTTPS included, secrets UI | Check memory limits (torch), EU region availability, cold starts on small plans |
| IBU-hosted server / subdomain | Institutional trust, possibly required for data protection | Depends on IBU IT; Unknown / Requires Investigation |

Hosting provider, region and budget: Decision required. Prefer an EU region.

### 16.3 Build and run

1. Initialize git; add `webapp/`; keep `.env` and generated data ignored (existing `.gitignore`).
2. Generate `requirements.lock` from the working venv (`pip freeze`), dropping unused packages (weaviate). Install torch from the CPU index to keep the image small.
3. Docker image: `python:3.12-slim`, copy `chatbot/*.py`, `chatbot/data/pravilnici/`, and either the prebuilt `chroma_db/` + `parent_docs_store/` or run `python ingest.py` at build time. Record the KB hash as `kb_version`.
4. Pre-download the MiniLM model at build time (no runtime download).
5. Run `uvicorn webapp.main:app --workers 2` (each worker loads its own engine; check memory) behind Caddy with TLS.
6. Run `alembic upgrade head` on deploy.
7. Health endpoint `/healthz` (database reachable, engine warmed).

### 16.4 Environment variables (proposed, new ones in bold)

`GROQ_API_KEY`, `GOOGLE_API_KEY`, `GROQ_MODEL`, `GEMINI_MODEL`, `GROQ_REASONING_EFFORT`, `GEMINI_THINKING_LEVEL`, `LLM_TIMEOUT`, `FORCE_IPV4` (`0` on servers unless needed), `CHROMA_PATH`, `PARENT_STORE_PATH`, `EMBEDDING_MODEL`, `RAG_TOP_K`, `RAG_SIMILARITY_THRESHOLD`, **`GOOGLE_CLIENT_ID`**, **`GOOGLE_CLIENT_SECRET`**, **`ALLOWED_STUDENT_DOMAIN=stu.ibu.edu.ba`**, **`ADMIN_EMAILS`**, **`SESSION_SECRET`**, **`DATABASE_URL`**, **`PILOT_CONFIG_ID`**, **`DAILY_TOKEN_BUDGET`**, **`PUBLIC_BASE_URL`**.

### 16.5 Logging and monitoring

- Structured JSON application logs to stdout, without question text, keyed by interaction ID.
- Uptime check on `/healthz`; alert on error-rate spikes and when the daily LLM budget reaches 80%.
- Optional error tracking (for example Sentry) with PII scrubbing enabled.

### 16.6 Scalability

A pilot of up to a few hundred students with bursty usage is well within one container. The real limit is the **LLM provider quota**, not compute. Groq free tier ≈ 200k tokens/day ≈ 115 questions/day at the measured ~1,720 tokens per call. Budget accordingly, or use a paid tier.

---

## 17. Testing Strategy

| Level | What | How |
|---|---|---|
| Unit | Domain validation (Gmail, other domains, `email_verified=false`, missing `hd`, uppercase email, `stu.ibu.edu.ba.evil.com`); points idempotency and caps; question validity filter; pseudonym generation; refusal detection; Hit@k computation | pytest with crafted ID-token claim sets |
| Integration | Full login flow with a mocked OIDC provider; consent gate blocks logging; chat API persists all `RAGResult` fields; feedback is linked to the correct interaction; admin routes return 404 for students | pytest + httpx `AsyncClient` against a test Postgres |
| **RAG behavior preservation** | The web adapter must produce **identical retrieval** to the paper for the same config | Run the 40 Bosnian eval questions through the adapter with the fixed config and compare `retrieved_ids` with `results/retrieval_runs.csv` (Experiment A/C rows); require an exact match |
| Security | Auth bypass attempts, IDOR (student A reading B's interactions), CSRF, XSS through model output and comments, rate limits, header check, dependency audit (`pip-audit`) | Manual checklist + automated tests; OWASP ZAP baseline scan on staging |
| Load | 30 concurrent users for 10 minutes on staging with the LLM mocked (no quota use), then a short real-LLM smoke test | Locust or k6 |
| Data validation | After a staged run: every interaction has a config_id, timings, tokens; no research row without consent; export contains no emails | SQL checks + an export test |
| Usability | 3–5 students complete the flow on staging and think aloud; fix confusion before the pilot | Short session; note issues |

---

## 18. Implementation Roadmap

### Phase 1: Project Preparation and Architecture

- **Objective:** a reproducible base and confirmed decisions.
- **Features:** none user-visible.
- **Technical tasks:**
  - initialize git;
  - pin dependencies (lock file, CPU torch);
  - remove unused weaviate dependencies from the *new* webapp requirements (leave `chatbot/requirements.txt` as is or update it separately);
  - create the `webapp/` skeleton;
  - set up Alembic and the schema from Section 10;
  - measure memory of one engine instance;
  - decide hosting and pilot configuration;
  - compute the `kb_version` hash;
  - resolve the Section 19 blocking questions (domain type, ethics, budget, config).
- **Dependencies:** answers from IBU IT, the supervisor and the ethics body.
- **Deliverables:** repo with skeleton, schema migration, architecture decision record, approved consent draft (or a submitted request).
- **Acceptance criteria:**
  - `docker build` works;
  - an empty app serves `/healthz`;
  - migrations apply to a fresh database;
  - the decisions are written down.
- **Risks:** approval delays.

### Phase 2: Authentication and User Management

- **Objective:** only verified IBU students (and admins) get in.
- **Features:** Google login, domain/`hd`/`email_verified` checks, user registration, consent gate, server sessions, logout, roles.
- **Technical tasks:** Google Cloud OAuth client (redirect URIs for staging and production), Authlib integration, `users`/`consents`/`web_sessions` tables, `require_student`/`require_admin` dependencies, CSRF, error pages.
- **Dependencies:** Phase 1; OAuth client credentials (domain type confirmed as Google, 24 November 2026).
- **Deliverables:** working login on staging.
- **Acceptance criteria:**
  - a Gmail or other-domain account is rejected server-side, including by a direct callback replay;
  - an IBU account lands on consent, then the dashboard;
  - admin routes are invisible to students;
  - unit tests from Section 17 pass.
- **Risks:** OAuth consent-screen publishing status; Workspace admin blocks third-party apps.

### Phase 3: Chatbot Integration

- **Objective:** the existing RAG pipeline answers authenticated users with identical behavior.
- **Features:** chat API and page, session tracking, sources display.
- **Technical tasks:**
  - `chat_service` that loads `RAGEngine(model, rag_type, alpha, use_query_correction)` for the configured `system_configs` row at startup;
  - warm-up;
  - thread-pool execution;
  - input limits;
  - per-user and global rate limits;
  - generic user-facing error messages;
  - `chat_sessions` handling.
- **Dependencies:** Phase 2; the pilot configuration decided.
- **Deliverables:** chat working end to end on staging.
- **Acceptance criteria:**
  - the behavior-preservation test (Section 17) passes with exact `retrieved_ids` equality;
  - no modifications to `chatbot/*.py`;
  - p95 latency on staging is comparable to the paper's measurements.
- **Risks:** thread-safety of lazy initialization; memory per worker; provider quota.

### Phase 4: Research Data Collection

- **Objective:** every interaction and every piece of feedback is stored, linked and exportable.
- **Features:** interaction and retrieval logging, refusal flag, scenario Hit@k/MRR, feedback widget, questionnaire, scenario assignment.
- **Technical tasks:**
  - persist all `RAGResult` fields;
  - reuse `REFUSAL_RE` and `is_relevant` (import them, or copy them into a shared module without changing behavior);
  - load `eval_questions.json` into `scenarios` with researcher-written task texts;
  - balanced random assignment;
  - feedback and questionnaire endpoints;
  - research export.
- **Dependencies:** Phase 3; approved consent text; final feedback and questionnaire items.
- **Deliverables:** research export with a data dictionary.
- **Acceptance criteria:**
  - data validation checks pass;
  - Hit@k computed for scenario questions matches an offline recomputation;
  - no logging occurs without consent.
- **Risks:** scenario texts leaking the document wording (which reintroduces the lexical bias); students skipping feedback.

### Phase 5: Gamification

- **Objective:** motivating, abuse-resistant participation points.
- **Features:** points ledger, rules, dashboard progress, caps.
- **Technical tasks:** `point_rules`/`point_events`, award hooks on events, validity filter, admin rule editing, adjustments with audit.
- **Dependencies:** Phases 2–4; rules approved by the supervisor.
- **Deliverables:** points shown on the dashboard; admin ledger view.
- **Acceptance criteria:**
  - double submissions never double-award (tested);
  - caps are enforced;
  - feedback points do not depend on the rating value.
- **Risks:** incentives bias behavior; the credit/coercion question.

### Phase 6: Frontend and User Experience

- **Objective:** a coherent, IBU-styled, accessible interface.
- **Features:** landing, privacy/consent, dashboard, chat, scenarios, questionnaire, admin dashboard and exports.
- **Technical tasks:** Jinja2 templates, CSS tokens (Section 13), sanitized Markdown rendering, responsive layout, accessibility pass, admin charts (server-generated tables plus a lightweight chart library, or plain tables).
- **Dependencies:** Phases 2–5; branding permission (logo yes/no).
- **Deliverables:** all pages on staging.
- **Acceptance criteria:**
  - Lighthouse accessibility ≥ 90;
  - works at 360 px width;
  - no model or α details visible to students;
  - XSS tests pass.
- **Risks:** scope creep in the UI; logo permission not granted.

### Phase 7: Testing and Validation

- **Objective:** confidence in security, correctness and data quality.
- **Features:** none new.
- **Technical tasks:** run the Section 17 plan; fix findings; usability session with 3–5 students; dry-run export and analysis notebook.
- **Dependencies:** Phases 1–6.
- **Deliverables:** test report; fixed issues; analysis script that runs on the staged data.
- **Acceptance criteria:**
  - all critical and high findings are fixed;
  - the behavior-preservation test passes;
  - the export reproduces in the analysis notebook.
- **Risks:** late discovery of concurrency or memory issues.

### Phase 8: Deployment and Student Pilot

- **Objective:** a live HTTPS service and the first real participants.
- **Features:** production environment, monitoring, budget guard.
- **Technical tasks:**
  - production database and secrets;
  - rotate API keys;
  - domain and DNS;
  - Caddy/TLS;
  - backups;
  - alerts;
  - a soft launch with a small group, then a wider invitation;
  - a pilot schedule and freeze of the configuration and KB version for the whole pilot.
- **Dependencies:** all approvals; budget.
- **Deliverables:** public URL; pilot announcement; daily monitoring checklist.
- **Acceptance criteria:**
  - a valid TLS certificate;
  - health checks green;
  - the first 10 participants complete without errors;
  - research exports verified.
- **Risks:** provider outages or 503s (seen with Gemini during the experiments; IPv6 issues needed `FORCE_IPV4`); quota exhaustion; low participation.

---

## 19. Risks, Dependencies, and Open Questions

### 19.1 Risks

| Risk | Impact | Mitigation |
|---|---|---|
| IBU Workspace admin blocks third-party OAuth apps, or the ID token lacks the `hd` claim | Students cannot sign in | Test one real student login in Phase 2; ask IBU IT to allow the client ID |
| No ethics/data-protection approval in time | Pilot cannot start | Submit early; the pilot can only start after approval |
| LLM quota or budget | Service stops mid-pilot | Paid tier, daily budget guard, per-user caps |
| English questions always refused | Frustration, misleading feedback | Tell users clearly; record language; decide about multilingual retrieval |
| Fuzzy corrector alters correct words | Worse answers, confusing UI | Decide on/off before the pilot; record in `system_configs` |
| Points bias feedback | Invalid research data | Content-independent points; record the incentive; report it |
| PII in free-text questions | Privacy breach in the dataset | UI warning, scrubber before export, restricted access |
| Changing configuration or KB mid-pilot | Incomparable data | Freeze `config_id` and `kb_version`; changes create a new config ID |
| Concurrency issues in `RAGEngine` lazy init | Intermittent errors | Startup warm-up; load test |
| Branding without permission | Reputational and legal issue | Text-only branding until approved; disclaimer |

### 19.2 Open questions (need your input)

1. ~~**Auth domain:** Are `@stu.ibu.edu.ba` accounts Google Workspace accounts?~~ **Answered: yes (24 November 2026).** Remaining check: will IBU IT allow an external OAuth app? Verify with one test login in Phase 2.
2. **Ethics:** Is ethics committee approval required, and who approves the consent text? Which data-protection regime applies (BiH law, GDPR)? *(blocking)*
3. **Pilot configuration:** Which model(s), which RAG strategy and α, and fuzzy correction on or off?
   - Option A: the paper's fixed configuration (Naive RAG, α = 0.5, gpt-oss-120b), for comparability.
   - Option B: the best retrieval found (Parent-Document, α = 0.25).
   - Option C: random assignment of students to two configurations (a between-subjects comparison; needs more participants).

   *(blocking)*
4. **Budget:** paid Groq/Gemini tier, and a hosting budget? Who pays? *(blocking)*
5. **Language:** UI in Bosnian, English, or both? Should English questions be supported (this would mean changing the embedding model, which alters the system studied)?
6. **Points:** Are points purely symbolic, or do they lead to prizes or course credit? Who approves?
7. **Scenarios:** How many per student, and should the expected answer be revealed afterwards?
8. **Questionnaire:** Use SUS plus custom items? Should demographics be collected at all?
9. **Retention:** How long are PII and research data kept? How is withdrawal handled (delete vs. anonymize)?
10. **Branding and domain:** Can the IBU logo and an `ibu.edu.ba` subdomain be used?
11. **Admins:** Who besides you gets admin access (supervisor, co-authors)?
12. **Pilot size and timeline:** target number of students and the testing window; this determines quota needs and statistical power.

---

## 20. Final Technical Recommendations

1. **Wrap, don't rewrite.** A new FastAPI `webapp/` imports `chatbot/rag_engine.py` unchanged. Gradio remains a local research tool.
2. **Server-side OIDC with Authlib.** Accept a user only if `email_verified`, `hd == stu.ibu.edu.ba`, and the email suffix all hold. Use server-side sessions and an env-based admin allowlist.
3. **PostgreSQL as the single source of truth**, with PII isolated in `users` and pseudonymous research tables keyed by `participant_id`.
4. **Freeze and record the configuration** (`system_configs`, `kb_version`, `prompt_version`) for every interaction. Verify identical retrieval with the paper's eval set before launch.
5. **Use ground-truth scenarios** so real student phrasings yield Hit@k/MRR comparable to the paper. This is the highest research value of the pilot.
6. **Content-independent, idempotent points** with caps, stored as an append-only ledger.
7. **One container + Caddy (HTTPS) on an EU host + managed Postgres**, with a daily LLM budget guard.
8. **Get the approvals first.** Ethics, data protection, IT (OAuth), and branding are on the critical path, not afterthoughts.

---

## HANDOFF SUMMARY FOR FUTURE AI IMPLEMENTATION

**Project.** Master's thesis at International Burch University (IBU), Sarajevo. Hybrid RAG chatbot answering student questions from six official IBU PDF rulebooks in Bosnian. The offline evaluation is complete and written up in `documentation/IJCSMC_RAG_Paper.docx`; results are in `chatbot/results/`. The goal now is a **public, authenticated web app** where IBU students test the chatbot, earn points, and generate research data.

**What exists (do not modify):**

- `chatbot/rag_engine.py`:
  - `RAGEngine(model="groq"|"gemini", rag_type="naive"|"parent", alpha=float, top_k=5, similarity_threshold=0.3, use_query_correction=True)`;
  - `.query(question) -> RAGResult`;
  - `.correct_and_retrieve(question)`;
  - `RAGResult` fields: `answer`, `response_time`, `retrieved_chunks`, `top_similarity_score`, `source_documents`, `fallback_used`, `prompt_tokens`, `completion_tokens`, `model_name`, `rag_type`, `alpha`, `tokens_per_second`, `query_corrections`, `corrected_query`, `retrieved_ids`, `retrieval_time`, `generation_time`, `token_source`, `error`.
  - The LLM call has a hard timeout (`LLM_TIMEOUT`), `max_retries=0`, and API token counts.
- Indexes: `chatbot/chroma_db/` (collections `ibu_naive`, `ibu_child`) and `chatbot/parent_docs_store/` (BM25 pickles, parent docs). Rebuild with `cd chatbot && python ingest.py` (PDFs in `data/pravilnici/`; FAQ excluded by default).
- Ground truth: `chatbot/data/eval_questions.json` (`_meta` + `questions`: 40 answerable P01–P40 with `relevant_files`, `relevant_contains`, `source_page`, `expected_answer`, `answer_keyphrases`; 10 unanswerable U01–U10).
- Helpers to reuse: `REFUSAL_RE` (`chatbot/analyze_experiments.py:35`); `is_relevant(doc, q)` (`chatbot/run_experiments.py:71`).
- `chatbot/app.py` (Gradio) and `chatbot/cli.py`: local research tools only. They are **not** multi-user safe (global session ID, global engine, file-rewrite rating).
- Logging today: `logs/*.jsonl`, `thesis_data.csv` (file-based). Do not mix pilot data into these.
- Environment: Python 3.12, LangChain 1.2, ChromaDB 1.5.5, sentence-transformers 3.0.1, torch 2.11, Gradio 6.10; `.env` holds GROQ/GEMINI keys and `FORCE_IPV4=1` (needed on the author's home network because of broken IPv6 to googleapis). No git, no Docker, no database, no auth.

**What to build:**

- A new `webapp/` with FastAPI + Jinja2 + a small amount of JS, SQLAlchemy + Alembic, and PostgreSQL.
- Google OIDC through Authlib.
- Pages: landing, privacy/consent, dashboard, chat, scenarios, questionnaire, admin.
- One Docker image behind Caddy (HTTPS).

**Authentication rules:**

- Accept a student only if the validated ID token has `email_verified=true`, `hd=="stu.ibu.edu.ba"`, and the email ends with `@stu.ibu.edu.ba`.
- Admin = email in the `ADMIN_EMAILS` secret.
- Server-side sessions (HttpOnly, Secure, SameSite=Lax), CSRF token, role dependencies on every route, `/admin` returns 404 to non-admins.

**Data model:** Section 10 (`users`, `consents`, `web_sessions`, `chat_sessions`, `system_configs`, `scenarios`, `scenario_assignments`, `interactions`, `retrievals`, `feedback`, `questionnaire_responses`, `point_rules`, `point_events` with `UNIQUE(user_id, rule_key, reference_id)`, `audit_log`). PII only in `users`; research exports use `participant_id`.

**Core features:**

- Consent gate before any logging.
- Chat through a `chat_service` adapter holding preloaded `RAGEngine` instances per `system_configs` row, run in a thread pool, warmed at startup.
- Persist all `RAGResult` fields plus the refusal flag plus Hit@k/RR for scenario questions.
- Feedback (helpful, correct yes/partly/no/don't know, addressed, 1–5, comment).
- Balanced scenario assignment from the eval set, with task texts that do not copy the document wording.
- SUS questionnaire.
- Content-independent points with caps.
- Admin overview, students, metrics, errors, rule editing, two separate exports (pseudonymous research vs. participation with emails), audit log.

**Security and privacy constraints:**

- No logging without consent; data minimization; PII scrubbing before export.
- EU hosting; secrets only in environment variables; rotate the existing keys.
- Per-user and global LLM budget limits.
- Sanitized Markdown output.
- Security headers.
- No IBU logo or "official" framing without permission; show the disclaimer footer.

**Implementation order:**

1. Git + lock file + skeleton + schema.
2. Auth, consent, roles.
3. Chat adapter + behavior-preservation test (retrieved IDs for the 40 Bosnian questions must equal `results/retrieval_runs.csv` for the chosen config).
4. Research logging, scenarios, feedback, export.
5. Points.
6. UI with IBU tokens (navy `#003A6D`, gold `#937947`, ink `#161B25`, Inter/Oswald, square buttons).
7. Tests (Section 17).
8. Deploy and pilot.

**Key decisions already made in this plan:**

- Python and FastAPI, not Node.
- No SPA.
- No Firebase.
- PostgreSQL, not files.
- Gradio is not public.
- `chatbot/` code stays untouched.
- Points never depend on rating values.
- Configuration and KB are frozen per pilot.

**Must be answered before coding:** Section 19.2, items 2–4 (ethics/data protection, pilot configuration, budget). Item 1 is answered: `@stu.ibu.edu.ba` accounts are Google accounts, so use Google OIDC; check in Phase 2 that the ID token has `hd` and that IBU's Workspace allows the app. Then items 5–12.
