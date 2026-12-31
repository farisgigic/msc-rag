# chatbot/ — RAG chatbot i eksperimenti za rad

RAG chatbot za studentsku podršku IBU-a. Odgovara samo na osnovu zvaničnih dokumenata (44 PDF pravilnika i kurikuluma u `data/pravilnici/` + 123 HTML stranice kurikuluma u `data/faq_html/`), s numerisanim izvorima. Ovdje su i svi eksperimenti, evaluacije, tabele i grafici za magistarski rad i IJCSMC članak.

Stack: LangChain, ChromaDB, HuggingFace embeddingi (bge-m3), `rank_bm25`, cross-encoder reranker, Groq i Google Gemini, Gradio.

## Komande (iz `chatbot/`, sa `venv`)

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.lock            # tačne verzije (requirements.txt ima samo donje granice)
cp .env.example .env                        # GROQ_API_KEY i/ili GEMINI_API_KEY
PYTHONHASHSEED=0 python ingest.py           # ~30 min na CPU s bge-m3; piše u CHROMA_PATH / PARENT_STORE_PATH
python app.py                               # Gradio, http://127.0.0.1:7860
python cli.py [--user-group control]
python eval.py --config X --compare final --log      # samo retrieval, bez LLM-a
python eval_generation.py --config X --model gemini --log   # s LLM pozivima
python validate_questions.py
```

- Retrieval evaluacije i eksperimenti A–C ne trebaju API ključ. Generisanje (eksperiment D, `eval_generation.py`, app) treba Groq ili Gemini ključ.
- Ako su postavljeni i `GOOGLE_API_KEY` i `GEMINI_API_KEY`, `langchain-google-genai` koristi `GOOGLE_API_KEY`.
- Na Macu sa 16 GB MPS ostane bez memorije: `EMBEDDING_DEVICE=cpu RERANKER_DEVICE=cpu`.
- Duga pokretanja ide uz `caffeinate -i`, inače spavanje Maca iskrivi latenciju.
- Pytest testova u ovom folderu nema. Provjere su `validate_questions.py`, paper regresija (ispod) i testovi u `../webapp` i `../webapp1`.

**Paper regresija** (pokreni nakon svake veće izmjene; rezultat mora biti jednak `baseline_minilm`):
```bash
RAG_PROFILE=paper venv/bin/python eval.py --config paper_check --set EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2 --set CHROMA_PATH=./chroma_db --set PARENT_STORE_PATH=./parent_docs_store
```

## Arhitektura

1. **Ingest** (`ingest.py`, `chunking.py`, `embeddings.py`): dvije Chroma kolekcije, `ibu_naive` (800 znakova) i `ibu_child` (400, s parent chunkovima od 2000). BM25 pickle fajlovi, `parents.json` i `index_meta.json` idu u `PARENT_STORE_PATH`. `CHUNKING=structural` (default) dijeli pravilnike po članovima i dodaje header `[doc › sekcija › Član N]`; `fixed` je verzija iz rada.
2. **Upit** (`rag_engine.py`, klasa `RAGEngine`): detekcija jezika → ispravka tipfelera (`query_processor.py`) → prepisivanje follow-up pitanja (`QUERY_REWRITE`) → BM25 + vektorska pretraga spojena RRF-om ili ponderisano α → reranker → prag za odbijanje → kontekst s izvorima [1]..[5] → Groq/Gemini → `RAGResult`.
3. **Naive vs Parent-Document** (`rag_type`): parent mode traži child chunkove i vraća njihove parente.

| Fajl | Uloga |
|---|---|
| `rag_engine.py` | jezgro: pretraga, reranker, parent docs, odbijanje, promptovi (`SYSTEM_PROMPT` v1, `SYSTEM_PROMPT_V2`), LLM poziv |
| `query_processor.py` | fuzzy ispravka tipfelera prema rječniku iz Chrome |
| `text_utils.py` | BM25 tokenizeri (bs stemmer), jezik, scope, follow-up detekcija |
| `settings.py` | `setting(name, default, paper)`: s `RAG_PROFILE=paper` vraća vrijednost iz rada |
| `embeddings.py` | registar embedding modela, `index_meta.json`, provjera da model odgovara indeksu |
| `tokenizer.py` | procjena tokena kad API ne vrati usage |
| `app.py`, `cli.py` | Gradio UI s istraživačkim panelom; terminalski chat |
| `logger.py`, `thesis_logger.py` | JSONL logovi (`logs/`) i CSV za rad (`thesis_data.csv`) |
| `eval.py`, `eval_generation.py`, `eval_sets.py` | retrieval eval (Hit@k, MRR, nDCG, odbijanje), eval odgovora, skupovi pitanja `paper` i `full` |
| `run_experiments.py` | eksperimenti iz rada A–D; sam postavlja `RAG_PROFILE=paper` |
| `scripts/` | kalibracija praga, poređenje konfiguracija, grading sheet, nacrti eval pitanja |
| `scripts/thesis/` | tabele i grafici za rad (eksperimenti A–I), `auto_grade.py` |
| `data/` | izvorni dokumenti i eval pitanja (`eval_questions.json`: 50 pitanja; `*_DRAFT.json` još nisu ručno provjereni) |
| `results/` | CSV rezultati, `optimization_log.md`, `tables/`, `figures/`, `optimization/` |

Sve postavke pretrage su env prekidači u `rag_engine.py` (preko `settings.setting()`); spisak je u `.env.example`. Default je trenutna optimizovana verzija (bge-m3, structural, stemmed BM25, RRF, reranker, prompt v2), a `RAG_PROFILE=paper` vraća sve na postavke iz rada. Embedding model i putanje indeksa profil nikad ne mijenja.

**Indeksi** (svi su u `.gitignore`):
- `kb_v2/` je trenutni indeks (bge-m3); lokalni `.env` pokazuje na njega.
- `chroma_db/` i `parent_docs_store/` su stari MiniLM indeks (code default).
- `kb6/` sadrži indekse po modelu za eksperiment E.
- `kb_v3/` je odbijen i predviđen za brisanje.
- `kb_backup_paper_2026-11-10/` su tačni indeksi iz rada. **Ne mijenjati.**

## Pravila i zamke

- **`../webapp` i `../webapp1` importuju ovaj kod bez izmjena** (`rag_engine`, `query_processor`, `tokenizer`, `embeddings`, `settings`, `text_utils`). webapp1 još patchuje `query_processor.CORRECTION_MODE`, `rag_engine.BM25_TOKENIZER` i `rag_engine.QUERY_TRANSLATE`. Testovi u webappovima porede izvorni kod `doc_key`, `is_relevant` i `REFUSAL_RE`. Prije izmjene ponašanja, imena na nivou modula ili tih funkcija, provjeri oba webappa i pokreni njihove testove.
- **`PYTHONHASHSEED=0`** za ingest i eval. Ponderisana fuzija kod jednakih skorova slaže po redoslijedu seta, koji zavisi od hash seeda (RRF je deterministički).
- `rag_engine` čita `CHROMA_PATH` i ostale postavke pri importu, pa env varijable moraju biti postavljene prije importa.
- Ako `EMBEDDING_MODEL` ne odgovara modelu iz `index_meta.json`, `RAGEngine` baca grešku.
- **Ponovljivost rada:** `RAG_PROFILE=paper` mora i dalje davati iste brojke kao `baseline_minilm`. Ne mijenjaj `kb_backup_paper_*`, originalne `data/eval_questions*.json` ni `results/retrieval_runs.csv`.
- **Nova optimizacija** ide kao novi `.env` prekidač, uz zadržan stari default. Zatim `eval.py --compare final --log`, poseban commit, a odbijene izmjene se bilježe u `results/optimization_log.md`.
- `data/faq_ibu.json` se ne indeksira bez `--include-faq` (neprovjeren je i djelimično protivrječi pravilnicima).
- Ne commitaju se: `.env`, svi indeksi (`kb_*`, `chroma_db`, `*.pkl`), `logs/`, `thesis_data.csv` (privatnost), `data/izuzeti_dokumenti/`.
- Otvoreni zadaci su u `NEXT_STEPS.md` i `ROADMAP.md`.
