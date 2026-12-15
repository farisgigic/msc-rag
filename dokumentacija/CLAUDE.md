# IBU RAG Chatbot — Magistarski rad

**Tema:** Evaluacija uticaja AI chatbot asistenta zasnovanog na RAG arhitekturi na efikasnost korisničke podrške u web aplikacijama

**Institucija:** Internacionalni Burch Univerzitet (IBU), Sarajevo

---

## Tech Stack

| Sloj | Tehnologija |
|------|-------------|
| Language | Python 3.12 |
| LLM (cloud) | Groq `llama-3.1-70b-versatile`, Google `gemini-1.5-flash` |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` (HuggingFace, local) |
| Vector DB | ChromaDB (local persistence) |
| Lexical Search | BM25Okapi (`rank_bm25`) |
| RAG Framework | LangChain 0.2+ (`langchain-chroma`, `langchain-groq`, `langchain-google-genai`) |
| GUI | Gradio |
| CLI | argparse + custom terminal loop |
| Data Analysis | pandas, numpy, scipy, matplotlib |
| Document Loaders | `PyPDFLoader` (PDF), `BSHTMLLoader` (HTML) |
| Config | `python-dotenv` (`.env` file) |
| Logging | Custom JSON/JSONL logger |

---

## Struktura projekta

```
magistarski/
└── chatbot/
    ├── app.py              # Gradio GUI (Research Panel)
    ├── cli.py              # Terminal interface
    ├── rag_engine.py       # Hybrid RAG pipeline (Vector + BM25)
    ├── ingest.py           # Document ingestion → ChromaDB
    ├── logger.py           # JSON interaction logger
    ├── thesis_logger.py    # Extended thesis logging
    ├── analyze_logs.py     # Statistical analysis + charts
    ├── query_processor.py  # Query preprocessing
    ├── tokenizer.py        # Token counting utilities
    ├── data/
    │   ├── faq_ibu.json    # 35 Q&A FAQ dataset
    │   ├── pravilnici/     # PDF pravilnici (user-provided)
    │   └── faq_html/       # HTML FAQ pages (user-provided)
    ├── logs/               # JSONL interaction logs (auto-generated)
    ├── chroma_db/          # ChromaDB vector store (auto-generated)
    └── .env.example
```

---

## RAG Arhitektura

Two strategies compared in the thesis:

- **Naive RAG** — standard 800-char chunks, stored in `ibu_naive` ChromaDB collection
- **Parent-Document RAG** — small child chunks (400 chars) for retrieval, parent chunks (2000 chars) sent to LLM; stored in `ibu_child` collection

**Hybrid search:** combines vector similarity + BM25 lexical search via alpha parameter:
`score = alpha * vector_score + (1 - alpha) * bm25_score`

---

## Query Processing — Fuzzy Word Correction

### Problem
Korisnik može pogrešno napisati riječ: `rpjiavm` umjesto `prijaviti`, `skolarnia` umjesto `školarina`. Standardna pretraga (BM25) neće naći ništa jer traži tačne ključne riječi. Vector search je robusniji ali nije uvijek dovoljan.

### Rješenje: Dvije-fazna fuzzy korekcija

Koristi se **`rapidfuzz` biblioteka** sa **dvije strategije matchinga**:

#### Faza 1: Levenshtein ratio (SIMILARITY_THRESHOLD = 82%)
- Mjeri **edit distance** između dva stringa (koliko operacija insert/delete/substitute trebaje da se pretvori jedan string u drugi)
- Formula: `ratio = 2*M / T` gdje je M broj matching karaktera, T ukupna dužina
- Hvata tipične tipfelerske greške: `priaviti` (82% match sa `prijaviti`)
- **Brzina:** ~O(n×m) gdje su n,m dužine stringova

```python
fuzz.ratio("priaviti", "prijaviti")  # → 88%
fuzz.ratio("skolarnia", "školarina")  # → 93%
```

#### Faza 2: Sorted-character ratio (SORTED_CHAR_THRESHOLD = 85%)
- Hvata **scrambled/permutovane riječi** gdje su karakteri isti ali u drugačijem redoslijedu
- Procedura:
  1. Sortira karaktere oba stringa alfabetski: `"rpjiavm"` → `"aijmprv"`, `"prijaviti"` → `"aiijprtv"`
  2. Primjenjuje Levenshtein na sortirane stringove
  3. Ako match ≥ 85%, zamjenjuje original sa vokabularnom riječju

```python
sorted("rpjiavm")      # → "aijmprv"
sorted("prijaviti")    # → "aiijprtv"
fuzz.ratio("aijmprv", "aiijprtv")  # → 87% → MATCH
```

### Kako funkcionira proces

1. **Initialize (`QueryProcessor.__init__`):**
   - Čita sve 35 FAQ unosa + sve dokumente iz ChromaDB
   - Gradi **vokabular** — skup svih jedinstvenih riječi duljine ≥ 4 znaka
   - Čuva i originalni oblik (`školarina`) i normalizovani (`skolarnia` → `skolarnia` u lowercase)

2. **Per-query (`QueryProcessor.correct()`):**
   ```python
   upit = "kako da rpjiavm ispit"
   tokens = ["kako", "da", "rpjiavm", "ispit"]  # regex tokenizacija
   
   za svaki token od 4+ znaka:
       - PokušajMatchA1 (Levenshtein): "rpjiavm" → 65% sa "prijaviti" → FAIL
       - Pokušaj Match2 (sorted-chars): "aijmprv" → 87% sa "aiijprtv" → SUCCESS
       - Zamijeni: "rpjiavm" → "prijaviti"
   
   rezultat: "kako da prijaviti ispit"
   ```

3. **Output:**
   - `corrected_query` — goes to RAG retrieval (BM25 + vector search)
   - `corrections` — list of (original, replacement) tuples prikazane korisniku
   - UI prikazuje: `🔤 Automatska korekcija: rpjiavm → prijaviti`

### Performance
- Vokabular build: ~100ms (prvi poziv, zatim keširano)
- Per-query fuzzy matching: ~10-50ms za 5-10 tokena
- Threshold parametri balansirani da izbjegnu lažne pozitive (`grad` → `brada` se NE dešava)

---

## Tokenizacija — Token Counting

### Zašto je važna
LLM modeli broje *tokene*, ne karaktere, i svaki model ima svoj tokenizer. Za tezu se bilježi:
- Koliko tokena zauzima input (prompt = system prompt + kontekst + pitanje) — utiče na latenciju i cijenu
- Koliko tokena model generiše u odgovoru
- **Tokens/sec** = output tokeni / vrijeme generisanja (`generation_time`, bez retrievala)

### Gdje se sve tokenizira (4 mjesta)

| Komponenta | Tokenizer | Kod |
|------------|-----------|-----|
| **Brojanje tokena LLM-a (mjerodavno)** | Tokenizer samog modela — broj vraća API (`usage_metadata`) | `rag_engine.py` → `token_source="api"` |
| Brojanje tokena — rezerva | Lokalno: Llama 3 tokenizer / `tiktoken` | `tokenizer.py` → `token_source="local_estimate"` |
| Embeddings (vektorska pretraga) | WordPiece tokenizer modela `all-MiniLM-L6-v2` (BERT, ~30k vokabular, engleski) | `ingest.py`, `rag_engine.py` (sentence-transformers) |
| BM25 (lexical pretraga) | `text.lower().split()` — split po razmacima, bez stemminga | `ingest.py:build_bm25_index`, `rag_engine.py` (`query.lower().split()`) |
| Fuzzy korekcija upita | Regex nad slovima uključujući šđčćž | `query_processor.py` |

### 1. Brojanje tokena LLM-a — iz API-ja (koristi se u tezi)

Nakon poziva modela, broj tokena se uzima iz odgovora API-ja, dakle broji ga **stvarni tokenizer modela**:

| Model | Tokenizer (na strani providera) |
|-------|-------------------------------|
| `openai/gpt-oss-120b` (Groq) | OpenAI `o200k_harmony` (BPE, ~200k vokabular) |
| `gemini-3.8-flash` (Google) | Google-ov vlastiti tokenizer (nije javno dostupan lokalno) |

```python
# rag_engine.py — nakon llm poziva
usage = getattr(response, "usage_metadata", None) or {}
if usage.get("input_tokens") and usage.get("output_tokens") is not None:
    prompt_tokens = int(usage["input_tokens"])
    completion_tokens = int(usage["output_tokens"])
    token_source = "api"

tokens_per_second = estimate_tokens_per_second(completion_tokens, generation_time)
```

Svih 400 poziva u `results/generation_runs.csv` (eksperiment D) ima `token_source = api`.
Napomena: provideri mogu različito brojati interne "reasoning" tokene — to je navedeno kao ograničenje u radu.

### 2. Lokalni brojač — samo rezerva (`tokenizer.py`)

Koristi se **samo** kada API ne vrati `usage_metadata` (npr. greška) i za fiksnu fallback poruku kada retrieval ne nađe ništa:

```python
def count_tokens(text: str, model: str) -> int:
    if model == "groq":
        return count_tokens_groq(text)    # Llama 3 tokenizer
    return count_tokens_gemini(text)      # tiktoken cl100k_base (aproksimacija)
```

- **Groq:** `AutoTokenizer.from_pretrained("NousResearch/Meta-Llama-3-8B")` — identičan Llama 3 tokenizer (BPE, **128k** vokabular). Koristi se NousResearch mirror jer je `meta-llama/...` repo gated; ako ni on nije dostupan, pada na `tiktoken`.
- **Gemini:** `tiktoken.get_encoding("cl100k_base")` — **OpenAI**-jev tokenizer (GPT-4), ~100k vokabular; za Gemini je samo gruba procjena.
- Ograničenje: nijedan od ova dva ne odgovara tačno tokenizeru gpt-oss-120b (`o200k_harmony`) niti Gemini-ja, zato se u tezi koriste isključivo API brojevi.

### 3. Embeddings i BM25 — tokenizacija za pretragu

- **all-MiniLM-L6-v2** dijeli tekst WordPiece tokenizerom treniranim na engleskom; bosanske riječi se razbijaju na mnogo kratkih dijelova → slabija vektorska pretraga za bosanski (α = 1 je najlošija postavka u eksperimentu A).
- **BM25** koristi samo `lower().split()`: nema stemminga ni lematizacije, pa su `ispit`, `ispita`, `ispitu` različiti termini, a interpunkcija ostaje zalijepljena za riječ (`ispit?`).

### Proces u pipeline-u

```
Korisnički upit
      ↓
[Query Processor]  regex tokenizacija → fuzzy korekcija
      ↓
[Hybrid Retrieval] BM25: lower().split()  +  MiniLM: WordPiece → embedding
      ↓
[Build Context]    SYSTEM_PROMPT + 5 chunkova + pitanje
      ↓
[LLM Invoke]       model tokenizira prompt svojim tokenizerom
      ↓
[usage_metadata]   input_tokens, output_tokens  (token_source = "api")
      ↓
[metrics]          tokens/sec = output_tokens / generation_time
```

Stvarni prosjeci iz eksperimenta D (bosanska pitanja, Naive RAG, α = 0.5):

| Model | Input tokeni (prosjek) | Output tokeni (prosjek) | Tokens/sec (medijan) |
|-------|-----------------------|------------------------|---------------------|
| gpt-oss-120b (Groq) | 1,617 | 101 | 142.6 |
| Gemini 3.8 Flash | 1,652 | 75 | 25.2 |

### Data Collection za tezu

Eksperimenti (`run_experiments.py`) pišu u `results/generation_runs.csv`; GUI (`app.py`) i dalje loguje u `thesis_data.csv`.

| Kolona (`generation_runs.csv`) | Izvor |
|--------|-------|
| `model` | `GROQ_MODEL` / `GEMINI_MODEL` iz `.env` |
| `prompt_tokens` | API `usage_metadata.input_tokens` |
| `completion_tokens` | API `usage_metadata.output_tokens` |
| `token_source` | `api` ili `local_estimate` |
| `latency` | ukupno vrijeme (retrieval + generisanje) |
| `retrieval_time`, `generation_time` | trajanje svake faze |
| `tokens_per_second` | `completion_tokens / generation_time` |

**Napomena:** stari Groq brojevi tokena u `thesis_data.csv` (prije 2026-11-09) nisu validni — tada je `meta-llama` tokenizer bio nedostupan i kod je tiho koristio `tiktoken`.


```
OPENAI_API_KEY / GROQ_API_KEY / GOOGLE_API_KEY
LLM_MODEL=gpt-4-turbo | groq/llama-3.1-70b | gemini-1.5-flash
CHROMA_PATH=./chroma_db
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
RAG_TOP_K=5
RAG_SIMILARITY_THRESHOLD=0.3
LOG_PATH=./logs
```

---

## Quick Start

```bash
cd chatbot
pip install -r requirements.txt
cp .env.example .env   # add API keys
python ingest.py       # index documents
python app.py          # Gradio GUI → http://localhost:7860
python cli.py          # CLI alternative
python analyze_logs.py # generate stats + charts after data collection
```

---

## A/B Testing Groups

CLI supports `--user-group` flag: `test_group_a`, `test_group_b`, `control`
All interactions logged to `logs/YYYY-MM-DD.jsonl` with metrics: response time, similarity score, retrieved chunks, user rating (1–5), fallback flag.
