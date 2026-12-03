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

## step1_bgem3 — 2026-12-03 15:28

Postavke: `CHROMA_PATH=kb_full/chroma_bgem3`, `PARENT_STORE_PATH=kb_full/store_bgem3`, `EMBEDDING_MODEL=BAAI/bge-m3`, `RAG_TOP_K=5`, `RAG_SIMILARITY_THRESHOLD=0.3`, α=0.5, korekcija=on, poređenje: `baseline_minilm`

Korak 1 (B1+B2+B3+E1+E2): BGE-M3 umjesto MiniLM; isti chunking/BM25/fuzija. Indeks kb_full/chroma_bgem3 (bez re-ingesta). query_processor više ne učitava embedding model.

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.450 | 0.600 | 0.725 | 0.545 | 0.520 | 0.712 | 0.000 (30) | 0.000 | 133 | 0.238 [+0.115, +0.362] | 0.225 | 0.0 |
| naive | en | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 (30) | 0.000 | 137 | 0.0 [+0.000, +0.000] | 0.0 | 0.0 |
| naive | typo | 0.475 | 0.600 | 0.700 | 0.553 | 0.523 | 0.700 | 0.000 (10) | 0.000 | 135 | 0.233 [+0.112, +0.356] | 0.25 | 0.0 |
| parent | bs | 0.425 | 0.650 | 0.725 | 0.542 | 0.517 | 0.725 | 0.000 (30) | 0.000 | 161 | 0.197 [+0.079, +0.319] | 0.15 | 0.0 |
| parent | en | 0.000 | 0.025 | 0.050 | 0.019 | 0.022 | 0.050 | 0.000 (30) | 0.000 | 174 | 0.019 [+0.000, +0.050] | 0.0 | 0.0 |
| parent | typo | 0.450 | 0.675 | 0.725 | 0.562 | 0.529 | 0.725 | 0.000 (10) | 0.000 | 162 | 0.236 [+0.107, +0.369] | 0.2 | 0.0 |

Napomene uz korak 1: provjera regresije (MiniLM ponovo kroz refaktorisani kod) dala je
identične korekcije, rangove i odbijanja; 1 od 380 redova ima zamijenjen redoslijed dva
chunka jednakog skora (nedeterminizam `set` iteracije u `hybrid_search`, postojao i ranije;
ispravlja se u koraku 3). Vršna memorija procesa eval s BGE-M3: 2,7 GB.
EN pitanja ostaju na 0 — uzrok je fuzija (BM25 normalizacija), ne embedding.

## step2_bm25_normalized — 2026-12-03 15:33

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=kb_full/chroma_bgem3`, `PARENT_STORE_PATH=kb_full/store_bgem3`, `EMBEDDING_MODEL=BAAI/bge-m3`, `RAG_TOP_K=5`, `RAG_SIMILARITY_THRESHOLD=0.3`, `BM25_TOKENIZER=normalized`, α=0.5, korekcija=on, poređenje: `step1_bgem3`

Korak 2a: BM25 tokenizacija `normalized` (interpunkcija, dijakritici, NFKC).

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.475 | 0.650 | 0.800 | 0.592 | 0.579 | 0.788 | 0.000 (30) | 0.000 | 131 | 0.047 [-0.060, +0.157] | 0.025 | 0.0 |
| naive | en | 0.025 | 0.050 | 0.050 | 0.033 | 0.038 | 0.050 | 0.000 (30) | 0.000 | 137 | 0.033 [+0.000, +0.092] | 0.025 | 0.0 |
| naive | typo | 0.450 | 0.650 | 0.750 | 0.564 | 0.557 | 0.750 | 0.000 (10) | 0.000 | 133 | 0.011 [-0.081, +0.108] | -0.025 | 0.0 |
| parent | bs | 0.475 | 0.725 | 0.825 | 0.616 | 0.592 | 0.825 | 0.000 (30) | 0.000 | 163 | 0.073 [-0.005, +0.160] | 0.05 | 0.0 |
| parent | en | 0.025 | 0.025 | 0.100 | 0.042 | 0.067 | 0.100 | 0.000 (30) | 0.000 | 169 | 0.024 [-0.019, +0.086] | 0.025 | 0.0 |
| parent | typo | 0.475 | 0.700 | 0.825 | 0.614 | 0.590 | 0.825 | 0.000 (10) | 0.000 | 159 | 0.051 [-0.033, +0.142] | 0.025 | 0.0 |

## step2_bm25_stemmed — 2026-12-03 15:33

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=kb_full/chroma_bgem3`, `PARENT_STORE_PATH=kb_full/store_bgem3`, `EMBEDDING_MODEL=BAAI/bge-m3`, `RAG_TOP_K=5`, `RAG_SIMILARITY_THRESHOLD=0.3`, `BM25_TOKENIZER=stemmed`, α=0.5, korekcija=on, poređenje: `step1_bgem3`

Korak 2b: BM25 tokenizacija `stemmed` (normalized + stop-riječi + sufiksni stemmer). Izabrano kao default: najbolji Naive bs/typo; za Parent je `normalized` neznatno bolji. Nijedna razlika nije statistički značajna (CI uključuje 0, n=40).

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.525 | 0.700 | 0.825 | 0.637 | 0.616 | 0.812 | 0.000 (30) | 0.000 | 127 | 0.092 [-0.045, +0.223] | 0.075 | 0.0 |
| naive | en | 0.050 | 0.050 | 0.075 | 0.056 | 0.057 | 0.075 | 0.000 (30) | 0.000 | 122 | 0.056 [+0.000, +0.131] | 0.05 | 0.0 |
| naive | typo | 0.525 | 0.700 | 0.800 | 0.632 | 0.604 | 0.788 | 0.000 (10) | 0.000 | 127 | 0.079 [-0.060, +0.213] | 0.05 | 0.0 |
| parent | bs | 0.525 | 0.675 | 0.725 | 0.603 | 0.549 | 0.725 | 0.000 (30) | 0.000 | 147 | 0.06 [-0.068, +0.189] | 0.1 | 0.0 |
| parent | en | 0.025 | 0.050 | 0.075 | 0.044 | 0.058 | 0.075 | 0.000 (30) | 0.000 | 143 | 0.025 [-0.031, +0.094] | 0.025 | 0.0 |
| parent | typo | 0.500 | 0.650 | 0.700 | 0.578 | 0.524 | 0.700 | 0.000 (10) | 0.000 | 150 | 0.015 [-0.102, +0.133] | 0.05 | 0.0 |

## step3_rrf_a0.5 — 2026-12-03 15:39

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=kb_full/chroma_bgem3`, `PARENT_STORE_PATH=kb_full/store_bgem3`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=off (nije postojao)`, α=0.5, korekcija=on, poređenje: `step2_bm25_stemmed`

Korak 3a: RRF (k=60, 50 kandidata po grani), spajanje po chunk_key umjesto page_content, deterministički redoslijed. Prag sličnosti se kod RRF ne primjenjuje (odbijanje → korak 6).

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.625 | 0.750 | 0.800 | 0.690 | 0.654 | 0.788 | 0.000 (30) | 0.000 | 115 | 0.053 [-0.009, +0.121] | 0.1 | 0.0 |
| naive | en | 0.100 | 0.275 | 0.375 | 0.192 | 0.216 | 0.375 | 0.000 (30) | 0.000 | 117 | 0.136 [+0.051, +0.232] | 0.05 | 0.0 |
| naive | typo | 0.625 | 0.750 | 0.800 | 0.690 | 0.650 | 0.788 | 0.000 (10) | 0.000 | 121 | 0.058 [-0.003, +0.125] | 0.1 | 0.0 |
| parent | bs | 0.450 | 0.650 | 0.750 | 0.574 | 0.534 | 0.750 | 0.000 (30) | 0.000 | 131 | -0.029 [-0.079, +0.014] | -0.075 | 0.0 |
| parent | en | 0.025 | 0.250 | 0.375 | 0.144 | 0.175 | 0.375 | 0.000 (30) | 0.000 | 125 | 0.1 [+0.054, +0.153] | 0.0 | 0.0 |
| parent | typo | 0.425 | 0.625 | 0.700 | 0.542 | 0.503 | 0.700 | 0.000 (10) | 0.000 | 126 | -0.035 [-0.084, +0.005] | -0.075 | 0.0 |

## step3_rrf_a0.7 — 2026-12-03 15:39

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=kb_full/chroma_bgem3`, `PARENT_STORE_PATH=kb_full/store_bgem3`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=off (nije postojao)`, α=0.7, korekcija=on, poređenje: `step2_bm25_stemmed`

Korak 3a′: isto, α=0.7 — SAMO analiza osjetljivosti; α se ne bira na testnom skupu (prigovor o podešavanju na testu), default ostaje unaprijed fiksiran α=0.5.

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.575 | 0.700 | 0.775 | 0.647 | 0.623 | 0.775 | 0.000 (30) | 0.000 | 115 | 0.01 [-0.086, +0.097] | 0.05 | 0.0 |
| naive | en | 0.175 | 0.275 | 0.475 | 0.271 | 0.285 | 0.462 | 0.000 (30) | 0.000 | 113 | 0.215 [+0.123, +0.322] | 0.125 | 0.0 |
| naive | typo | 0.575 | 0.700 | 0.775 | 0.645 | 0.620 | 0.775 | 0.000 (10) | 0.000 | 116 | 0.013 [-0.083, +0.099] | 0.05 | 0.0 |
| parent | bs | 0.475 | 0.725 | 0.800 | 0.608 | 0.580 | 0.800 | 0.000 (30) | 0.000 | 124 | 0.005 [-0.090, +0.098] | -0.05 | 0.0 |
| parent | en | 0.075 | 0.400 | 0.600 | 0.256 | 0.302 | 0.600 | 0.000 (30) | 0.000 | 121 | 0.212 [+0.146, +0.285] | 0.05 | 0.0 |
| parent | typo | 0.500 | 0.700 | 0.800 | 0.614 | 0.581 | 0.800 | 0.000 (10) | 0.000 | 125 | 0.036 [-0.036, +0.111] | 0.0 | 0.0 |

## step3_rrf_langroute — 2026-12-03 15:39

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=kb_full/chroma_bgem3`, `PARENT_STORE_PATH=kb_full/store_bgem3`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, α=0.5, korekcija=on, poređenje: `step2_bm25_stemmed`

Korak 3b: RRF α=0.5 + rutiranje po jeziku (EN upit → samo vektorska grana, bez fuzzy korekcije; pravilo iz eksperimenta G u radu). Detektor jezika tačan na 210/210 upita (bs, en, typo). **Usvojeno.** Parent bs/typo neznatno pada (n.s.) — rješava se ocjenom parenta u koraku D3.

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.625 | 0.750 | 0.800 | 0.690 | 0.654 | 0.788 | 0.000 (30) | 0.000 | 115 | 0.053 [-0.009, +0.121] | 0.1 | 0.0 |
| naive | en | 0.575 | 0.650 | 0.700 | 0.618 | 0.575 | 0.700 | 0.000 (30) | 0.000 | 113 | 0.562 [+0.413, +0.706] | 0.525 | 0.0 |
| naive | typo | 0.625 | 0.750 | 0.800 | 0.690 | 0.650 | 0.788 | 0.000 (10) | 0.000 | 116 | 0.058 [-0.003, +0.125] | 0.1 | 0.0 |
| parent | bs | 0.450 | 0.650 | 0.750 | 0.574 | 0.534 | 0.750 | 0.000 (30) | 0.000 | 124 | -0.029 [-0.079, +0.014] | -0.075 | 0.0 |
| parent | en | 0.450 | 0.625 | 0.750 | 0.565 | 0.540 | 0.750 | 0.000 (30) | 0.000 | 120 | 0.521 [+0.388, +0.652] | 0.425 | 0.0 |
| parent | typo | 0.425 | 0.625 | 0.700 | 0.542 | 0.503 | 0.700 | 0.000 (10) | 0.000 | 125 | -0.035 [-0.084, +0.005] | -0.075 | 0.0 |

## step4_structural — 2026-12-03 16:33

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=kb_v2/chroma`, `PARENT_STORE_PATH=kb_v2/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=none`, `PARENT_SCORE=top`, `CHUNKING (indeks)=structural`, `top_k=5`, α=0.5, korekcija=on, poređenje: `step3_rrf_langroute`

Korak 4 (A1–A6): re-ingest `CHUNKING=structural` (chunking.py): čišćenje PyPDF teksta (broj stranice, ponovljena zaglavlja/podnožja, TOC stranice, crtice, lažni razmaci u riječima), chunk = član (Član N / Article N; ≤1200 znakova, duži po stavovima), parent = član (≤3000), child = 400; kontekstualno zaglavlje `[dokument › sekcija › Član N (naslov)]`; metapodaci doc_title/doc_type/cycle/program/article/page/lang; stabilni chunk_id kao Chroma ID; dedup unutar fajla. 6.210 naive / 19.641 child / 3.921 parent (ranije 10.337 / 20.197 / 4.826). Sve fraze iz eval seta ostaju dostupne (provjereno prije embedanja). Ingest BGE-M3 na CPU: 30 min (MPS: out of memory). Napomena: naive chunk je sada cijeli član (do ~1.300 znakova umjesto 800) — dio rasta Hit@5 dolazi od većeg chunka. Naive Hit@1 pada (n.s.), Parent jasno raste. **Usvojeno.**

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.575 | 0.800 | 0.925 | 0.708 | 0.663 | 0.925 | 0.000 (30) | 0.000 | 112 | 0.017 [-0.081, +0.122] | -0.05 | 0.0 |
| naive | en | 0.475 | 0.675 | 0.750 | 0.580 | 0.541 | 0.750 | 0.000 (30) | 0.000 | 110 | -0.038 [-0.154, +0.077] | -0.1 | 0.0 |
| naive | typo | 0.575 | 0.750 | 0.875 | 0.679 | 0.634 | 0.875 | 0.000 (10) | 0.000 | 113 | -0.012 [-0.116, +0.094] | -0.05 | 0.0 |
| parent | bs | 0.550 | 0.825 | 0.875 | 0.686 | 0.639 | 0.875 | 0.000 (30) | 0.000 | 126 | 0.112 [-0.011, +0.238] | 0.1 | 0.0 |
| parent | en | 0.650 | 0.800 | 0.825 | 0.713 | 0.665 | 0.825 | 0.000 (30) | 0.000 | 122 | 0.149 [+0.052, +0.258] | 0.2 | 0.0 |
| parent | typo | 0.600 | 0.800 | 0.875 | 0.704 | 0.648 | 0.875 | 0.000 (10) | 0.000 | 126 | 0.161 [+0.052, +0.277] | 0.175 | 0.0 |
