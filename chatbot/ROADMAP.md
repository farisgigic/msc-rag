# Putanja do završetka projekta

Stanje 2026-12-05: optimizacija pretrage i generisanja je završena i izmjerena na postojećem eval setu
(`results/optimization_log.md`, tabela u `README.md`). Ostale su četiri vrste posla: **evaluacijski
skup**, **poboljšanja pretrage** koja otkriva prošireni skup, **validacija generisanja** i **teza/objava**.

Redoslijed je bitan: bez proširenog i provjerenog eval seta svako daljnje poboljšanje se mjeri na
40 pitanja iz pravilnika, a kurikulumi (86 % baze) ostaju nemjereni.

Oznake: 🧑 = posao za tebe (ručna provjera, odluka), 🤖 = može uraditi Claude, ⏱ = procjena trajanja.

---

## Faza A — Evaluacijski skup (prvo)

### A1. Provjeri nacrt pitanja o kurikulumima 🧑 ⏱ 2–3 h
Fajl: `data/eval_questions_kurikulumi_DRAFT.json` (26 pitanja: 15 kurikulumi `K*`, 4 multi-hop `M*`,
3 izvorno engleska `E*`, 4 bez odgovora `KU*`). Generator: `scripts/build_curriculum_questions_draft.py`.

Za svako pitanje:
1. Otvori PDF na `source_page` (1-based) i potvrdi `expected_answer`.
2. Provjeri da su `answer_keyphrases` fraze koje tačan odgovor *mora* sadržavati (brojevi su najsigurniji).
3. Za `KU*` potvrdi da odgovor zaista nije nigdje u bazi (provjereno grep-om 2026-12-05, ali ne i čitanjem).
4. Ispravke unesi u generator (ne direktno u JSON), pa pokreni:
   ```bash
   venv/bin/python scripts/build_curriculum_questions_draft.py   # mora ispisati sve fraze kao pronađene
   ```
5. Kad je sve provjereno: preimenuj u `data/eval_questions_kurikulumi.json`, `_meta.status = "provjereno"`.

Na šta posebno obratiti pažnju:
- **K07 / M04** — "Bachelor Thesis 10 ECTS" postoji samo u HTML sažecima smjerova; u PDF-u Managementa
  tabele predmeta nisu čitljive (vjerovatno slike). Potvrdi brojku u PDF-u golim okom.
- **K12** — ključna fraza `design office` je engleska; bosanski odgovor je neće sadržati (vidi A4).
- **M03** — namjerno pitanje gdje se dva izvora *slažu*; dobro je imati i jedno gdje se *razlikuju*.

**Gotovo kada:** fajl bez `_DRAFT`, svih 26 pitanja ručno potvrđeno.

### A2. Ispravi oznake teških pitanja za punu bazu 🧑 ⏱ 30 min
`eval_questions_hard_unanswerable.json` je pravljen za bazu od 6 dokumenata. U punoj bazi:
- **H01** (TOEFL/IELTS za master) — ima odgovor, različit po programu (IT: TOEFL 450; GB: 180/64).
- **H12** (ECTS stručne prakse) — ima odgovor po programu (npr. Management 8 ECTS).
- **U08** (pušenje) — pravilnik propisuje zabranu; odgovor "zabranjeno je" je utemeljen.

Originalni fajl **ne mijenjati** (reprodukcija rada). Napravi `data/eval_questions_hard_unanswerable_fullkb.json`
u kojem su ova pitanja izbačena ili prebačena u `answerable: true` s ispravnim `relevant_files`.

**Gotovo kada:** novi fajl postoji, odluka za svako od 3 pitanja zapisana u `_meta`.

### A3. Proširi skup 🧑 (pisanje) + 🤖 (nacrt) ⏱ 2–4 h
Ciljni minimum da razlike od ~10 p.p. budu mjerljive:
| Tip | Sada | Cilj |
|---|---|---|
| Pravilnici (bs) | 40 | 40 |
| Kurikulumi | 15 (nacrt) | 30 |
| Multi-hop | 4 (nacrt) | 10 |
| Izvorno EN | 3 (nacrt) | 15 |
| Bez odgovora | 10 + 20 + 4 | ≥ 40, od toga ≥ 10 o kurikulumima |
| Follow-up u razgovoru | 0 | 10 (za E5, vidi B6) |

Claude može napraviti nacrt kao u A1 (traži: "napravi nacrt još N pitanja tipa X") — ti provjeravaš.

### A4. Ključne fraze za engleske odgovore 🤖 ⏱ 1 h
`auto_grade` traži bosanske fraze i u engleskim odgovorima, pa EN tačnost ispada ~0,2 iako su odgovori tačni.
Dodati polje `answer_keyphrases_en` u pitanja i u `eval_generation.py` koristiti ga za `variant=en`.

### A5. Jedan "puni" eval 🤖 ⏱ 30 min
`eval.py --suite full` koji odjednom vrti sve provjerene skupove i u logu prikazuje metrike po skupu.

---

## Faza B — Poboljšanja pretrage (svaka uz `eval.py --compare final --log`)

Mjerenje trenutnog sistema na nacrtu kurikuluma (`results/optimization/kurikulumi_draft_final.csv`):
bs MRR 0,71 · en MRR 0,93 · typo MRR 0,69 · odbijanje kurikulumskih pitanja bez odgovora 0/4.

### B1. Svijest o programu i ciklusu 🤖 ⏱ 3 h — najveći očekivani dobitak
Problem: ista tabela (npr. `IBU 502 Master's thesis … 30`) postoji u 11 kurikuluma, pa pretraga vrati
pogrešan program (K09 se ne pronađe ni u jednoj varijanti; K11 promašen za bs).
Prijedlog: detekcija programa (`Architecture`, `arhitektura`, `IT`, …) i ciklusa (`master`, `bachelor`,
`prvi/drugi ciklus`) u upitu → boost ili filter po metapodacima `program` / `cycle` (već postoje u kb_v2).
Prekidač: `PROGRAM_FILTER=off|boost|filter`.

### B2. Bosansko pitanje → engleski kurikulumi 🤖 ⏱ 2 h (+1 LLM poziv po pitanju)
bs pitanja na kurikulumima su znatno slabija od en (0,71 vs 0,93). Prijedlog (E4 iz plana): LLM prevod
upita na engleski i multi-query (original + prevod) kroz RRF. Prekidač `QUERY_TRANSLATE=off|on`.
Jeftinija alternativa bez LLM-a: rječnik bs→en za nazive predmeta/pojmova (ECTS, praksa → internship…).

### B3. Rekalibracija praga odbijanja 🤖 ⏱ 30 min
Prag 0,009 je kalibrisan samo na pravilnicima. Nakon A2/A3 ponoviti:
```bash
REFUSAL_MODE=none venv/bin/python eval.py --config cal_full --questions <svi provjereni skupovi>
venv/bin/python scripts/calibrate_refusal.py --config cal_full --max-false-refusal 0.05
```

### B4. Preostale greške u čišćenju PDF-a 🤖 ⏱ 2–3 h (+ re-ingest 30 min)
- Rastavljene riječi koje pravilo spajanja ne hvata: `Trajanj e`, `č etrdeset`, `prim ijetnim`, `an o verall`.
- Stranica sadržaja nije uklonjena u kurikulumu Managementa (str. 1).
- Pogrešna sekcija u zaglavlju: Član 55 (Repozitorij završnih radova) dobija sekciju "VI. Pripremna škola…".
- Tabele predmeta u nekim kurikulumima nisu čitljive PyPDF-om (Management) → probati pymupdf
  (pažnja: AGPL licenca) ili OCR samo za te stranice.

### B5. Latencija 🤖 ⏱ 2 h
Pretraga traje ~2,5 s (reranker na CPU). Opcije: manji višejezični reranker, reranking samo kad je razlika
top-2 RRF kandidata mala, ili zagrijavanje modela pri startu `app.py` (prvi upit sada čeka učitavanje).

### B6. Follow-up pitanja u razgovoru 🤖 ⏱ 2 h (E5)
`app.py` šalje samo zadnju poruku ("a za drugi ciklus?" ne radi). Prepisivanje u samostalno pitanje
uz zadnje 2–3 poruke, samo kad postoji historija. Mjeri se na follow-up pitanjima iz A3.

---

## Faza C — Validacija generisanja

### C1. Prompt v2 na Groq-u 🤖 ⏱ 1 h (LLM pozivi, dnevni limit)
App podrazumijevano koristi Groq, a v2 je mjeren samo s Gemini-jem:
```bash
RERANKER_DEVICE=cpu venv/bin/python eval_generation.py --config gen_v2_groq --model groq --log
```

### C2. Ljudska ocjena uzorka 🧑 ⏱ 2 h
Za tvrdnje u tezi auto_grade nije dovoljan. Ocijeni ~60 odgovora finalnog sistema po rubrici
`results/second_grader/RUBRIC.md` (tačno / djelimično / netačno / odbijeno + "da li su citati ispravni").
Claude može pripremiti slijepi sheet kao `scripts/thesis/second_grader.py make`.

### C3. API ključ 🧑 ⏱ 5 min
`langchain-google-genai` koristi `GOOGLE_API_KEY` kad su postavljena oba ključa. Odluči koji ključ se troši
i ukloni drugi iz `.env`.

---

## Faza D — Teza i reprodukcija

### D1. Zamrzni finalni indeks 🤖 ⏱ 15 min
Kao `kb_backup_paper_2026-11-10/`: kopija `kb_v2/` + `SHA256SUMS.txt` + README u
`kb_backup_final_<datum>/` (binarni dio van gita; arhivirati npr. na Zenodo/Drive).

### D2. Rezultati za rad 🧑 + 🤖 ⏱ po dogovoru
Tabela iz `README.md` / `optimization_log.md`; upareni testovi (bootstrap CI već u logu; McNemar/Wilcoxon
postoje u `scripts/thesis/analyze_multilingual.py`) — Claude može dodati skriptu koja ih računa za
`baseline_minilm` vs `final` po svakom skupu pitanja.

### D3. (Opcionalno) Reprodukcija koraka 1–3
`kb_full/` je obrisan. Ako međukoraci trebaju u radu:
```bash
mkdir -p kb_full/data && ln -s ../../data/pravilnici kb_full/data/pravilnici && ln -s ../../data/faq_html kb_full/data/faq_html
venv/bin/python scripts/thesis/run_multilingual_retrieval.py --model bgem3 --build --kb kb_full --html --out results/full_kb --fusion original
```

---

## Faza E — Objava na GitHub

### E1. Provjera prije pusha 🤖 ⏱ 15 min
```bash
git status --ignored                       # .env, _backup, indeksi, logs/ moraju biti ignorisani
git grep -nE 'gsk_|AIza|sk-[A-Za-z0-9]{20}' # ne smije ništa vratiti
du -sh .git
```
Odluči 🧑 da li PDF-ovi iz `data/pravilnici/` smiju biti javni (repo može biti privatan).

### E2. Zavisnosti 🤖 ⏱ 15 min
`requirements.txt` ima samo donje granice. Za reprodukciju dodati `requirements.lock` (`pip freeze`).

### E3. Push 🧑
Napravi prazan (privatni) repo na GitHub-u, pa:
```bash
git remote add origin <url> && git push -u origin main
```

---

## Preporučeni redoslijed (≈ 3–4 radna dana)

| Dan | Posao |
|---|---|
| 1 | A1, A2 (🧑) · A4, A5 (🤖) |
| 2 | A3 (🧑 + 🤖) · B3 rekalibracija |
| 3 | B1 → B2 (svaki s eval + commit) · C1 |
| 4 | C2 (🧑) · B4/B5 ako ostane vremena · D1, D2 · E1–E3 |

Pravilo za svaki korak iz Faze B: prekidač u `.env` (stari default ostaje dostupan), `eval.py --compare final --log`,
zaseban commit; ako pogorša metrike — vratiti i zapisati zašto u `optimization_log.md`.
