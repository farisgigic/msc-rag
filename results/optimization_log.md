# Optimizacijski log

Generiše `eval.py --log`. Samo retrieval (bez LLM-a); 40 pitanja s odgovorom, 30 bez odgovora (10 + 20 teških; za `typo` samo 10). α = 0.5 ako nije navedeno. ΔMRR: upareno po pitanju, 95 % bootstrap CI (10.000 uzoraka).


## baseline_minilm — 2026-12-03 15:25

Postavke: `CHROMA_PATH=./chroma_db`, `PARENT_STORE_PATH=./parent_docs_store`, `EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2`, `RAG_TOP_K=5`, `RAG_SIMILARITY_THRESHOLD=0.3`, α=0.5, korekcija=on

Trenutni .env: puna baza, MiniLM, weighted fuzija, whitespace BM25.

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.225 | 0.350 | 0.450 | 0.308 | 0.283 | 0.450 | 0.000 (30) | 0.000 | 51 |   |  |  |
| naive | en | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 (30) | 0.000 | 55 |   |  |  |
| naive | typo | 0.225 | 0.350 | 0.500 | 0.320 | 0.305 | 0.500 | 0.000 (10) | 0.000 | 58 |   |  |  |
| parent | bs | 0.275 | 0.350 | 0.525 | 0.345 | 0.353 | 0.525 | 0.000 (30) | 0.000 | 81 |   |  |  |
| parent | en | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 (30) | 0.000 | 93 |   |  |  |
| parent | typo | 0.250 | 0.350 | 0.500 | 0.327 | 0.333 | 0.500 | 0.000 (10) | 0.000 | 88 |   |  |  |
