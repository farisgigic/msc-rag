# IBU Study Assistant — o aplikaciji

Kratak pregled web aplikacije za testiranje RAG chatbota sa studentima: od čega je napravljena, kako je složena i kako asistent pronalazi odgovore. Detaljna uputstva za pokretanje su u [`webapp/README.md`](../webapp/README.md), a razlozi za pojedine odluke u [`../IMPLEMENTATION_ROADMAP.md`](../IMPLEMENTATION_ROADMAP.md).

---

## 1. Ukratko

Studenti se prijave IBU Google računom (`@stu.ibu.edu.ba`), daju saglasnost i postavljaju pitanja asistentu. Asistent odgovara isključivo na osnovu zvaničnih IBU dokumenata: pravilnika, studentskog vodiča i kurikuluma odsjeka. Studenti ocjenjuju odgovore i za to dobijaju bodove. Administrator prati učešće, metrike i izvozi podatke za istraživanje.

Aplikacija (`webapp/`) **ne mijenja** postojeći RAG kod iz `chatbot/`. Uvozi `chatbot/rag_engine.py` kao biblioteku i oko njega dodaje prijavu, bazu podataka, korisničko sučelje i administraciju.

---

## 2. Tech stack

| Sloj | Tehnologija | Uloga |
|---|---|---|
| Jezik | **Python 3.12** | Sve, i web dio i RAG |
| Web framework | **FastAPI** (+ Starlette), server **Uvicorn** | Rute, API, zaštita ruta |
| Stranice | **Jinja2** šabloni + čisti **HTML/CSS/JavaScript** | Bez React-a i bez build koraka; IBU boje (`#003A6D`, `#937947`), fontovi Inter i Oswald |
| Prijava | **Google OpenID Connect** preko **Authlib** | Prijava studentskim Google računom; provjera domene na serveru |
| Baza podataka | **SQLAlchemy 2** + **Alembic** migracije; **SQLite** lokalno, **PostgreSQL** u produkciji | Korisnici, pitanja, ocjene, bodovi, audit log |
| Postavke | **pydantic-settings** (`webapp/.env`) | Model, RAG postavke, limiti, ključevi |
| RAG okvir | **LangChain** | Učitavanje dokumenata, dijeljenje teksta, poziv modela |
| Vektorska baza | **ChromaDB** (lokalno, na disku) | Semantička pretraga |
| Leksička pretraga | **BM25** (`rank_bm25`) | Pretraga po riječima |
| Embedding model | **all-MiniLM-L6-v2** (sentence-transformers, lokalno na CPU) | Pretvara tekst u vektore od 384 broja |
| Ispravka upita | **RapidFuzz** | Ispravlja greške u kucanju |
| Jezički model (LLM) | **Gemini 3.8 Flash** (Google, plaćeni API) | Piše odgovor iz pronađenih dijelova |
| Prikaz odgovora | **markdown-it** (HTML isključen) | Siguran prikaz odgovora modela |
| Testovi | **pytest** (67 testova) | Prijava, sigurnost, bodovi, izvoz, ponovljivost rezultata iz rada |
| Deploy | **Docker**, **docker-compose**, **Caddy** (automatski HTTPS) | Jedan kontejner + PostgreSQL + HTTPS |

---

## 3. Kako je aplikacija složena

```
webapp/
  main.py             pokretanje: sigurnosni headeri, učitavanje modela, priprema baze
  config.py           sve postavke (.env) + provjera da produkcija nije nesigurna
  auth.py, security.py   Google prijava, provjera domene, sesije, CSRF zaštita
  deps.py             "ko smije šta": prijavljen / dao saglasnost / admin
  routes_student.py   stranice za studente + /api/chat i /api/feedback
  routes_admin.py     administracija: studenti (CRUD), metrike, greške, bodovi, izvoz
  chat_service.py     most prema chatbot/rag_engine.py + "nesigurni odgovori"
  models.py, db.py    tabele u bazi; migrations/ = Alembic
  points.py           bodovi (append-only knjiga, bez duplih bodova)
  exports.py          izvoz: istraživački ZIP (pseudonimi) i spisak učesnika
  templates/, static/ HTML šabloni, CSS, chat.js, admin.js
  tools/curriculum_summaries.py   sažeci tabela predmeta iz kurikuluma
  tests/              67 automatskih testova
```

**Tok jednog pitanja kroz aplikaciju:**

1. Browser šalje pitanje na `POST /api/chat`, uz sigurnosni token (CSRF).
2. Server provjerava sljedeće:
   - da je korisnik prijavljen i da je dao saglasnost;
   - dužinu pitanja;
   - da ne pita prečesto;
   - dnevni limit pitanja i dnevni budžet tokena.
3. `chat_service` predaje pitanje RAG motoru (`RAGEngine.query`), koji vraća odgovor i sve metrike.
4. U bazu se upisuju pitanje, odgovor, pronađeni dokumenti, vremena, tokeni i da li je odgovor odbijen ili je procjena.
5. Studentu se vraća očišćen HTML odgovor s izvorima. Ispod odgovora se pojavljuje forma za ocjenu.

**Sigurnost:**
- Domena `@stu.ibu.edu.ba` se provjerava na serveru.
- Sesije su na serveru: u kolačiću je samo nasumičan token, a u bazi njegov hash.
- Svaka izmjena traži CSRF token.
- Admin stranice ne-adminima vraćaju „nije pronađeno“.
- Odgovori modela se prikazuju bez HTML-a (zaštita od XSS-a).
- Produkcija se ne pokreće bez odobrene saglasnosti, jake tajne za sesije i HTTPS-a.

---

## 4. Kako asistent radi (RAG)

RAG (*Retrieval-Augmented Generation*) znači: **prvo pronađi relevantne dijelove dokumenata, pa tek onda neka model napiše odgovor isključivo iz njih**. Model ne „zna“ IBU pravila napamet; zna samo ono što mu se pošalje uz pitanje.

### 4.1 Priprema baze znanja (jednom, `ingest.py`)

```
PDF pravilnici + kurikulumi (chatbot/data/pravilnici/, 44 PDF-a)
+ sažeci semestara (chatbot/data/faq_html/, 123 HTML-a)
        │  1. čitanje teksta stranicu po stranicu
        ▼
   dijeljenje na komade ("chunkove")
        │  2. svaki komad → vektor (MiniLM)      3. svaki komad → riječi za BM25
        ▼                                         ▼
   ChromaDB (vektori)                          BM25 indeks (pickle)
```

**Chunkovi** su komadi teksta na koje se dokumenti dijele, jer modelu ne možemo poslati cijele pravilnike. Podržane su dvije strategije iz rada:

| Strategija | Kako dijeli | Šta model dobija | Trenutno |
|---|---|---|---|
| **Naive RAG** | komadi od **800 znakova**, preklapanje **150** | tih 5 komada (~4.000 znakova) | **koristi se u pilotu**: 10.337 komada |
| Parent-Document | mali komadi od **400** znakova za pretragu, vezani za velike komade od **2000** | 5 velikih komada (~10.000 znakova) | izgrađena, ali isključena (`PILOT_RAG_TYPE`) |

Dijeli se „pametno“ (`RecursiveCharacterTextSplitter`): prvo po pasusima, pa po redovima, pa po rečenicama, i tek na kraju usred riječi. Preklapanje osigurava da rečenica na granici dva komada ne bude izgubljena.

**Sažeci kurikuluma.** Tabele predmeta („Semester I / CODE / COURSE NAME / ECTS“) pretraga teško pronalazi. Zato `tools/curriculum_summaries.py` svaku tabelu prepisuje u kratak tekst (< 800 znakova, tačno jedan komad) s ključnim riječima na engleskom i bosanskom („first semester / prvi semestar“). Ništa se ne dodaje što nije u tabeli, a semestri čija tabela nije pouzdano pročitana se preskaču.

### 4.2 Šta se dešava kad student postavi pitanje

```
"Koliko bodova treba za prolaz predmeta?"
   │
   ├─ 1. Ispravka kucanja (RapidFuzz)      "sluzba" → "služba"
   │
   ├─ 2. Hibridna pretraga ─┬─ vektorska (ChromaDB, MiniLM): 20 najsličnijih po značenju
   │                        └─ BM25: svi komadi bodovani po zajedničkim riječima
   │        skor = 0,5 · vektorski + 0,5 · BM25   → odbaci < 0,3 → uzmi 5 najboljih
   │
   ├─ 3. Prompt = pravila ("odgovaraj SAMO iz konteksta…") + 5 komada + pitanje
   │
   ├─ 4. Gemini 3.8 Flash piše odgovor (temperature 0,2, najviše 1.024 tokena, timeout 90 s)
   │
   ├─ 5. Ako nema odgovora u kontekstu → fiksno odbijanje ("Nažalost, nemam tu informaciju…")
   │      └─ ako su pronađeni srodni dijelovi → drugi poziv: označena PROCJENA (⚠️) samo iz tih dijelova
   │
   └─ 6. Odgovor + izvori (dokument, stranica) → student; sve metrike → baza
```

**Korak 1. Ispravka kucanja.** Riječi koje ne postoje u vokabularu dokumenata zamjenjuju se najsličnijom riječju iz dokumenata:
- prvo po sličnosti slova (Levenshtein, prag 82%);
- zatim po istim slovima u drugom redoslijedu (prag 85%).

Ovo pomaže kod pitanja bez dijakritika, ali ponekad pokvari ispravnu riječ („parking“ → „marking“). Svaka korekcija se bilježi.

**Korak 2. Hibridna pretraga.** Ovo je srce sistema. Kombinuju se dva načina traženja:
- **Vektorska pretraga** (značenje): pitanje se pretvori u vektor istim MiniLM modelom, a ChromaDB vrati 20 komada čiji su vektori najbliži. Hvata parafraze („koliko puta smijem izostati“ ↔ „dozvoljeni broj izostanaka“), ali MiniLM je treniran uglavnom na engleskom.
- **BM25** (riječi): boduje komade po tome koliko dijele *iste riječi* s pitanjem, uz veću težinu za rijetke riječi. Odličan je za tačne pojmove („ECTS“, „Erasmus“, „popravni“). Riječi dijeli samo po razmacima, bez svođenja na osnovni oblik („ispit“ ≠ „ispita“).
- Skorovi se svedu na raspon 0–1 i spoje: **`skor = α · vektorski + (1 − α) · BM25`**, gdje je α = 0,5. Komadi ispod 0,3 se odbacuju, a **5 najboljih** ide modelu.

U radu je pokazano da sama vektorska pretraga (α = 1) radi najgore na bosanskim dokumentima, a da je kombinacija s BM25 ključna.

**Korak 3. Prompt.** Model dobija sistemska pravila: odgovaraj isključivo iz priloženog konteksta, ne izmišljaj datume, iznose i kontakte, odgovaraj na jeziku pitanja, a ako odgovora nema, uputi studenta na Studentsku službu. Uz pravila dobija 5 pronađenih komada (s nazivom dokumenta) i pitanje.

**Korak 4. Odgovor.** Gemini piše kratak odgovor. Broj tokena i vrijeme mjeri sam Google API.

**Korak 5. Odbijanje i procjena.** Ako model odbije, a pretraga je ipak našla nešto, aplikacija pravi drugi poziv s posebnim uputstvom:
- napravi *procjenu* samo iz tih dijelova, navedi izvor i objasni zašto nije sigurno;
- ne izmišljaj nove brojeve;
- ako nema ništa povezano, vrati oznaku `NEMA_POVEZANIH_INFORMACIJA`, i tada odbijanje ostaje.

Student procjenu vidi s upozorenjem „⚠️ Nesiguran odgovor (procjena)“.

**Korak 6. Bilježenje.** Bilježe se pitanje, ispravljeno pitanje, pronađeni komadi (redoslijed, dokument, stranica, skor), vrijeme pretrage i generisanja, tokeni, odbijanje ili procjena, greške, i naziv konfiguracije (npr. `naive-a050-gemini-fc-unc-kb33a066`). Naziv se automatski mijenja kad se promijene postavke ili dokumenti, pa se podaci različitih verzija nikad ne miješaju.

### 4.3 Zašto asistent ponekad kaže „nemam tu informaciju“

- **Informacije zaista nema u dokumentima** (parking, menza, cijena školarine po programu). Ovo je ispravno ponašanje.
- **Pretraga nije pronašla pravi komad.** Ovo je glavni nalaz rada: pretraga, a ne model, je usko grlo. Na 40 testnih pitanja pravi komad je među 5 pronađenih u otprilike polovini slučajeva. Kad ga model dobije, odgovor je gotovo uvijek tačan.
- **Jezik.** Pravilnici su na bosanskom, kurikulumi na engleskom. Pretraga između jezika ne radi dobro, pa o pravilima treba pitati na bosanskom, a o predmetima na engleskom.
- **Slični dokumenti.** Pravila za tri ciklusa i kurikulumi različitih odsjeka imaju vrlo sličan tekst, pa pretraga ponekad vrati pravilo iz pogrešnog ciklusa ili odsjeka.

Mogući koraci za poboljšanje, opisani u radu:
- višejezični embedding model (npr. BGE-M3);
- filtriranje po ciklusu ili odsjeku;
- re-ranking pronađenih komada.

---

## 5. Kad mijenjate dokumente

```bash
chatbot/venv/bin/python webapp/tools/curriculum_summaries.py        # samo ako ste mijenjali kurikulume
cd chatbot && PYTHONHASHSEED=0 venv/bin/python ingest.py            # ponovo izgradi bazu znanja
cd .. && PYTHONHASHSEED=0 chatbot/venv/bin/uvicorn webapp.main:app  # restart servera
```

Baza znanja korištena za rad sačuvana je u `chatbot/kb_backup_paper_2026-11-10/`.
