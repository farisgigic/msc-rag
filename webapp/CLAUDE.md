# webapp/ — pilot web aplikacija, "proposal 1" (legacy)

FastAPI aplikacija u kojoj se IBU studenti prijavljuju Google nalogom (`@stu.ibu.edu.ba`), testiraju RAG chatbot iz `../chatbot`, rješavaju scenarije, ocjenjuju odgovore, popunjavaju SUS upitnik i skupljaju bodove. Admin prati učešće i izvozi istraživačke podatke.

**Status:** zamrznuto. Aktivni razvoj i produkcija su u `../webapp1` (kopija ove aplikacije, s vlastitim KB-om, linkovima na izvore, glossary-jem i pamćenjem razgovora). Ovdje mijenjaj samo kad se to izričito traži. Jedino `webapp/` ima bs/en i18n sloj (`i18n.py`); prenos u webapp1 bio bi poseban zadatak.

## Pokretanje (uvijek iz root foldera `magistarski/`)

```bash
cp webapp/.env.example webapp/.env          # ADMIN_EMAILS, DEV_LOGIN_ENABLED=true
PYTHONHASHSEED=0 chatbot/venv/bin/uvicorn webapp.main:app --port 8000 --reload --reload-dir webapp
chatbot/venv/bin/python -m pytest webapp/tests -q
DATABASE_URL=... chatbot/venv/bin/alembic -c webapp/alembic.ini upgrade head
docker build -f webapp/Dockerfile -t ibu-rag-pilot .
```

- Aplikacija se pokreće kao paket `webapp` (importi `from webapp.x import ...`) i koristi `chatbot/venv`. Vlastiti venv nema.
- Bez `GOOGLE_CLIENT_ID` login vodi na `/auth/dev-login`.
- LLM ključevi (Groq/Gemini) čitaju se iz `chatbot/.env`.
- Testovi koriste privremenu SQLite bazu i `FakeBackend` (bez LLM poziva). `TEST_DATABASE_URL=postgresql+psycopg://...` pokreće ih na Postgresu. `test_rag_preservation.py` učitava pravi engine nad `chatbot/kb_backup_paper_2026-11-10` i preskače se ako indeksa nema.

## Struktura

| Fajl | Uloga |
|---|---|
| `main.py` | `create_app()` factory, lifespan (seed bodova/scenarija, učitavanje RAG backenda, `SystemConfig`), security headeri, `/healthz` |
| `config.py` | pydantic `Settings` (env + `webapp/.env`), `check_production_safety()`, putanje (`CHATBOT_DIR`) |
| `auth.py`, `security.py`, `deps.py` | Google OIDC + dev login, server-side sesije, CSRF, `require_participant` / `require_admin` (404 za ne-admine) |
| `db.py`, `models.py` | SQLAlchemy engine i modeli; lični podaci samo u `users`, istraživačke tabele koriste id |
| `chat_service.py` | adapter na `chatbot/rag_engine.py` (`sys.path` + import bez izmjena), `config_id`, "uncertain" drugi prolaz |
| `routes_student.py`, `routes_admin.py` | studentske stranice i `/api/chat`, `/api/feedback`; admin pregled, bodovi, izvozi |
| `scenarios.py`, `questionnaire.py`, `points.py` | scenariji (`data/scenario_tasks.json` + ground truth iz `chatbot/data/eval_questions.json`), SUS upitnik, idempotentan ledger bodova |
| `research.py`, `exports.py` | kopije koda iz rada (refusal/relevance), metrike; pseudonimni `research.zip` i `participation.csv` s emailovima |
| `templating.py`, `i18n.py` | Jinja2, `markdown` filter (`html=False`), `static_url()`; prevod UI-a bs→en |
| `templates/`, `static/` | HTML (+ `admin/`), `css/app.css`, `js/chat.js`, `js/admin.js` |
| `migrations/` | Alembic, revizije 0001–0003 (webapp1 nastavlja do 0006) |
| `tools/curriculum_summaries.py` | pretvara tabele kurikuluma iz PDF-a u HTML sažetke za KB |

## Pravila i zamke

- **Uvijek `PYTHONHASHSEED=0`.** Redoslijed rezultata hibridne pretrage kod jednakih skorova zavisi od hash seeda.
- **Ne mijenjaj kod u `chatbot/`** zbog ove aplikacije. Importuje se bez izmjena, a test provjerava da su kopije u `research.py` identične originalima.
- **Config drift:** svaka `Interaction` čuva `config_id`. S fiksnim `PILOT_CONFIG_ID` aplikacija neće startati ako se postavke, prompt ili indeks promijene. S `auto` se ID gradi iz postavki i otiska KB-a, pa novi ingest znači novu konfiguraciju.
- **Izmjena `models.py`** traži novu Alembic reviziju. Dev i testovi koriste `create_all`, produkcija samo migracije.
- **Bezbjednost:** rute koje mijenjaju stanje imaju `verify_csrf`. CSP ne dozvoljava inline JS. Odgovor modela uvijek ide kroz `markdown` filter.
- **Istraživački i lični podaci se ne miješaju.** Izvozi isključuju admin saobraćaj i studente koji su povukli saglasnost, a pregledi ličnih podataka se bilježe u audit log.
- **UI tekst:** bosanski u templateima je izvor. Omotaj ga s `_()` i dodaj prevod u `i18n.EN`.
- **DRAFT sadržaj** (tekst saglasnosti, scenariji, SUS formulacije) ne ide u pravi pilot bez odobrenja. Promjena upitnika traži novi `QUESTIONNAIRE_VERSION`.
- **Produkcija odbija start** ako je uključen dev login, `CONSENT_APPROVED=false`, `SESSION_SECRET` kraći od 32 znaka, nema Google klijenta ili `ADMIN_EMAILS`, ili `PUBLIC_BASE_URL` nije https.
- Docker image koristi `RAG_PROFILE=paper` i MiniLM nad `chatbot/chroma_db`, dok lokalni `.env` pokazuje na `chatbot/kb_v2` i bge-m3. Lokalno ponašanje se zato razlikuje od image-a.
- Ne commitaju se: `.env`, `*.db*`, `backups/`, `chroma_db/`, `parent_docs_store/`.
