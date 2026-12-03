# IBU RAG Chatbot — Magistarski rad

AI chatbot asistent zasnovan na RAG arhitekturi za studentsku podršku IBU.

## Brzi start

```bash
# 1. Klonirajte repo / uđite u direktorij
cd master/chatbot

# 2. Instalirajte zavisnosti
pip install -r requirements.txt

# 3. Konfigurirajte .env
cp .env.example .env
# Uredite .env i dodajte OPENAI_API_KEY

# 4. Indeksirajte dokumente
python ingest.py

# 5a. Pokrenite Gradio GUI
python app.py
# → Otvorite http://localhost:7860

# 5b. ILI CLI verziju
python cli.py
```

## Struktura

```
chatbot/
├── data/
│   ├── faq_ibu.json          # Simulirani FAQ dataset (35 Q&A)
│   ├── pravilnici/           # PDF pravilnici (dodajte sami)
│   └── faq_html/             # HTML FAQ stranice (dodajte sami)
├── logs/                     # JSON logovi interakcija (auto)
│   └── summaries/            # Dnevni summary fajlovi
├── results/                  # Grafovi i CSV export (analyze_logs.py)
├── chroma_db/                # ChromaDB vektor baza (auto, nakon ingest.py)
├── ingest.py                 # Ingestion pipeline
├── rag_engine.py             # RAG pipeline (embedding + retrieval + LLM)
├── logger.py                 # JSON logovanje interakcija
├── app.py                    # Gradio GUI
├── cli.py                    # Terminal interface
├── analyze_logs.py           # Statistička analiza + grafovi
├── requirements.txt
└── .env.example
```

## Pipeline

```
[Dokument] → ingest.py → ChromaDB
                                  ↑
[Pitanje] → rag_engine.py ────────┘
          → embedding → vector search → top-K chunks
          → LLM (GPT-4) → odgovor
          → logger.py → logs/YYYY-MM-DD.jsonl
```

## Analiza podataka

```bash
# Nakon prikupljanja podataka (min. 30+ interakcija)
python analyze_logs.py

# Generiše:
# - Statistički izvještaj u terminalu
# - before_after_comparison.png
# - response_time_series.png
# - category_distribution.png
# - after_dataset.csv
```

## Dodavanje vlastitih dokumenata

1. Stavite PDF fajlove u `data/pravilnici/`
2. Stavite HTML FAQ stranice u `data/faq_html/`
3. Pokrenite `python ingest.py` ponovo

## Modeli

| Model | Tip | Konfiguracija |
|-------|-----|---------------|
| GPT-4 Turbo | Cloud (OpenAI API) | `LLM_MODEL=gpt-4-turbo` |
| GPT-3.5 Turbo | Cloud (jeftiniji) | `LLM_MODEL=gpt-3.5-turbo` |
| Mistral-7B | Lokalni (besplatno) | Vidi `ollama` setup ispod |

### Lokalni model s Ollama (besplatno)

```bash
# Instalirajte Ollama: https://ollama.ai
ollama pull mistral

# U .env postavite:
# LLM_MODEL=ollama/mistral
# Potrebno je modificirati rag_engine.py da koristi OllamaLLM
```
