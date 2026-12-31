# webapp1/ — pilot web aplikacija, "proposal 2" (aktivna, produkcija na Azure-u)

FastAPI aplikacija u kojoj se IBU studenti prijavljuju Google nalogom (`@stu.ibu.edu.ba`) i koriste RAG chatbot iz `../chatbot`. Mogu ocjenjivati odgovore, popuniti SUS upitnik i skupljati bodove; scenariji su opcioni (`SCENARIOS_ENABLED`). Admin prati učešće i izvozi istraživačke podatke.

Nastala je kao kopija `../webapp`. Razlike: vlastiti KB u `kb/` (sinhronizovan s ibu.edu.ba), klikabilni izvori (PDF se otvara na citiranoj stranici), bge-m3 pipeline, rječnik studentskih izraza, pamćenje razgovora, nove admin funkcije. bs/en prevod interfejsa (`i18n.py`) je prenesen iz webapp-a.

Produkcija: https://ibu-rag-pilot.azurewebsites.net (Azure App Service B3). Detalji u `../DEPLOY.md` i `DEPLOY_PLAN.md`.

## Komande (uvijek iz root foldera `magistarski/`)

```bash
cp webapp1/.env.example webapp1/.env       # ADMIN_EMAILS, DEV_LOGIN_ENABLED=true
PYTHONHASHSEED=0 chatbot/venv/bin/uvicorn webapp1.main:app --port 8001 --reload --reload-dir webapp1
PYTHONHASHSEED=0 chatbot/venv/bin/python -m pytest webapp1/tests -q
DATABASE_URL=... chatbot/venv/bin/alembic -c webapp1/alembic.ini upgrade head
chatbot/venv/bin/alembic -c webapp1/alembic.ini revision --autogenerate -m "..."
./webapp1/deploy.sh <tag> [--skip-tests]   # build + push u ACR + prebacivanje Azure app-a (~25–35 min)
./webapp1/deploy.sh --rollback <tag>
az webapp log tail -g ibu-pilot -n ibu-rag-pilot
```

- Aplikacija se pokreće kao paket `webapp1` (importi `from webapp1.x import ...`) i koristi `chatbot/venv`.
- Bez `GOOGLE_CLIENT_ID` login vodi na dev login: `@stu.ibu.edu.ba` postaje student, adresa iz `ADMIN_EMAILS` admin, ostalo se odbija.
- LLM ključevi se lokalno čitaju iz `chatbot/.env`; u kontejneru iz `webapp1/.env` ili Azure app settings.
- Testovi koriste privremenu SQLite bazu i `FakeBackend` (bez LLM poziva). `TEST_DATABASE_URL=postgresql+psycopg://...` ih pokreće na Postgresu. `test_rag_preservation.py` se preskače ako paper indeksi ne postoje.
- GitHub Actions (`../.github/workflows/tests.yml`) pokreće ove testove na svaki PR.

## Struktura

| Fajl | Uloga |
|---|---|
| `main.py` | `create_app()` factory, lifespan (seed, učitavanje RAG backenda, `SystemConfig`), security headeri, `/healthz` |
| `config.py` | pydantic `Settings` (env + `webapp1/.env`), putanje (`CHATBOT_DIR`, `KB_DIR`), `check_production_safety()` |
| `chat_service.py` | adapter na `chatbot/rag_engine.py`: `RagChatBackend` (odgovor, uncertain drugi prolaz, povezani dokumenti, istorija), `source_links`, `resolve_config_id`, `sync_system_config` |
| `query_glossary.py` | rječnik studentskih izraza koji proširuje samo upit za pretragu (npr. midterm → parcijalni ispit); LLM dobija originalno pitanje |
| `auth.py`, `security.py`, `deps.py` | Google OIDC + dev login, server-side sesije (`ibu1_session`), CSRF, `require_participant` / `require_admin` (404 za ne-admine) |
| `db.py`, `models.py` | SQLAlchemy engine i modeli; lični podaci samo u `users` |
| `routes_student.py` | stranice, `/chat` (vraća zadnji razgovor, `?new=1` počinje novi), `/api/chat`, `/api/feedback`, upitnik |
| `routes_admin.py` | `/admin`: pregled, lista studenata (pretraga, sortiranje, paginacija), CRUD, bodovi, metrike, izvozi; sve ide u audit log |
| `scenarios.py`, `questionnaire.py`, `points.py` | scenariji, SUS upitnik, append-only ledger bodova |
| `research.py`, `exports.py` | kopije koda iz rada (refusal/relevance), metrike; pseudonimni `research.zip` i `participation.csv` s emailovima |
| `templating.py`, `templates/`, `static/` | Jinja2, `markdown` filter (`html=False`), CSS/JS bez inline skripti |
| `i18n.py` | prevod interfejsa bs→en (cookie `lang`, ruta `/lang/{code}`); `templates/_consent_text_en.html` je engleski tekst saglasnosti |
| `migrations/` | Alembic revizije 0001–0006 |
| `kb/` | `sources.json` (koji dokumenti ulaze) i `manifest.json` (URL, SHA-256) su u gitu; indeks `chroma_bgem3/` + `store_bgem3/` i preuzeti PDF-ovi nisu |
| `tools/sync_ibu_docs.py` | sinhronizacija `kb/` s ibu.edu.ba i re-indeksiranje preko `chatbot/ingest.py` (`--check`, `--no-ingest`, `--force-ingest`) |
| `tools/eval_pilot.py` | offline eval `RagChatBackend` (pravi LLM pozivi) → `eval_results/<config_id>.json` |
| `tools/curriculum_summaries.py` | HTML sažeci kurikuluma u `chatbot/data/faq_html/` |
| `data/` | `scenario_tasks.json` (DRAFT), `real_questions.json` (stvarna pitanja iz pilota) |

Ključne postavke (`config.py`, env = ime velikim slovima): `PILOT_CONFIG_ID` (`auto`), `PILOT_MODEL` (groq/gemini; Azure koristi gemini), `PILOT_RAG_TYPE`, `PILOT_ALPHA`, `PILOT_HISTORY_TURNS`, `PILOT_QUERY_GLOSSARY`, `PILOT_UNCERTAIN_ANSWERS`, `SCENARIOS_ENABLED`, `EMBEDDING_MODEL` (bge-m3), `RAG_PROFILE`, `CHROMA_PATH`, `PARENT_STORE_PATH`. `RERANKER` čita `chatbot/settings.py`.

## Pravila i zamke

- **Uvijek `PYTHONHASHSEED=0`** (postavljen je u Dockerfile-u). Hibridna pretraga kod jednakih skorova zavisi od hash seeda.
- **`RagChatBackend` fiksira `EMBEDDING_MODEL`, `RAG_PROFILE`, `CHROMA_PATH` i `PARENT_STORE_PATH`** na `webapp1/kb`. `chatbot/.env` daje samo API ključeve.
- **Ne piši u `chatbot/` ni `webapp/`** iz webapp1 (izuzetak: `curriculum_summaries.py` piše u `chatbot/data/faq_html/`). Kod iz `chatbot/` se importuje bez izmjena, a test provjerava da su kopije u `research.py` identične originalima.
- **`PILOT_CONFIG_ID=auto`** gradi ID iz postavki i otiska KB-a, npr. `naive-a050-gemini-fcc-unc12-stem-bgem3-gl-kb341557` (`-gl` glossary, `-stem` stemmed BM25, `-rr` reranker). Ako se vrijednosti promijene pod postojećim ID-om, aplikacija odbija start; rješenje je novi `PILOT_CONFIG_ID`. Ne sinhronizuj KB i ne deployaj usred faze pilota.
- **Reranker je isključen na B3** (`RERANKER=none` u Dockerfile-u i na Azure-u): na CPU-u traje ~2 min po pitanju. bge-m3 treba ~3 GB po workeru.
- **Izmjena `models.py`** traži novu Alembic migraciju. Dev i testovi koriste `create_all`, produkcija samo migracije. Lokalna Postgres greška "column … does not exist" znači `upgrade head`.
- **UI tekst:** bosanski u šablonima je izvor. Omotaj ga s `_()` i dodaj prevod u `i18n.EN` (`test_i18n.py` pada ako prevod fali). Stringovi za `chat.js` idu kroz JSON `#chat-strings` u `chat.html`. Odgovori chatbota, scenariji i primjeri pitanja se ne prevode. Izmjena teksta saglasnosti traži izmjenu i engleske verzije.
- **Bezbjednost:** rute koje mijenjaju stanje imaju `verify_csrf`. CSP ne dozvoljava inline JS. Odgovor modela uvijek ide kroz `markdown` filter.
- **Istraživački i lični podaci se ne miješaju.** Izvozi isključuju admin saobraćaj i studente koji su povukli saglasnost.
- **DRAFT sadržaj** (tekst saglasnosti, SUS formulacije, scenariji) ne ide u pravi pilot bez odobrenja.
- **Produkcija odbija start** ako je uključen dev login, `CONSENT_APPROVED=false`, `SESSION_SECRET` kraći od 32 znaka, nema Google klijenta ili `ADMIN_EMAILS`, ili `PUBLIC_BASE_URL` nije https.
- `deploy.sh` uključuje i necommitane izmjene (image se tada označi `-dirty`).
- Ne commitaju se: `.env`, `*.db`, `kb/` osim `manifest.json` i `sources.json`, `kb_backup_*`.
