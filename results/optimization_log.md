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

## step5_rerank — 2026-12-03 16:56

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=kb_v2/chroma`, `PARENT_STORE_PATH=kb_v2/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=30`, `PARENT_SCORE=max`, `CHUNKING (indeks)=structural`, `top_k=5`, `REFUSAL_MODE=none`, α=0.5, korekcija=on, poređenje: `step4_structural`

Korak 5 (D2 + D3): cross-encoder `BAAI/bge-reranker-v2-m3` nad 30 kandidata iz RRF → top 5 (naive: chunkovi; parent: child chunkovi, pa skor parenta = max skora djece). Reranker na CPU-u (MPS: out of memory). **Latencija p50 naive 4,8 s / parent 2,3 s** (bez rerankera ~0,11 s) — najveća cijena cijele optimizacije. **Usvojeno** zbog najvećeg dobitka (naive bs Hit@1 0,575 → 0,875). D3 (skor parenta) sam po sebi ne mijenja rang bez rerankera (max skor djece = redoslijed prvog pojavljivanja), samo skor.

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.875 | 0.925 | 0.925 | 0.896 | 0.812 | 0.925 | 0.000 (30) | 0.000 | 4798 | 0.188 [+0.069, +0.307] | 0.3 | 0.0 |
| naive | en | 0.575 | 0.750 | 0.800 | 0.674 | 0.622 | 0.800 | 0.000 (30) | 0.000 | 4825 | 0.094 [-0.007, +0.200] | 0.1 | 0.0 |
| naive | typo | 0.850 | 0.925 | 0.925 | 0.883 | 0.806 | 0.925 | 0.000 (10) | 0.000 | 4785 | 0.205 [+0.070, +0.338] | 0.275 | 0.0 |
| parent | bs | 0.800 | 0.900 | 0.900 | 0.846 | 0.756 | 0.900 | 0.000 (30) | 0.000 | 2293 | 0.16 [+0.033, +0.288] | 0.25 | 0.0 |
| parent | en | 0.650 | 0.825 | 0.825 | 0.733 | 0.679 | 0.825 | 0.000 (30) | 0.000 | 2246 | 0.02 [-0.059, +0.103] | 0.0 | 0.0 |
| parent | typo | 0.800 | 0.900 | 0.900 | 0.846 | 0.756 | 0.900 | 0.000 (10) | 0.000 | 2303 | 0.142 [+0.017, +0.268] | 0.2 | 0.0 |

## step6_refusal — 2026-12-03 16:56

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=kb_v2/chroma`, `PARENT_STORE_PATH=kb_v2/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=30`, `PARENT_SCORE=max`, `CHUNKING (indeks)=structural`, `top_k=5`, `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.009`, α=0.5, korekcija=on, poređenje: `step5_rerank`

Korak 6 (F1/F3): `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.009` — prag biran 2-fold CV (200 podjela po pitanju) kao najveći recall odbijanja uz lažno odbijanje ≤ 5 % na trening polovini (`scripts/calibrate_refusal.py --max-false-refusal 0.05`). CV procjena (test polovine, naive): bs odbijanje 0,29 / lažno 0,05; en 0,53 / 0,10; typo 0,61 / 0,05. Kriterij balansirane tačnosti dao bi prag 0,13 (bs 0,57 odbijanja uz 0,18 lažnog) — odbačeno kao preagresivno za studentsku podršku. Lažna odbijanja su pitanja gdje JE pronađen relevantan chunk (Hit@5=1), ali mu reranker daje nizak skor — prag na rerankeru je zato samo prva kapija; druga je pravilo odbijanja u promptu v2 (korak 7). Tabela ispod je deterministički izvedena iz step5_rerank (odbijeno ⇔ top_score < 0,009; odbijeno pitanje s odgovorom računa se kao promašaj) — potvrđuje se finalnim runom.

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.850 | 0.900 | 0.900 | 0.871 | 0.796 | 0.900 | 0.267 (30) | 0.025 | 4798 | -0.025 [-0.075, +0.000] | -0.025 | 0.267 |
| naive | en | 0.575 | 0.725 | 0.775 | 0.661 | 0.612 | 0.775 | 0.533 (30) | 0.100 | 4825 | -0.012 [-0.037, +0.000] | 0.0 | 0.533 |
| naive | typo | 0.850 | 0.900 | 0.900 | 0.871 | 0.796 | 0.900 | 0.600 (10) | 0.025 | 4785 | -0.012 [-0.037, +0.000] | 0.0 | 0.6 |
| parent | bs | 0.775 | 0.875 | 0.875 | 0.821 | 0.741 | 0.875 | 0.333 (30) | 0.025 | 2293 | -0.025 [-0.075, +0.000] | -0.025 | 0.333 |
| parent | en | 0.625 | 0.800 | 0.800 | 0.708 | 0.664 | 0.800 | 0.600 (30) | 0.050 | 2246 | -0.025 [-0.075, +0.000] | -0.025 | 0.6 |
| parent | typo | 0.775 | 0.875 | 0.875 | 0.821 | 0.741 | 0.875 | 0.700 (10) | 0.025 | 2303 | -0.025 [-0.075, +0.000] | -0.025 | 0.7 |

## step5b_rerank15 — 2026-12-03 17:05

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=kb_v2/chroma`, `PARENT_STORE_PATH=kb_v2/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=15`, `PARENT_SCORE=max`, `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.009`, `CHUNKING (indeks)=structural`, `top_k=5`, α=0.5, korekcija=on, poređenje: `step6_refusal`

Korak 5b: `RERANK_CANDIDATES=15` umjesto 30 (samo naive). Isti ili neznatno bolji kvalitet, latencija pretrage p50 4,8 s → 2,5 s (CPU). **Usvojeno kao default.**

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.850 | 0.900 | 0.925 | 0.877 | 0.807 | 0.925 | 0.267 (30) | 0.025 | 2528 | 0.006 [+0.000, +0.019] | 0.0 | 0.0 |
| naive | en | 0.600 | 0.725 | 0.775 | 0.674 | 0.631 | 0.775 | 0.567 (30) | 0.100 | 2570 | 0.012 [+0.000, +0.037] | 0.025 | 0.034 |
| naive | typo | 0.850 | 0.900 | 0.925 | 0.877 | 0.807 | 0.925 | 0.600 (10) | 0.025 | 2636 | 0.006 [+0.000, +0.019] | 0.0 | 0.0 |

## gen_v1_gemini (generisanje) — 2026-12-04 17:06

Model: gemini, rag: naive, postavke: `PROMPT_VERSION=v1`

Korak 7a: prompt iz rada (v1) na pretrazi iz koraka 6 (kb_v2, BGE-M3, RRF, reranker 15, prag 0,009). Model: Gemini (gemini-3.8-flash). Tačnost = auto_grade iz rada (ključne fraze na bosanskom → za EN potcijenjena, nije uporediva). Odbijanje = fallback na pretrazi ILI poruka odbijanja od LLM-a.

| var | n s odg. | tačno (auto) | lažno odbij. | n bez odg. | odbij. (bez odg.) | citat [n] | neisprav. citat | jezik OK | latencija p50 s |
|---|---|---|---|---|---|---|---|---|---|
| bs | 40 | 0.850 | 0.075 | 30 | 0.867 | 0.000 | 0.000 | 1.000 | 5.90 |
| en | 40 | 0.200 | 0.175 | 30 | 0.900 | 0.000 | 0.000 | 0.486 | 5.20 |

## gen_v2_gemini (generisanje) — 2026-12-04 17:06

Model: gemini, rag: naive, postavke: `PROMPT_VERSION=v2`

Korak 7b: prompt v2 (citati [n], čitljivi izvori 'dokument, čl. N, str. P', pravilo za razlike po ciklusu/programu, odbijanje na jeziku pitanja). **Usvojeno.** bs tačnost 0,85 → 0,90 (2 pitanja, n.s.); citati 0 % → 100 % odgovora, bez neispravnih brojeva; jezik EN odgovora 0,49 → 0,99. Od 30 pitanja bez odgovora 26 odbijeno (bs i en). Pregled 4 neodbijena (bs): H01 (TOEFL/IELTS) i H12 (ECTS prakse) IMAJU odgovor u kurikulumima pune baze — oznaka 'bez odgovora' važi samo za bazu od 6 dokumenata iz rada; U08 (pušenje) — odgovor utemeljen na zabrani pušenja iz pravilnika; H11 — bot navodi da tačan iznos nije u pravilniku. Izmišljenih odgovora u ovom uzorku nije uočeno (ručni pregled 7 odgovora, ne sistematska ocjena). Lažna odbijanja bs: P04, P22 (LLM) i P39 (prag na pretrazi).

| var | n s odg. | tačno (auto) | lažno odbij. | n bez odg. | odbij. (bez odg.) | citat [n] | neisprav. citat | jezik OK | latencija p50 s |
|---|---|---|---|---|---|---|---|---|---|
| bs | 40 | 0.900 | 0.075 | 30 | 0.867 | 1.000 | 0.000 | 1.000 | 4.96 |
| en | 40 | 0.175 | 0.200 | 30 | 0.900 | 1.000 | 0.000 | 0.986 | 4.70 |

## step8_no_correction — 2026-12-04 17:26

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=./kb_v2/chroma`, `PARENT_STORE_PATH=./kb_v2/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=15`, `PARENT_SCORE=max`, `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.009`, `CHUNKING (indeks)=structural`, `top_k=5`, `QUERY_CORRECTION_MODE=(korekcija off)`, α=0.5, korekcija=off, poređenje: `step5b_rerank15`

Korak 8a (E3): fuzzy korekcija ISKLJUČENA. Na punoj bazi (88 % engleskog teksta) stara korekcija kvari ispravne upite (`zakasnim→snimaka`, `hoće→chose`, `moram→mora`, `košta→kosa`). Bez nje: bs bolje (0,877 → 0,902), ali typo lošije (0,877 → 0,838).

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.875 | 0.925 | 0.950 | 0.902 | 0.822 | 0.950 | 0.267 (30) | 0.000 | 2786 | 0.025 [-0.025, +0.087] | 0.025 | 0.0 |
| naive | en | 0.600 | 0.725 | 0.775 | 0.674 | 0.631 | 0.775 | 0.567 (30) | 0.100 | 2974 | 0.0 [+0.000, +0.000] | 0.0 | 0.0 |
| naive | typo | 0.825 | 0.850 | 0.850 | 0.838 | 0.744 | 0.850 | 0.900 (10) | 0.050 | 2739 | -0.04 [-0.152, +0.069] | -0.025 | 0.3 |

## step8_correction_conservative — 2026-12-04 17:26

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=./kb_v2/chroma`, `PARENT_STORE_PATH=./kb_v2/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=15`, `PARENT_SCORE=max`, `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.009`, `CHUNKING (indeks)=structural`, `top_k=5`, `QUERY_CORRECTION_MODE=conservative`, α=0.5, korekcija=on, poređenje: `step5b_rerank15`

Korak 8b (E3): `QUERY_CORRECTION_MODE=conservative` — bez permutacijskog scorera, zamjena ne smije biti kraća od riječi, ne dira riječ čija BM25 osnova postoji u vokabularu (`legacy` = rad). Najbolje od tri varijante: bs 0,902 i typo 0,902, lažno odbijanje 0. **Usvojeno.** (EN se ne ispravlja zbog LANG_ROUTING.)

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.875 | 0.925 | 0.950 | 0.902 | 0.822 | 0.950 | 0.267 (30) | 0.000 | 2838 | 0.025 [-0.025, +0.087] | 0.025 | 0.0 |
| naive | en | 0.600 | 0.725 | 0.775 | 0.674 | 0.631 | 0.775 | 0.567 (30) | 0.100 | 2599 | 0.0 [+0.000, +0.000] | 0.0 | 0.0 |
| naive | typo | 0.875 | 0.925 | 0.950 | 0.902 | 0.822 | 0.950 | 0.800 (10) | 0.000 | 2642 | 0.025 [-0.025, +0.087] | 0.025 | 0.2 |

## final — 2026-12-05 12:24

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=./kb_v2/chroma`, `PARENT_STORE_PATH=./kb_v2/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=15`, `PARENT_SCORE=max`, `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.009`, `QUERY_CORRECTION_MODE=conservative`, `CHUNKING (indeks)=structural`, `top_k=5`, α=0.5, korekcija=on, poređenje: `baseline_minilm`

FINALNA konfiguracija (svi defaulti iz .env / koda). Poređenje s baselineom (MiniLM, puna baza, kod iz rada).

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.875 | 0.925 | 0.950 | 0.902 | 0.822 | 0.950 | 0.267 (30) | 0.000 | 2618 | 0.595 [+0.462, +0.728] | 0.65 | 0.267 |
| naive | en | 0.600 | 0.725 | 0.775 | 0.674 | 0.631 | 0.775 | 0.567 (30) | 0.100 | 2417 | 0.674 [+0.542, +0.800] | 0.6 | 0.567 |
| naive | typo | 0.875 | 0.925 | 0.950 | 0.902 | 0.822 | 0.950 | 0.800 (10) | 0.000 | 4235 | 0.582 [+0.453, +0.713] | 0.65 | 0.8 |
| parent | bs | 0.750 | 0.875 | 0.900 | 0.809 | 0.728 | 0.900 | 0.367 (30) | 0.025 | 1234 | 0.464 [+0.333, +0.593] | 0.475 | 0.367 |
| parent | en | 0.650 | 0.800 | 0.800 | 0.721 | 0.676 | 0.800 | 0.600 (30) | 0.050 | 1214 | 0.721 [+0.588, +0.842] | 0.65 | 0.6 |
| parent | typo | 0.750 | 0.875 | 0.900 | 0.809 | 0.728 | 0.900 | 0.900 (10) | 0.025 | 1237 | 0.483 [+0.349, +0.613] | 0.5 | 0.9 |

Napomena uz `final`: p95 latencija (~1.000 s) je artefakt — računar je tokom runa prešao u sleep.
Latencija je ponovo izmjerena (`final_latency`, bs pitanja, `caffeinate`): naive p50 2,53 s / p95 3,52 s,
parent p50 1,20 s / p95 1,34 s. Kvalitetne metrike oba runa su identične (pretraga je deterministička).


## Sažetak: baseline vs. finalno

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

Napomena: `kb_full/` (indeksi koraka 1–3) obrisan nakon izgradnje kb_v2 (odobreno u fazi 1); koraci 1–3 i `results/baseline_before_optimization/run_baseline.py --kb bgem3` mogu se ponoviti nakon `python scripts/thesis/run_multilingual_retrieval.py --model bgem3 --build --kb kb_full --html` (i `kb_full/data` symlinkova na data/).

## final_full (suite full) — 2026-12-05 23:22

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=./kb_v2/chroma`, `PARENT_STORE_PATH=./kb_v2/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=15`, `PARENT_SCORE=max`, `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.009`, `QUERY_CORRECTION_MODE=conservative`, `CHUNKING (indeks)=structural (v1)`, `top_k=5`, α=0.5, korekcija=on

Referenca na proširenom skupu (`--suite full`, 149 pitanja: rad + izmjene oznaka za punu bazu + NACRTI kurikulumi i v2 — nisu ručno provjereni). Trenutna konfiguracija (kb_v2). Po skupu (bs/en MRR): pitanja iz rada 0,904/0,682; kurikulumi 0,706/0,932; v2 0,638/0,627. Odbijanje: kurikulumska pitanja bez odgovora 0 %, teška 0 % (bs) — prag je kalibrisan samo na pravilnicima.

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.704 | 0.778 | 0.833 | 0.751 | 0.713 | 0.784 | 0.244 (41) | 0.009 | 2318 |   |  |  |
| naive | en | 0.639 | 0.769 | 0.806 | 0.710 | 0.685 | 0.752 | 0.488 (41) | 0.046 | 2316 |   |  |  |

## step9_kbv3 — 2026-12-05 23:22

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=./kb_v3/chroma`, `PARENT_STORE_PATH=./kb_v3/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=15`, `PARENT_SCORE=max`, `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.009`, `QUERY_CORRECTION_MODE=conservative`, `CHUNKING (indeks)=structural (PDF_CLEANUP=v2)`, `top_k=5`, α=0.5, korekcija=on, poređenje: `final`

Korak 9 (B4): re-ingest `PDF_CLEANUP=v2` (sekcije sa zagradama u naslovu, TOC bez tabela predmeta, spajanje rastavljenih riječi preko bigrama; ingest s `EMBED_CACHE_FROM=./kb_v2/chroma` — 65 % vektora preuzeto, 14 min). Skup iz rada, naive.

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.875 | 0.925 | 0.925 | 0.896 | 0.812 | 0.925 | 0.267 (30) | 0.000 | 2365 | -0.006 [-0.019, +0.000] | 0.0 | 0.0 |
| naive | en | 0.575 | 0.700 | 0.725 | 0.640 | 0.603 | 0.725 | 0.600 (30) | 0.150 | 2366 | -0.034 [-0.097, +0.011] | -0.025 | 0.033 |
| naive | typo | 0.850 | 0.900 | 0.900 | 0.871 | 0.787 | 0.900 | 0.800 (10) | 0.000 | 2341 | -0.031 [-0.087, +0.000] | -0.025 | 0.0 |

## step9_kbv3_full (suite full) — 2026-12-05 23:22

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=./kb_v3/chroma`, `PARENT_STORE_PATH=./kb_v3/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=15`, `PARENT_SCORE=max`, `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.009`, `QUERY_CORRECTION_MODE=conservative`, `CHUNKING (indeks)=structural (PDF_CLEANUP=v2)`, `top_k=5`, α=0.5, korekcija=on, poređenje: `final_full`

Korak 9 (B4), prošireni skup. bs isto (0,750 vs 0,751), en značajno lošije (−0,027, CI [−0,060, −0,001]). **NIJE usvojeno** — indeks ostaje kb_v2; novo čišćenje je iza prekidača `PDF_CLEANUP=v2` (default v1 reprodukuje kb_v2 chunk-po-chunk, provjereno). Vjerovatni uzrok: promijenjena zaglavlja/sekcije mijenjaju tekst koji se embeduje za EN upite (samo vektorska grana).

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.713 | 0.778 | 0.806 | 0.750 | 0.716 | 0.770 | 0.244 (41) | 0.009 | 2353 | -0.0 [-0.013, +0.016] | 0.009 | 0.0 |
| naive | en | 0.611 | 0.759 | 0.778 | 0.683 | 0.670 | 0.728 | 0.512 (41) | 0.074 | 2374 | -0.027 [-0.060, -0.001] | -0.028 | 0.024 |

## step10_boost_full (suite full) — 2026-12-05 23:50

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=./kb_v2/chroma`, `PARENT_STORE_PATH=./kb_v2/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=15`, `PARENT_SCORE=max`, `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.009`, `QUERY_CORRECTION_MODE=conservative`, `CHUNKING (indeks)=structural (v1)`, `top_k=5`, `PROGRAM_FILTER=boost`, α=0.5, korekcija=on, poređenje: `final_full`

Korak 10a (B1): `PROGRAM_FILTER=boost` — program/ciklus iz upita (`text_utils.detect_scope`), u kandidate se dodaju chunkovi tog programa/ciklusa (Chroma filter po metapodacima + BM25). bs značajno lošije (−0,025, CI [−0,056, −0,002]): dodatni kandidati istiskuju relevantne (P35, M02, K03). **NIJE usvojeno.**

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.676 | 0.759 | 0.806 | 0.726 | 0.694 | 0.765 | 0.244 (41) | 0.009 | 2442 | -0.025 [-0.056, -0.002] | -0.028 | 0.0 |
| naive | en | 0.648 | 0.759 | 0.806 | 0.710 | 0.691 | 0.761 | 0.488 (41) | 0.046 | 2457 | -0.001 [-0.031, +0.029] | 0.009 | 0.0 |

## step10_filter_full (suite full) — 2026-12-05 23:50

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=./kb_v2/chroma`, `PARENT_STORE_PATH=./kb_v2/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=15`, `PARENT_SCORE=max`, `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.009`, `QUERY_CORRECTION_MODE=conservative`, `CHUNKING (indeks)=structural (v1)`, `top_k=5`, `PROGRAM_FILTER=filter`, α=0.5, korekcija=on, poređenje: `final_full`

Korak 10b (B1): `PROGRAM_FILTER=filter` — boost + izbacivanje kurikuluma drugih programa i dokumenata drugog ciklusa. Neutralno (bs −0,005, en +0,010; oba n.s.); popravlja K13, P23, K28, ali kvari P35, P29, E10, E11 (pogrešno izbačen ciklus). **NIJE usvojeno** (nema dobitka, dodaje složenost); ostaje dostupno kao prekidač.

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.704 | 0.759 | 0.824 | 0.745 | 0.711 | 0.779 | 0.244 (41) | 0.009 | 2527 | -0.005 [-0.033, +0.018] | 0.0 | 0.0 |
| naive | en | 0.676 | 0.750 | 0.796 | 0.721 | 0.699 | 0.752 | 0.488 (41) | 0.056 | 2476 | 0.01 [-0.024, +0.045] | 0.037 | 0.0 |

## step11_translate_full (suite full) — 2026-12-06 00:12

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=./kb_v2/chroma`, `PARENT_STORE_PATH=./kb_v2/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=15`, `PARENT_SCORE=max`, `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.009`, `QUERY_CORRECTION_MODE=conservative`, `CHUNKING (indeks)=structural (v1)`, `top_k=5`, `QUERY_TRANSLATE=on`, α=0.5, korekcija=on, poređenje: `final_full`

Korak 11a (B2): `QUERY_TRANSLATE=on` — bs upit se LLM-om (Groq) prevodi na engleski, oba upita kroz pretragu, spajanje RRF-om. bs +0,004 (CI [−0,010, +0,026], n.s.); kurikulumi bs 0,706 → 0,739; cijena +0,75 s p50 i 1 LLM poziv po bs upitu. **NIJE usvojeno** (dobitak ne opravdava latenciju i zavisnost od API-ja).

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.713 | 0.778 | 0.824 | 0.755 | 0.721 | 0.784 | 0.244 (41) | 0.009 | 3076 | 0.004 [-0.010, +0.026] | 0.009 | 0.0 |
| naive | en | 0.639 | 0.769 | 0.806 | 0.710 | 0.685 | 0.752 | 0.488 (41) | 0.046 | 2426 | 0.0 [+0.000, +0.000] | 0.0 | 0.0 |

## step11_rewrite_full (suite full) — 2026-12-06 00:12

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=./kb_v2/chroma`, `PARENT_STORE_PATH=./kb_v2/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=15`, `PARENT_SCORE=max`, `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.009`, `QUERY_CORRECTION_MODE=conservative`, `CHUNKING (indeks)=structural (v1)`, `top_k=5`, `QUERY_REWRITE=on`, α=0.5, korekcija=on, poređenje: `final_full`

Korak 11b (B6): `QUERY_REWRITE=on` — follow-up pitanje + zadnje 4 poruke → samostalno pitanje (LLM), samo kad postoji historija. Follow-up pitanja (F01–F10, nacrt): bs Hit@1 0,2 → 0,8, en 0,1 → 0,4; ostala pitanja identična (bez historije nema LLM poziva). **Usvojeno** (default on; `app.py` šalje historiju razgovora).

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.759 | 0.833 | 0.889 | 0.806 | 0.771 | 0.844 | 0.244 (41) | 0.000 | 2364 | 0.056 [+0.019, +0.102] | 0.056 | 0.0 |
| naive | en | 0.667 | 0.806 | 0.843 | 0.743 | 0.723 | 0.789 | 0.488 (41) | 0.056 | 2347 | 0.032 [+0.000, +0.074] | 0.028 | 0.0 |

## step13_refusal_full (B3) — 2026-12-06 00:25

Rekalibracija praga odbijanja na proširenom skupu (`cal_full`: `--suite full`, naive, bs+en, `REFUSAL_MODE=none`,
s usvojenim `QUERY_REWRITE=on`): `scripts/calibrate_refusal.py --config cal_full --max-false-refusal 0.05`.
Medijan izabranih pragova **0,016** (IQR [0,013, 0,020]); 2-fold CV (200 podjela po pitanju), test polovine:
bs odbijanje 0,367 / lažno 0,021 / preciznost odbijanja 0,893; en 0,539 / 0,092 / 0,701.
Za poređenje, stari prag 0,009 na istom skupu: bs odbijanje ~0,24. **Usvojeno** (`REFUSAL_THRESHOLD=0.016`).
Ograda: skup sadrži NACRTE pitanja (kurikulumi, v2) koji nisu ručno provjereni — ponoviti kalibraciju nakon provjere.
Kurikulumska i teška pitanja bez odgovora se i dalje slabo odbijaju na pretrazi (0,22–0,25 uz prag 0,02) —
dio posla preuzima pravilo odbijanja u promptu v2 (mjeri se u generacijskom evalu).

## step12_rerank256 — 2026-12-06 00:30

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=./kb_v2/chroma`, `EMBEDDING_MODEL=BAAI/bge-m3`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=15`, `RERANK_MAX_LENGTH=256`, `REFUSAL_THRESHOLD=0.016`, `QUERY_REWRITE=on`, α=0.5, korekcija=on, poređenje: `final`

Korak 12 (B5): `RERANK_MAX_LENGTH=256` umjesto 512 (skup iz rada, naive). Latencija p50 2,4 s → 1,8 s, ali kvalitet pada (typo MRR −0,05, CI [−0,110, −0,004]; bs −0,04, en −0,043). **NIJE usvojeno.** (Poređenje s `final` uključuje i novi prag 0,016 — lažnih odbijanja na bs nema, pa je pad od rerankera.) Drugi dio B5 — zagrijavanje modela pri startu `app.py` — usvojen (ne utiče na kvalitet; prvi upit ne čeka ~10 s učitavanja).

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.825 | 0.875 | 0.925 | 0.862 | 0.775 | 0.925 | 0.333 (30) | 0.000 | 1769 | -0.04 [-0.090, +0.000] | -0.05 | 0.066 |
| naive | en | 0.550 | 0.725 | 0.750 | 0.631 | 0.578 | 0.750 | 0.600 (30) | 0.050 | 1761 | -0.043 [-0.140, +0.053] | -0.05 | 0.033 |
| naive | typo | 0.825 | 0.850 | 0.925 | 0.852 | 0.767 | 0.925 | 0.900 (10) | 0.000 | 1765 | -0.05 [-0.110, -0.004] | -0.05 | 0.1 |

## final_v2 — 2026-12-06 00:42

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=./kb_v2/chroma`, `PARENT_STORE_PATH=./kb_v2/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=15`, `PARENT_SCORE=max`, `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.016`, `QUERY_CORRECTION_MODE=conservative`, `CHUNKING (indeks)=structural`, `top_k=5`, α=0.5, korekcija=on, poređenje: `final`

FINALNA konfiguracija v2 (svi usvojeni defaulti: kb_v2, QUERY_REWRITE=on, REFUSAL_THRESHOLD=0.016). Skup iz rada.

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.850 | 0.900 | 0.925 | 0.877 | 0.797 | 0.925 | 0.433 (30) | 0.025 | 2351 | -0.025 [-0.075, +0.000] | -0.025 | 0.166 |
| naive | en | 0.600 | 0.725 | 0.775 | 0.674 | 0.631 | 0.775 | 0.667 (30) | 0.100 | 2340 | 0.0 [+0.000, +0.000] | 0.0 | 0.1 |
| naive | typo | 0.825 | 0.875 | 0.900 | 0.852 | 0.782 | 0.900 | 0.900 (10) | 0.050 | 2348 | -0.05 [-0.125, +0.000] | -0.05 | 0.1 |
| parent | bs | 0.725 | 0.825 | 0.850 | 0.772 | 0.697 | 0.850 | 0.467 (30) | 0.075 | 1132 | -0.038 [-0.100, +0.000] | -0.025 | 0.1 |
| parent | en | 0.650 | 0.775 | 0.775 | 0.708 | 0.660 | 0.775 | 0.700 (30) | 0.125 | 1097 | -0.012 [-0.037, +0.000] | 0.0 | 0.1 |
| parent | typo | 0.700 | 0.800 | 0.825 | 0.747 | 0.672 | 0.825 | 0.900 (10) | 0.100 | 1151 | -0.062 [-0.150, +0.000] | -0.05 | 0.0 |

## final_v2_full — 2026-12-06 00:53

Postavke: `RAG_PROFILE=current`, `CHROMA_PATH=./kb_v2/chroma`, `PARENT_STORE_PATH=./kb_v2/store`, `EMBEDDING_MODEL=BAAI/bge-m3`, `BM25_TOKENIZER=stemmed`, `FUSION=rrf`, `LANG_ROUTING=on`, `RERANKER=bge-v2-m3`, `RERANK_CANDIDATES=15`, `PARENT_SCORE=max`, `REFUSAL_MODE=reranker_threshold`, `REFUSAL_THRESHOLD=0.016`, `QUERY_CORRECTION_MODE=conservative`, `CHUNKING (indeks)=structural`, `top_k=5`, α=0.5, korekcija=on, poređenje: `final_full`

FINALNA konfiguracija v2, prošireni skup (sadrži NACRTE pitanja).

| rag | var | Hit@1 | Hit@3 | Hit@5 | MRR | nDCG@5 | R@5 | odbij. (bez odg.) | lažno odbij. | p50 ms | ΔMRR [95 % CI] | ΔHit@1 | Δodbij. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| naive | bs | 0.741 | 0.815 | 0.870 | 0.788 | 0.752 | 0.826 | 0.390 (41) | 0.019 | 2330 | 0.037 [-0.009, +0.093] | 0.037 | 0.146 |
| naive | en | 0.648 | 0.778 | 0.815 | 0.720 | 0.695 | 0.761 | 0.537 (41) | 0.074 | 2333 | 0.009 [-0.028, +0.051] | 0.009 | 0.049 |

## Provjera aplikacije kraj-do-kraja — 2026-12-06 01:30

`app.respond()` (isti poziv kao iz Gradio UI-ja, Groq, Naive RAG) na razgovoru od 4 pitanja + UI na portu 7861.
Nađene i ispravljene greške koje retrieval eval nije mogao uhvatiti:
1. **QUERY_REWRITE je prepisivao i samostalna pitanja** kad postoji historija, uz izmišljen kontekst
   ("How many points…" → "…of Civil Engineering, specifically the Structural Analysis course" → pogrešno odbijanje).
   U evalu su historiju imala samo follow-up pitanja, pa se to nije vidjelo. Ispravka: prepisuje se samo ako
   `text_utils.is_followup()` (početni marker "A…/And…/What about…" ili pokazna zamjenica "taj predmet/that course");
   na eval setu: 10/10 follow-up pitanja uhvaćeno (bs i en), 0/278 samostalnih lažno označeno. Prompt dopunjen:
   "dodaj samo ono što je rečeno, ništa ne izmišljaj; samostalno pitanje vrati nepromijenjeno".
   Brojke iz `step11_rewrite_full` / `final_v2_full` ostaju važeće (follow-up pitanja prolaze provjeru, ostala nisu ni ranije imala historiju).
2. **Groq (gpt-oss) odgovara na bosanskom na engleska pitanja** uz bosanske izvore → u poruku se eksplicitno dodaje
   jezik odgovora (iz `detect_language`). Nakon ispravke EN pitanje dobija EN odgovor.
3. **gpt-oss citira formatom `【1†L1-L5】`** umjesto `[1]` → normalizacija u `[n]` nakon generisanja.
4. **Uz LLM odbijanje UI je prikazivao listu izvora** → sakriva se kad odgovor odgovara `REFUSAL_RE` (app.py, cli.py).
Uočeno, nije ispravljeno: model povremeno pogriješi detalj u inače tačnom odgovoru (npr. "najniža prolazna ocjena 5 (F)"
uz tačnih 55 bodova) — potrebna ljudska ocjena (C2). `RAG_PROFILE=paper` ponovo provjeren: identičan `baseline_minilm`.

Generisanje na Groq-u (`gen_final_groq`, suite full) prekinuto na zahtjev nakon 14/298 odgovora (Groq 429 limit po minuti
usporava na ~3–4 pitanja/min); nastavak istom komandom preskače urađeno — vidi NEXT_STEPS.md.
