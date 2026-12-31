# IBU RAG Chatbot — magistarski rad

**Tema:** Evaluacija uticaja AI chatbot asistenta zasnovanog na RAG arhitekturi na efikasnost korisničke podrške u web aplikacijama.
**Institucija:** Internacionalni Burch Univerzitet (IBU), Sarajevo.

Repozitorij sadrži RAG chatbot koji odgovara na studentska pitanja o pravilima studija, ispitima, stipendijama i kurikulumima isključivo na osnovu zvaničnih IBU dokumenata, s navedenim izvorima. Uz njega su eksperimenti i evaluacije za rad i IJCSMC članak, te web aplikacija u kojoj studenti testiraju chatbot u pilotu.

## Struktura

```
magistarski/
├── chatbot/          RAG engine, ingest, evaluacije, eksperimenti i rezultati za rad
├── webapp1/          pilot web aplikacija, aktivna verzija (produkcija na Azure-u)
├── webapp/           prva verzija pilot aplikacije (zamrznuta, ima bs/en prevod UI-a)
├── documentation/    prijedlog teze, šablon i verzije IJCSMC članka
├── dokumentacija/    dokumentacija projekta (bosanski)
├── .github/          GitHub Actions i pravila za naslov PR-a (RULES.md)
├── DEPLOY.md         kratko uputstvo za deploy webapp1 na Azure
├── komande.txt       komande za lokalno pokretanje i lista otvorenih zadataka
└── .dockerignore     isključuje indekse, backupe i .env iz Docker build konteksta
```

Svaki od foldera `chatbot/`, `webapp/` i `webapp1/` ima svoj `README.md` (detaljno) i `CLAUDE.md` (sažetak arhitekture, komandi i pravila).

## Komponente

### `chatbot/` — RAG engine i istraživanje

- **Pipeline:** ingest PDF-ova i HTML-a u ChromaDB (Naive i Parent-Document kolekcije) i BM25 → ispravka tipfelera → prepisivanje follow-up pitanja → hibridna pretraga (BM25 + vektori, RRF) → reranker → prag za odbijanje → odgovor s izvorima preko Groq ili Google Gemini modela.
- **Baza znanja:** 44 PDF pravilnika i kurikuluma + 123 HTML stranice kurikuluma.
- **Eksperimenti iz rada:** Naive vs Parent-Document, hibridni α, ispravka tipfelera, bs/en jezik, Groq vs Gemini, poređenje embedding modela (MiniLM, multilingual-e5, bge-m3).
- **Dva profila:** default je optimizovana verzija (bge-m3, strukturni chunking, RRF, reranker, prompt v2); `RAG_PROFILE=paper` vraća tačne postavke iz rada radi ponovljivosti.
- **Rezultat optimizacije (Naive RAG):** MRR na bosanskim pitanjima 0,308 → 0,877, na engleskim 0,000 → 0,674.
- Interfejsi: Gradio (`app.py`) i terminal (`cli.py`).

### `webapp1/` — pilot aplikacija (aktivna)

FastAPI + Jinja2 aplikacija na adresi https://ibu-rag-pilot.azurewebsites.net.
- Prijava Google nalogom `@stu.ibu.edu.ba`, saglasnost za istraživanje, chat s pamćenjem razgovora, klikabilni izvori (PDF se otvara na citiranoj stranici), ocjene odgovora, SUS upitnik, bodovi za učešće.
- Admin dio: lista i upravljanje studentima, metrike, greške, pravila bodovanja, pseudonimni izvoz istraživačkih podataka.
- Vlastiti KB u `webapp1/kb/`, sinhronizovan sa zvanične IBU stranice pravilnika (`tools/sync_ibu_docs.py`).
- Kod iz `chatbot/` importuje bez izmjena. Hit@5 na pilot evalu: 0,55 (v4, MiniLM) → 0,875 (v6, bge-m3 + rječnik studentskih izraza).

### `webapp/` — prva verzija pilot aplikacije

Ista namjena kao `webapp1/`, ali koristi indeks iz `chatbot/` i postavke iz rada (MiniLM). Zamrznuta je; jedino ona ima bs/en prevod interfejsa.

## Brzi start

Sve komande se pokreću iz `magistarski/`. Obje web aplikacije koriste virtualno okruženje iz `chatbot/venv`.

```bash
# 1. Okruženje i API ključevi
cd chatbot
python -m venv venv && source venv/bin/activate
pip install -r requirements.lock
cp .env.example .env                       # GROQ_API_KEY i/ili GEMINI_API_KEY
PYTHONHASHSEED=0 python ingest.py          # gradi indeks (~30 min na CPU)
python app.py                              # Gradio chatbot, http://127.0.0.1:7860
cd ..

# 2. Pilot web aplikacija (webapp1)
cp webapp1/.env.example webapp1/.env       # ADMIN_EMAILS, DEV_LOGIN_ENABLED=true
PYTHONHASHSEED=0 chatbot/venv/bin/uvicorn webapp1.main:app --port 8001 --reload --reload-dir webapp1

# 3. Testovi
PYTHONHASHSEED=0 chatbot/venv/bin/python -m pytest webapp1/tests -q
```

webapp1 koristi indeks iz `webapp1/kb/`. Ako ga nema, napravi ga s `chatbot/venv/bin/python webapp1/tools/sync_ibu_docs.py`. Bez Google OAuth klijenta prijava ide preko dev logina.

**`PYTHONHASHSEED=0` je obavezan** za ingest, evaluacije i aplikacije. Redoslijed rezultata hibridne pretrage kod jednakih skorova inače zavisi od hash seeda.

## Deploy

webapp1 radi na Azure App Service (plan B3) iz Docker image-a u Azure Container Registry. Reranker je u produkciji isključen jer je na CPU-u prespor.

```bash
./webapp1/deploy.sh <tag>                  # testovi, build, push i prebacivanje app-a
./webapp1/deploy.sh --rollback <tag>
```

Detalji: [`DEPLOY.md`](DEPLOY.md) i [`webapp1/DEPLOY_PLAN.md`](webapp1/DEPLOY_PLAN.md). Za self-hosted varijantu obje aplikacije imaju `docker-compose.yml` (web + PostgreSQL + Caddy s automatskim TLS-om).

## Pull requestovi i CI

Na svaki PR prema `main` GitHub Actions pokreće:

| Workflow | Šta radi |
|---|---|
| `tests.yml` | pytest za `webapp1` (Python 3.12, CPU torch) |
| `pr-title.yml` | provjerava naslov PR-a prema [`.github/RULES.md`](.github/RULES.md) |
| `request-review.yml` | automatski traži review od drugog autora (farisgigic ↔ farisymp) |

Format naslova PR-a:

```
<emoji> <tip>(<scope>): <naziv PR-a>
✨ feat(webapp1): admin lista studenata
🐛 fix(chatbot): prazan odgovor kod reranka
📝 docs(docs): uputstvo za deploy
```

Grana `main` je zaštićena: merge traži jedan approval i prolazne provjere `check-title` i `webapp1`, a approval se odbacuje kad se pusha novi commit.

## Šta se ne commita

API ključevi i `.env` fajlovi, svi vektorski indeksi (`chroma_db`, `kb_v*`, `kb/chroma_bgem3`, `*.pkl`), lokalne baze (`*.db`), logovi interakcija (`chatbot/logs/`, `thesis_data.csv`) i interni dokumenti (`chatbot/data/izuzeti_dokumenti/`).
