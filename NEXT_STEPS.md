# Preostali koraci (stanje 2026-12-05, prekinuto na zahtjev)

Ovaj fajl je kontrolna lista da se nijedan korak ne izgubi. Širi kontekst i obrazloženja su u
`ROADMAP.md` (faze A–E) i `results/optimization_log.md` (izmjereni koraci 0–8 + final).
Kad je korak gotov: označi `[x]`, upiši rezultat u `results/optimization_log.md`, zaseban commit.

## Šta je već urađeno (ne ponavljati)

- [x] Faze 0–1, koraci 0–8 optimizacije, finalni eval (`final`), README i tabela baseline vs. finalno
- [x] A2 prijedlog izmjena oznaka za punu bazu → `data/eval_overrides_fullkb.json` (čeka tvoju odluku)
- [x] A4 engleske ključne fraze → `data/answer_keyphrases_en.json` (+ auto_grade ih koristi za EN)
- [x] A5 `eval.py --suite paper|full` (`eval_sets.py`)
- [x] A3 nacrti pitanja: `data/eval_questions_kurikulumi_DRAFT.json` (26) i `data/eval_questions_v2_DRAFT.json` (53)
- [x] Kod za B1 (`PROGRAM_FILTER`), B2 (`QUERY_TRANSLATE`), B6 (`QUERY_REWRITE` + historija u `app.py`),
      B5 (zagrijavanje modela u `app.py`, `RERANK_MAX_LENGTH`) — sve **isključeno** dok se ne izmjeri
- [x] B4 kod: bolje čišćenje PDF-a (sekcije sa zagradama, spajanje riječi preko bigrama, TOC bez tabela);
      ingest s kešom embeddinga (`EMBED_CACHE_FROM`) — **indeks kb_v3 još NIJE izgrađen**
- [x] D2 `scripts/compare_configs.py` + `results/tables/OPT_baseline_vs_final.csv`
- [x] E1 provjera tajni (radno stablo i cijela git historija čisti), E2 `requirements.lock`
- [x] C2 alat `scripts/make_grading_sheet.py` (sheet još nije napravljen — treba finalni gen run)

## 1. Automatski dio (Claude ili ti, ~2 h, stabilna konekcija za korake s Groq-om)

- [ ] **Pokreni lanac** (ingest kb_v3 + 7 eval runova; nastavlja gdje je stao, preskače urađeno):
  ```bash
  caffeinate -i scripts/run_pending_evals.sh 2>&1 | tee results/run_logs/pending_evals.log
  ```
  Runovi: `step9_kbv3` (B4, skup iz rada), `final_full` + `step9_kbv3_full` (referenca na full suite),
  `step10_boost_full` / `step10_filter_full` (B1), `step11_translate_full` (B2), `step11_rewrite_full` (B6).
- [ ] **Odluke na osnovu rezultata** (pravilo: usvoji samo ako ne pogoršava, CI u logu):
  - B4: usvojiti kb_v3 ako `step9_kbv3` ≥ `final` → prebaciti `.env` na `./kb_v3/chroma`, `./kb_v3/store`
  - B1: `PROGRAM_FILTER=boost` ili `filter` (očekivano pomaže kurikulumima, K09/K11) → default u `rag_engine.py`
  - B2: `QUERY_TRANSLATE=on` samo ako bs na kurikulumima raste, a pravilnici ne padaju; cijena +1 LLM poziv (~0,5–1 s)
  - B6: `QUERY_REWRITE=on` ako follow-up pitanja (`F01–F10`) rastu; utiče samo kad postoji historija
  - zabilježiti sve u `results/optimization_log.md` (koristi `eval.py ... --log` ili ručno kao za korake 2–8), commit po koraku
- [ ] **B3 rekalibracija praga odbijanja** na full suiteu (nakon B1/B2 odluka):
  ```bash
  venv/bin/python eval.py --config cal_full --suite full --rag-types naive --variants bs en --set REFUSAL_MODE=none <usvojene --set opcije>
  venv/bin/python scripts/calibrate_refusal.py --config cal_full --max-false-refusal 0.05
  ```
  Novi prag → `REFUSAL_THRESHOLD` default u `rag_engine.py` + `.env.example`.
- [ ] **B5 latencija**: izmjeriti `--set RERANK_MAX_LENGTH=256` (naive, paper suite) vs. 512 — usvojiti ako kvalitet ne pada.
- [ ] **Finalni retrieval eval** nove konfiguracije: `eval.py --config final_v2 --compare final --log` i `--suite full`;
      `scripts/compare_configs.py baseline_minilm final_v2 --out results/tables/OPT_baseline_vs_final_v2.csv`
- [ ] **C1 generisanje na Groq-u** (default model aplikacije; Groq ima dnevni limit — skripta nastavlja sutra):
  ```bash
  RERANKER_DEVICE=cpu venv/bin/python eval_generation.py --config gen_final_groq --model groq --suite full --log
  ```
- [ ] **C2 slijepi sheet** za ljudsku ocjenu: `venv/bin/python scripts/make_grading_sheet.py gen_final_groq --n 60`
- [ ] **D1 zamrzni finalni indeks**: kopija usvojenog `kb_v*/` u `kb_backup_final_<datum>/` + `SHA256SUMS.txt` + README
      (binarni dio van gita, kao `kb_backup_paper_2026-11-10/`)
- [ ] Ažurirati `README.md` (tabela rezultata, prekidači) i `.env.example` sa usvojenim defaultima
- [ ] Obrisati `kb_v2/` tek kad je novi indeks usvojen i zamrznut

## 2. Tvoj dio (ne može se automatizovati)

- [ ] **A1** ručno provjeriti 26 pitanja u `eval_questions_kurikulumi_DRAFT.json` (PDF + `source_page`);
      ispravke u `scripts/build_curriculum_questions_draft.py`, pa preimenovati bez `_DRAFT`
- [ ] **A3** ručno provjeriti 53 pitanja u `eval_questions_v2_DRAFT.json` (generator `scripts/build_eval_v2_draft.py`).
      Posebno: KU06 (dvojna diploma), KU09 (cijena priznavanja), K19/M08 (EEE praksa: 6 vs 5 ECTS u PDF-u),
      M09 (IT master tabela samo u HTML-u), E13 (rok "30 dana"), E08 (dva dijela teksta);
      neusklađenosti u PDF-ovima: DEN 401 (6 vs 10 ECTS), ARCH 298 (3 vs 5 ECTS), FESS 0054 / FESS 1046
- [ ] **A2** odluka o oznakama H01, H12, U08 (`data/eval_overrides_fullkb.json`, `_meta.decisions`)
- [ ] Provjeriti `data/answer_keyphrases_en.json` (nacrt engleskih ključnih fraza)
- [ ] **C2** ocijeniti sheet iz `results/grading/` po `results/second_grader/RUBRIC.md`, pa:
      `venv/bin/python scripts/make_grading_sheet.py gen_final_groq --score results/grading/gen_final_groq_sheet.csv`
- [ ] **C3** odluka o API ključu: `langchain-google-genai` koristi `GOOGLE_API_KEY` kad su postavljena oba
- [ ] **E1** odluka smiju li PDF-ovi iz `data/pravilnici/` biti javni (inače privatni repo)
- [ ] **E3** napraviti repo na GitHub-u i `git remote add origin <url> && git push -u origin main`

## Napomene za nastavak

- MPS (Apple GPU) na ovom Mac-u (16 GB) ostaje bez memorije za BGE-M3 i reranker → sve na CPU.
- Mac ne smije zaspati tokom dugih runova (`caffeinate -i`); sleep iskrivljuje latenciju (vidi napomenu uz `final`).
- `RAG_PROFILE=paper` mora i dalje davati rezultate identične `baseline_minilm` — provjeriti nakon svake veće izmjene:
  `RAG_PROFILE=paper venv/bin/python eval.py --config paper_check --set EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2 --set CHROMA_PATH=./chroma_db --set PARENT_STORE_PATH=./parent_docs_store`
