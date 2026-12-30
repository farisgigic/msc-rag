# Deploy webapp1 na Azure — kratko uputstvo

Aplikacija: **https://ibu-rag-pilot.azurewebsites.net**

| Azure resurs | Naziv |
|---|---|
| Resource group | `ibu-pilot` |
| Web app | `ibu-rag-pilot` |
| App Service plan | `ibu-rag-pilot-plan` (B3) |
| Container registry | `ibupilotacr` (image `ibu-rag-pilot:<tag>`) |

Sve komande se pokreću iz foldera `magistarski/`.

**Trenutno stanje na Azure-u (od 30.12.2026):** v6, `RERANKER=none`, `OMP_NUM_THREADS=4`,
`PILOT_CONFIG_ID=naive-a050-gemini-fcc-unc12-stem-bgem3-gl-kb341557` (ručno postavljen; od sljedećeg deploya može nazad na `auto`).
Reranker je isključen jer na B3 procesoru traje ~2 min po pitanju (504 greške, start duži od 10 min).
Bez njega: pretraga ~1 s, Hit@5 0.86 (sa rerankerom 0.89, stari v4 0.55).
Od v6: reranker je isključen i u image-u (`RERANKER=none` u Dockerfile-u), a pretraga koristi rječnik
studentskih izraza (`webapp1/query_glossary.py`, npr. „midterm“ → „parcijalni ispit“): Hit@5 0.875.

---

## 1. Prije prvog deploya (jednom)

```bash
open -a Docker          # Docker Desktop mora raditi
az login                # prijava na Azure (otvara preglednik)
```

Provjeri da postoji baza znanja (nije u gitu):

```bash
ls webapp1/kb/chroma_bgem3 webapp1/kb/store_bgem3/index_meta.json
```

Ako ne postoji, napravi je (≈5–30 min):

```bash
PYTHONHASHSEED=0 chatbot/venv/bin/python webapp1/tools/sync_ibu_docs.py --force-ingest
```

---

## 2. Deploy nove verzije

Svaka verzija dobija **novi tag** (v5, v6, v7 …). Stari tagovi ostaju u registryju za povratak.

```bash
./webapp1/deploy.sh v6
```

Skripta sama radi sve korake (ukupno ≈25–35 min):

1. provjere (Docker, Azure login, baza znanja, da tag već ne postoji)
2. testove (`pytest webapp1/tests`)
3. build image-a za linux/amd64 i push u `ibupilotacr`
4. prebacivanje web appa na novi image i restart
5. čekanje dok `/healthz` ne javi `"ok":true` (start traje 3–6 min — učitavaju se modeli)

Ako si siguran da testovi prolaze: `./webapp1/deploy.sh v6 --skip-tests`

Napomena: ako postoje necommitane izmjene, ulaze u image (revizija se označi kao `-dirty`).
Bolje je prvo napraviti commit.

---

## 3. Provjera nakon deploya

```bash
curl -s https://ibu-rag-pilot.azurewebsites.net/healthz
```

Treba vratiti `"ok":true` i `"chat":true`. Ako je `"chat":false`, aplikacija radi, ali RAG nije učitan — pogledaj logove.

U pregledniku (admin nalog) postavi par pitanja, npr.:
- `Koliko ima pauze izmedju predavanja?`
- `Koji su predmeti u prvom semestru IT-a na prvom ciklusu?`
- pa u istom razgovoru: `A na drugom ciklusu?`

---

## 4. Povratak na prethodnu verziju (rollback)

```bash
az acr repository show-tags -n ibupilotacr --repository ibu-rag-pilot -o tsv   # koji tagovi postoje
./webapp1/deploy.sh --rollback v4                                               # vrati se na v4
```

Rollback ne radi build — samo prebaci aplikaciju na image koji već postoji (≈5 min).
Napomena: v4 (stari MiniLM pipeline) radi i na B1, v5+ treba B3.

---

## 5. Logovi i stanje

```bash
az webapp log tail -g ibu-pilot -n ibu-rag-pilot                           # logovi uživo (Ctrl+C za izlaz)
az webapp config show -g ibu-pilot -n ibu-rag-pilot --query linuxFxVersion -o tsv   # koji image trenutno radi
az webapp restart -g ibu-pilot -n ibu-rag-pilot                            # restart bez novog deploya
```

U logu, red `Pilot configuration: …` pokazuje aktivnu konfiguraciju (npr. `…-bgem3-rr-kb341557`).

---

## 6. Postavke aplikacije (bez novog builda)

Postavke se mijenjaju kao *app settings*; nakon promjene Azure sam restartuje aplikaciju.

```bash
# pregled
az webapp config appsettings list -g ibu-pilot -n ibu-rag-pilot --query "[].name" -o tsv

# promjena, npr. dnevni limit pitanja
az webapp config appsettings set -g ibu-pilot -n ibu-rag-pilot --settings MAX_QUESTIONS_PER_DAY=80
```

Korisne postavke: `PILOT_MODEL` (gemini/groq), `PILOT_UNCERTAIN_ANSWERS`, `MAX_QUESTIONS_PER_DAY`,
`DAILY_TOKEN_BUDGET`, `SCENARIOS_ENABLED`, `RERANKER=none` (bez rerankera, manje RAM-a).
API ključ: `GEMINI_API_KEY`.

---

## 7. Veličina plana i troškovi

```bash
az appservice plan show -g ibu-pilot -n ibu-rag-pilot-plan --query sku.name -o tsv   # trenutni plan
az appservice plan update -g ibu-pilot -n ibu-rag-pilot-plan --sku B3               # podigni
az appservice plan update -g ibu-pilot -n ibu-rag-pilot-plan --sku B1               # spusti (samo za v4)
```

- Subskripcija je **Free Trial** sa uključenim *spending limit*: troši se trial kredit, kartica se **ne tereti**.
- Trial traje 30 dana (ističe ≈24. januara 2027). Kad istekne ili se kredit potroši, Azure **ugasi** aplikaciju — ne naplaćuje.
- Okvirno: B3 ≈ $50/mj, B1 ≈ $13/mj, registry ≈ $5/mj.
- Stanje kredita i dana: portal.azure.com → Subscriptions → Azure subscription 1 → Overview.

---

## 8. Kad se promijene dokumenti (nova baza znanja)

```bash
chatbot/venv/bin/python webapp1/tools/curriculum_summaries.py                       # ako su mijenjani kurikulumi
PYTHONHASHSEED=0 chatbot/venv/bin/python webapp1/tools/sync_ibu_docs.py --force-ingest
./webapp1/deploy.sh v7
```

Nova baza dobija novi `config_id` (`…-kb<hash>`), pa se podaci stare i nove baze ne miješaju.
Ne mijenjaj bazu usred faze pilota.

---

## Česti problemi

| Problem | Rješenje |
|---|---|
| `Docker is not running` | `open -a Docker`, sačekaj da se pokrene |
| `not logged in to Azure` | `az login` |
| `tag v6 already exists` | izaberi novi tag (v7 …) |
| `no healthy response after ~10 min` | `az webapp log tail -g ibu-pilot -n ibu-rag-pilot`; česti uzroci: premalen plan (B1 za v5+), pogrešan API ključ |
| `"chat":false` | RAG se nije učitao — u logu traži `RAG engine failed to load` |
| Log: `Configuration '…' already exists with different values` (aplikacija se ugasi) | promijenjena je postavka koja nije u nazivu konfiguracije. Postavi novi naziv: `az webapp config appsettings set -g ibu-pilot -n ibu-rag-pilot --settings PILOT_CONFIG_ID=<novi-naziv>`, pa `az webapp start -g ibu-pilot -n ibu-rag-pilot` |
| Lokalno: `column … does not exist` | `chatbot/venv/bin/alembic -c webapp1/alembic.ini upgrade head` (na Azure-u se migracije pokreću same) |

Detaljniji plan za v5 (šta se mijenja, rezultati evaluacije): `webapp1/DEPLOY_PLAN.md`.
