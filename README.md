# IBU RAG Chatbot — Magistarski rad

RAG chatbot za studentsku podršku Internacionalnog Burč univerziteta (IBU). Odgovara na pitanja
o pravilima studija, stipendijama, ispitima i studijskim programima isključivo na osnovu zvaničnih
dokumenata (44 PDF pravilnika i kurikuluma + 123 HTML stranice kurikuluma), s navedenim izvorima.

## Brzi start

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cp .env.example .env          # upišite GROQ_API_KEY i/ili GEMINI_API_KEY

python ingest.py              # gradi indeks u CHROMA_PATH / PARENT_STORE_PATH (~30 min na CPU s BGE-M3)
python app.py                 # Gradio UI → http://127.0.0.1:7860
python cli.py                 # ili terminal
```

Prvo pokretanje preuzima `BAAI/bge-m3` (~2,3 GB) i `BAAI/bge-reranker-v2-m3` (~2,3 GB) s Hugging Face-a.
Potrebno je ~6 GB RAM-a. Na Mac-u sa 16 GB MPS ostaje bez memorije — koristite `EMBEDDING_DEVICE=cpu`.

## Pipeline

```
ingest.py   PDF/HTML → čišćenje teksta → chunk po članu ("Član N") + zaglavlje [dokument › sekcija › član]
            → BGE-M3 embedding (Chroma) + BM25 (stemmed) → kb_v2/

rag_engine  pitanje → detekcija jezika → (bs: fuzzy korekcija)
            (follow-up pitanje + historija → samostalno pitanje, LLM)
            → BM25 + vektor → RRF fuzija (EN upit: samo vektor) → 15 kandidata
            → cross-encoder reranker → top 5 → prag odbijanja
            → LLM (Groq gpt-oss-120b | Gemini) s numerisanim izvorima [1]..[5]
            → logger.py → logs/ + thesis_data.csv
```

## Struktura

```
chatbot/
├── app.py, cli.py            # Gradio UI i terminal
├── rag_engine.py             # pretraga, fuzija, reranker, odbijanje, prompt, LLM poziv
├── ingest.py, chunking.py    # izgradnja indeksa (fixed = rad | structural = novo)
├── embeddings.py             # registar embedding modela (prefiksi), index_meta.json
├── text_utils.py             # BM25 tokenizacija (bs stemmer, dijakritici), detekcija jezika
├── query_processor.py        # fuzzy korekcija tipfelera
├── settings.py               # prekidači optimizacija + RAG_PROFILE=paper
├── tokenizer.py              # lokalna procjena tokena (rezerva kad API ne vrati usage)
├── logger.py, thesis_logger.py
├── eval.py                   # retrieval evaluacija bilo koje konfiguracije
├── eval_generation.py        # evaluacija odgovora (LLM pozivi)
├── run_experiments.py        # eksperimenti A–D iz rada
├── validate_questions.py     # provjera evaluacijskog skupa
├── scripts/
│   ├── calibrate_refusal.py  # kalibracija praga odbijanja (CV)
│   └── thesis/               # skripte koje generišu tabele/grafove rada (E–I, kappa, CI)
├── data/
│   ├── pravilnici/           # PDF pravilnici i kurikulumi (baza znanja)
│   ├── faq_html/             # HTML stranice kurikuluma po semestru
│   ├── eval_questions.json   # 50 pitanja (40 s odgovorom, 10 bez), bs/en/typo
│   └── eval_questions_hard_unanswerable.json  # 20 teških pitanja bez odgovora
├── results/                  # rezultati rada + optimization_log.md / optimization_plan.md
└── kb_backup_paper_2026-11-10/  # tačni indeksi iz rada (README unutra; binarni dio nije u gitu)
```

Indeksi (`kb_v2/`, `chroma_db/`, `kb_full/`, `kb6/`), `logs/`, `thesis_data.csv` i `.env` nisu u gitu.

## Konfiguracija i reprodukcija rada

Svaka optimizacija je prekidač u `.env` (vidi `.env.example`). Podrazumijevane vrijednosti su
najbolja izmjerena konfiguracija; `RAG_PROFILE=paper` vraća **sve** prekidače na ponašanje iz rada:

| Prekidač | Default | Rad (`RAG_PROFILE=paper`) |
|---|---|---|
| `EMBEDDING_MODEL` | `BAAI/bge-m3` | `sentence-transformers/all-MiniLM-L6-v2` (zadaje se eksplicitno) |
| `CHUNKING` (ingest) | `structural` | `fixed` (800 / 2000 / 400 znakova po stranici) |
| `BM25_TOKENIZER` | `stemmed` | `whitespace` |
| `FUSION` | `rrf` | `weighted` (α·vektor + (1−α)·BM25 min-max) |
| `LANG_ROUTING` | `on` | `off` |
| `RERANKER` | `bge-v2-m3` (15 kandidata) | `none` |
| `PARENT_SCORE` | `max` | `top` |
| `REFUSAL_MODE` | `reranker_threshold` (0,016) | `retrieval_threshold` (0,3) |
| `PROMPT_VERSION` | `v2` (citati [n], razlike po ciklusu) | `v1` |
| `QUERY_CORRECTION_MODE` | `conservative` | `legacy` |
| `QUERY_REWRITE` | `on` (follow-up + historija → samostalno pitanje) | `off` |
| `QUERY_TRANSLATE` / `PROGRAM_FILTER` | `off` (izmjereno bez dobitka) | `off` |
| `PDF_CLEANUP` (ingest) | `v1` (`v2` izmjeren kao lošiji na EN) | — |

`run_experiments.py` i `scripts/thesis/*` same postavljaju `RAG_PROFILE=paper`. Za tačne brojke iz
rada koristite indekse iz `kb_backup_paper_2026-11-10/` (upute u njegovom README-u), npr.:

```bash
CHROMA_PATH=kb_backup_paper_2026-11-10/chroma_db \
PARENT_STORE_PATH=kb_backup_paper_2026-11-10/parent_docs_store \
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2 \
python run_experiments.py
```

## Evaluacija

```bash
python eval.py --config moja_konf --compare baseline_minilm --log      # retrieval, bez LLM-a
python eval_generation.py --config gen_test --model gemini --log        # odgovori (LLM pozivi)
python scripts/calibrate_refusal.py --config <eval run s REFUSAL_MODE=none> --max-false-refusal 0.05
```

`eval.py` računa Hit@1/3/5, MRR, nDCG@5, Recall@5, stopu odbijanja (pitanja bez odgovora),
lažnog odbijanja i latenciju, uz 95 % bootstrap CI za deltu. Rezultati i obrazloženje svakog koraka
optimizacije: `results/optimization_log.md`; analiza opcija: `results/optimization_plan.md`.

## Rezultati: baseline vs. finalno

Pretraga (`eval.py`), Naive RAG (default u aplikaciji), 40 pitanja s odgovorom; odbijanje na 30 pitanja
bez odgovora (bs/en) odnosno 10 (typo). Baseline = kod i MiniLM indeks prije optimizacije, puna baza.

| Metrika | bs: baseline → finalno | en: baseline → finalno | typo: baseline → finalno |
|---|---|---|---|
| Hit@1 | 0,225 → **0,875** | 0,000 → **0,600** | 0,225 → **0,875** |
| Hit@3 | 0,350 → 0,925 | 0,000 → 0,725 | 0,350 → 0,925 |
| Hit@5 | 0,450 → 0,950 | 0,000 → 0,775 | 0,500 → 0,950 |
| MRR@5 | 0,308 → **0,902** | 0,000 → **0,674** | 0,320 → **0,902** |
| nDCG@5 | 0,283 → 0,822 | 0,000 → 0,631 | 0,305 → 0,822 |
| Odbijanje (bez odgovora) | 0,000 → 0,267 | 0,000 → 0,567 | 0,000 → 0,800 |
| Lažno odbijanje | 0,000 → 0,000 | 0,000 → 0,100 | 0,000 → 0,000 |
| Latencija pretrage p50 | 0,05 s → 2,5 s | 0,06 s → 2,4 s | 0,06 s → 2,5 s |

ΔMRR (bs) = +0,595, 95 % bootstrap CI [+0,46, +0,73]. Parent RAG: bs MRR 0,345 → 0,809, en 0,000 → 0,721.

Generisanje (`eval_generation.py`, Gemini, finalna pretraga; prompt v1 → v2): bs tačnost (auto_grade)
0,85 → 0,90; odgovori s citatom 0 % → 100 %; jezik EN odgovora 0,49 → 0,99; odbijanje pitanja bez
odgovora (pretraga + LLM) 0,87. Generisanje na staroj pretrazi nije mjereno u ovoj optimizaciji
(za konfiguraciju iz rada postoje tabele D i G u `results/tables/`).

Ograničenja: 40 pitanja s odgovorom (1 pitanje = 2,5 p.p.); sva iz pravilnika — kurikulumi (86 % baze)
nisu pokriveni evaluacijom; dio pitanja iz `eval_questions_hard_unanswerable.json` (H01, H12) ima odgovor
u kurikulumima pune baze, pa je stopa odbijanja na punoj bazi pristrasno niska; auto_grade potcjenjuje
EN odgovore. Detalji po koraku: `results/optimization_log.md`.

### Ažuriranje 2026-12-06: finalna konfiguracija v2

Usvojeno nakon dodatnih mjerenja: prepisivanje follow-up pitanja (`QUERY_REWRITE=on`) i prag odbijanja 0,016
(rekalibrisan na proširenom skupu). Odbijeno kao bez dobitka ili lošije: novo čišćenje PDF-a (`PDF_CLEANUP=v2`),
filtriranje po programu (`PROGRAM_FILTER`), prevod upita (`QUERY_TRANSLATE`), kraći ulaz u reranker.

Naive RAG, skup iz rada (`final_v2`; testovi u `results/tables/OPT_baseline_vs_final_v2.csv`):

| | Hit@1 baseline → v2 | MRR baseline → v2 | Odbijanje bez odgovora | Lažno odbijanje |
|---|---|---|---|---|
| bs | 0,225 → 0,850 | 0,308 → 0,877 | 0 → 0,43 | 0 → 0,025 |
| en | 0,000 → 0,600 | 0,000 → 0,674 | 0 → 0,67 | 0 → 0,10 |
| typo | 0,225 → 0,825 | 0,320 → 0,852 | 0 → 0,90 | 0 → 0,05 |

U odnosu na prvu finalnu verziju, v2 odbija više pitanja bez odgovora po cijenu 1–2 lažna odbijanja na 40 pitanja.
Na proširenom skupu (149 pitanja, sadrži NEPROVJERENE nacrte) MRR bs 0,751 → 0,788, en 0,710 → 0,720; follow-up
pitanja bs Hit@1 0,2 → 0,8. Detalji i preostali koraci: `results/optimization_log.md`, `NEXT_STEPS.md`.
