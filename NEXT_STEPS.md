# Preostali koraci (stanje 2026-12-06)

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

## 1. Automatski dio

Urađeno 2026-12-05/06 (necommitano — korisnik je tražio bez commita; pregledaj `git status` / `git diff`):
- [x] Re-ingest kb_v3 (`PDF_CLEANUP=v2`) — **odbijen** (en značajno lošije); ostaje kb_v2, v2 čišćenje iza prekidača
- [x] B1 `PROGRAM_FILTER` boost/filter — **odbijeno** (boost lošije, filter neutralno)
- [x] B2 `QUERY_TRANSLATE` — **odbijeno** (+0,004 n.s., +0,75 s latencije)
- [x] B6 `QUERY_REWRITE` — **usvojeno** (follow-up bs Hit@1 0,2 → 0,8) + ispravka iz provjere aplikacije (samo follow-up pitanja)
- [x] B3 prag odbijanja rekalibrisan na full suiteu → **0,016** (bilo 0,009)
- [x] B5 `RERANK_MAX_LENGTH=256` — **odbijeno** (typo MRR −0,05); zagrijavanje modela u app.py usvojeno
- [x] Finalni eval `final_v2` (skup iz rada) i `final_v2_full` (prošireni skup) — u `optimization_log.md`
- [x] Provjera aplikacije kraj-do-kraja + 4 ispravke (vidi log); `RAG_PROFILE=paper` ponovo identičan baselineu

Preostalo:
- [ ] **Commit** svih necommitanih izmjena (ti odlučuješ kada; prijedlog poruke: "B1–B6 mjerenja, prag 0,016, QUERY_REWRITE, ispravke iz provjere aplikacije")
- [x] Ugasiti stari `app.py` proces koji drži port 7860 od 2026-12-03 (ugašen 2026-12-06 na zahtjev):
  `lsof -t -iTCP:7860 -sTCP:LISTEN | xargs kill`
- [ ] **C1 generisanje na Groq-u** — nastavak (14/298 urađeno; preskače urađeno; Groq limit po minuti → ~1,5 h):
  ```bash
  caffeinate -i env RERANKER_DEVICE=cpu venv/bin/python eval_generation.py --config gen_final_groq --model groq --suite full --delay 3 --log
  ```
  Napomena: prvih 14 odgovora je generisano prije ispravki jezika/citata — za čist rezultat obrisati
  `results/optimization/gen_final_groq.csv` i pokrenuti od početka.
- [ ] **C2 slijepi sheet**: `venv/bin/python scripts/make_grading_sheet.py gen_final_groq --n 60`
- [ ] Nakon tvoje provjere nacrta pitanja (A1/A3): ponoviti `final_v2_full` i kalibraciju praga (B3)
- [ ] **D1** zamrznuti kb_v2: kopija u `kb_backup_final_<datum>/` + `SHA256SUMS.txt` + README (binarni dio van gita)
- [ ] Obrisati `kb_v3/` (odbijen, ~550 MB) kad više ne treba za poređenje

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
