# Vodic za testiranje i poredjenje podataka

## 1. Dva modela: Groq Llama 3.3 vs Gemini 2.0 Flash

### Kako se biraju?
- **Samo u app.py (Gradio GUI)** — Radio dugme u lijevom panelu
- **cli.py koristi uvijek Groq** (hardkodirano)

### Sta se poredi izmedju modela?
| Metrika | Opis |
|---------|------|
| Latency (s) | Koliko sekundi treba za odgovor |
| Tokens/sec | Brzina generisanja (output_tokens / latency) |
| Input Tokens | Koliko tokena zauzima prompt (razliciti tokenizeri!) |
| Output Tokens | Koliko tokena model generise u odgovoru |
| Similarity Score | Kvaliteta pronađenih dokumenata (0-1) |
| Fallback Rate | Koliko cesto model ne nadje odgovor |

### Kako testirati?
1. Pokreni `python app.py`
2. Odaberi **Groq Llama 3.3**, postavi pitanje
3. Zapisi odgovor (automatski se loguje u `thesis_data.csv`)
4. Promijeni na **Gemini 2.0 Flash**, postavi ISTO pitanje
5. Ponovi za svih 35 FAQ pitanja (ili koliko zelis)
6. Na kraju pokreni `python analyze_logs.py` za statistiku

### Napomena o tokenizaciji
- Groq koristi `transformers` AutoTokenizer (Llama BPE, ~32k vocab)
- Gemini koristi `tiktoken` cl100k_base (~100k vocab)
- Isti tekst = razlicit broj tokena za svaki model

---

## 2. Dvije RAG strategije: Naive vs Parent-Document

### Kako se biraju?
- **Samo u app.py** — Radio dugme "Naive RAG" / "Parent Document"
- **cli.py koristi uvijek Naive** (hardkodirano)

### Razlike

| Aspekt | Naive RAG | Parent-Document RAG |
|--------|-----------|---------------------|
| Chunk velicina | 800 karaktera | Child: 400, Parent: 2000 |
| ChromaDB kolekcija | `ibu_naive` | `ibu_child` |
| Pretraga | Direktno na 800-char chunkove | Pretrazuje child, vraca parent |
| Kontekst za LLM | 5 x 800 = ~4000 char | 5 x 2000 = ~10000 char |
| Input tokeni | Manji | Veci (vise konteksta) |
| Preciznost | Manje konteksta, moze propustiti | Vise konteksta, potpuniji odgovor |

### Sta se poredi?
| Metrika | Ocekivanje |
|---------|------------|
| Input Tokens | Parent > Naive (veci chunkovi) |
| Similarity Score | Moze varirati |
| Latency | Parent moze biti sporiji (vise tokena) |
| Kvaliteta odgovora | Parent obicno bolji (vise konteksta) |
| Fallback Rate | Parent obicno nizi |

### Kako testirati?
1. Odaberi model (npr. Groq)
2. Postavi pitanje sa **Naive RAG**
3. Postavi ISTO pitanje sa **Parent Document**
4. Ponovi za sva pitanja
5. Sve se automatski loguje u `thesis_data.csv` sa kolonom `RAG_Type`

---

## 3. Hybrid Alpha — Balans izmedju Vector i BM25 pretrage

### Formula
```
score = alpha * vector_score + (1.0 - alpha) * bm25_score
```

### Sta znaci?
| Alpha | Vector (semanticka) | BM25 (keyword) | Znacenje |
|-------|---------------------|-----------------|----------|
| 0.0 | 0% | 100% | Samo keyword matching |
| 0.3 | 30% | 70% | Pretezno keyword |
| 0.5 | 50% | 50% | Balansiran (default) |
| 0.7 | 70% | 30% | Pretezno semanticka |
| 1.0 | 100% | 0% | Samo semanticka pretraga |

### Kada koji pristup radi bolje?

**BM25 (nizi alpha)** radi bolje kada:
- Pitanje sadrzi tacne kljucne rijeci iz dokumenta
- Npr. "skolarina za zimski semestar" — rijec "skolarina" je tacan match

**Vector search (visi alpha)** radi bolje kada:
- Pitanje je parafraza ili koristi sinonime
- Npr. "koliko kosta studiranje" — nema rijec "skolarina" ali znacenje je slicno

**Balansiran (0.5)** je obicno najbolji za opste koristenje.

### Kako testirati?
1. Odaberi jedan model i jednu RAG strategiju (npr. Groq + Naive)
2. Postavi isto pitanje sa alpha = 0.0, 0.3, 0.5, 0.7, 1.0
3. Uporedi Similarity Score i kvalitetu odgovora
4. Ponovi za razlicite tipove pitanja
5. Sve se loguje u `thesis_data.csv` sa kolonom `Alpha`

### Slider u app.py
- Min: 0.0, Max: 1.0, Step: 0.05
- Label: "Hybrid Alpha (BM25 <-> Vector)"

---

## 4. Gdje se cuvaju podaci?

| Fajl | Format | Sadrzaj |
|------|--------|---------|
| `logs/YYYY-MM-DD.jsonl` | JSONL | Svaka interakcija detaljno (pitanje, odgovor, metrike, rating) |
| `thesis_data.csv` | CSV | Strukturirani podaci za analizu (Model, RAG_Type, Alpha, tokeni, latency...) |
| `logs/summaries/YYYY-MM-DD_summary.json` | JSON | Dnevni agregati (ukupno interakcija, avg vrijeme, resolution rate) |

### Kolone u thesis_data.csv
```
Timestamp, Question, Model, RAG_Type, Alpha, Input_Tokens,
Output_Tokens, Latency, Similarity_Score, Tokens_Per_Second,
Retrieved_Chunks, Fallback_Used
```

---

## 5. Plan testiranja za tezu

### Preporuceni redoslijed

**Korak 1: Ingestion (jednom)**
```bash
source venv/bin/activate
python ingest.py
```

**Korak 2: Prikupljanje podataka (app.py)**
```bash
python app.py
```

Sistematski testiraj sve kombinacije:

| # | Model | RAG | Alpha | Pitanja |
|---|-------|-----|-------|---------|
| 1 | Groq | Naive | 0.5 | Svih 35 FAQ |
| 2 | Groq | Parent | 0.5 | Svih 35 FAQ |
| 3 | Gemini | Naive | 0.5 | Svih 35 FAQ |
| 4 | Gemini | Parent | 0.5 | Svih 35 FAQ |
| 5 | Groq | Naive | 0.0 | 10-15 pitanja |
| 6 | Groq | Naive | 0.3 | 10-15 pitanja |
| 7 | Groq | Naive | 0.7 | 10-15 pitanja |
| 8 | Groq | Naive | 1.0 | 10-15 pitanja |

**Korak 3: Analiza**
```bash
python analyze_logs.py
```

Generise:
- Statisticke testove (t-test, chi-square, Mann-Whitney U)
- Grafove (before/after, response time, kategorije)
- Izvjestaj u terminalu

---

## 6. Kratki pregled flow-a

```
Korisnik postavi pitanje
       |
       v
QueryProcessor.correct() — ispravlja tipfelere
       |
       v
Hybrid Search (alpha odredjuje balans vector/BM25)
       |
       v
Retrieve chunkove (Naive: 800char ili Parent: 2000char)
       |
       v
LLM generise odgovor (Groq ili Gemini)
       |
       v
Tokenizacija + mjerenje latency
       |
       v
Logovanje u JSONL + thesis_data.csv
       |
       v
analyze_logs.py → statistika + grafovi
```
