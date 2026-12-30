# Deploy plan: optimised RAG pipeline (v5)

Prepared 2026-12-29. **Deployed 2026-12-30** (image `v5`, plan B3).

**Change after deploy:** the reranker made every search take ~2 min on the B3 CPU (one cross-encoder pass over
15 × 512 tokens; ~2 s on the Mac), so requests hit Azure's 230 s gateway timeout (504) and a restart exceeded the
600 s start limit. Azure now runs with the app settings `RERANKER=none` and `OMP_NUM_THREADS=4`
(also `MKL_NUM_THREADS=4`, `TOKENIZERS_PARALLELISM=false`). Retrieval-only Hit@5 on the same 120 answerable
questions: 0.86 without the reranker vs 0.89 with it (v4: 0.55); search ≈0.2 s per question on the Mac.
Without the reranker, refusals are decided by the LLM only (no reranker threshold).

## What changes

| | v4 (now on Azure) | v5 (this plan) |
|---|---|---|
| Profile | `RAG_PROFILE=paper` | `RAG_PROFILE=current` (chatbot/'s optimised pipeline) |
| Embeddings | all-MiniLM-L6-v2 (English only) | BAAI/bge-m3 (multilingual) |
| Index | `kb/chroma_db` + `kb/parent_docs_store`, 10,337 fixed chunks | `kb/chroma_bgem3` + `kb/store_bgem3`, 6,210 structural chunks |
| BM25 | stemmed (Azure app setting) | stemmed |
| Fusion | weighted min-max | RRF |
| Reranker | none | bge-reranker-v2-m3 (15 candidates → top 5) |
| Refusal | LLM only | reranker score < 0.016, then LLM |
| Prompt | v1 | v2 (citations [n], cycle differences, answer language) |
| Follow-up questions | no history | rewritten from the last 2 turns of the chat |
| Second (uncertain) pass | only when chunks were retrieved | also after a refusal by the reranker threshold |
| RAM per worker | ~0.9 GB | **~4.5 GB** |

A new migration (`0005_rewritten_query`) adds `interactions.rewritten_query`; the container runs
`alembic upgrade head` at start. The configuration id changes by itself (e.g.
`naive-a050-gemini-fcc-unc12-stem-bgem3-rr-kb<hash>`), so pilot data from v4 and v5 stay separate.

Evaluation results (`tools/eval_pilot.py`, before vs after): see the "Results" section at the end.

## Before you start

- Docker Desktop running, `az login` done (subscription "Azure subscription 1").
- `webapp1/kb/chroma_bgem3` and `webapp1/kb/store_bgem3/index_meta.json` exist (not in git; built on
  2026-12-29). To rebuild: `PYTHONHASHSEED=0 chatbot/venv/bin/python webapp1/tools/sync_ibu_docs.py --force-ingest`.
- Decide whether to commit first (deploy.sh marks the image revision `-dirty` otherwise).
- Do not deploy in the middle of a pilot phase: the configuration id changes.

## Cost

The subscription is a **Free Trial with the spending limit on**: a bigger plan uses trial credit, the card is not
charged. B3 costs roughly 4× B1 per hour. When the trial credit runs out or the trial ends, Azure disables the
subscription (the app stops) unless it is upgraded to pay-as-you-go — check the remaining credit in the Azure portal
(Cost Management → Credits) before you scale up.

## Steps

All commands from the project root (`magistarski/`).

**1. Tests (≈1 min)**

```bash
PYTHONHASHSEED=0 chatbot/venv/bin/python -m pytest webapp1/tests -q
```

**2. Scale the plan to B3 (7 GB RAM, 4 cores)**. v5 does not start on B1 (1.75 GB).

```bash
az appservice plan update -g ibu-pilot -n ibu-rag-pilot-plan --sku B3
az appservice plan show -g ibu-pilot -n ibu-rag-pilot-plan --query sku.name -o tsv   # → B3
```

If the trial quota refuses B3, try `--sku P1v3` (8 GB), or see "Fallback without the reranker" below.

**3. Build, push and switch (≈20–30 min; the image is ~6 GB because of both models)**

```bash
./webapp1/deploy.sh v5
```

The script runs the tests again, builds for linux/amd64, pushes to `ibupilotacr`, switches the web app to `v5`
and waits for `/healthz`. The first start loads bge-m3 and the reranker (2–5 min);
`WEBSITES_CONTAINER_START_TIME_LIMIT` is already 600 s.

**4. Check**

```bash
curl -s https://ibu-rag-pilot.azurewebsites.net/healthz        # "ok":true and "chat":true
az webapp log tail -g ibu-pilot -n ibu-rag-pilot | grep -i "Pilot configuration"   # …-bgem3-rr-kb…
```

Then in the browser (admin account), ask at least:
- `Koliko ima pauze izmedju predavanja?` → answer from Pravila studiranja (prvi ciklus), čl. 9
- `koji su predmeti u prvom semestru informacionih tehnologija prvog ciklusa` → IT curriculum, semester 1
- `Koliko traje jedan čas?` then in the same chat `A na masteru?` → the second answer is about the second cycle
- an English question → English answer with English sources

Response time should be about 3–6 s (reranker on CPU). If it is much slower, check CPU in the portal.

## Rollback

```bash
./webapp1/deploy.sh --rollback v4
az appservice plan update -g ibu-pilot -n ibu-rag-pilot-plan --sku B1
```

v4 ignores the new `rewritten_query` column, so the database does not need to be downgraded.

## Fallback without the reranker (if a bigger plan is not possible)

bge-m3 alone needs ~2.3 GB, which is still too much for B1; B2 (3.5 GB) fits. Add the app setting and deploy the
same image:

```bash
az webapp config appsettings set -g ibu-pilot -n ibu-rag-pilot --settings RERANKER=none
```

The configuration id then ends in `-bgem3-kb…` (no `-rr`). Without the reranker the refusal falls back to the LLM
only; quality is between v4 and full v5 (not measured on webapp1/kb — run `tools/eval_pilot.py` with
`RERANKER=none` first). To avoid downloading the unused reranker, remove `CrossEncoder(...)` from the Dockerfile's
download line.

## Results

`tools/eval_pilot.py`, Gemini, 2026-12-29: 50 questions × 3 variants (formal, typo, plain) + 8 real pilot questions.
0 errors. Before = the configuration on Azure now (v4: MiniLM, stemmed BM25),
`eval_results/naive-a050-gemini-fcc-unc12-stem-kb5665a9.json`; after = v5,
`eval_results/naive-a050-gemini-fcc-unc12-stem-bgem3-rr-kb341557.json`.

Answerable questions (120):

| | v4 | v5 |
|---|---|---|
| Hit@5 (right document among the 5 retrieved) | 0.55 | **0.89** |
| Strict prompt refused | 0.41 | **0.11** |
| Final answer is a refusal (after the estimate pass) | 0.17 | **0.05** |
| Answers that needed a labelled estimate | 0.23 | 0.06 |
| Key-phrase coverage of answers | 0.78 | **0.93** |

Unanswerable questions (30): final refusal 0.80 → 0.73. The extra estimates are for U05 (printing prices),
U08 (smoking on campus) and U10 (lockers): each cites a real related rule (library rulebook, student ethics code)
and is labelled as an estimate, because the current KB contains documents the paper's question set did not have.

Real pilot questions: 6/8 answered (v4: 5/8). Still refused: "hocu na biro a redovan sam student sta sad" (not in
any document) and the master scholarship / part-time question (only general scholarship rules in the KB).

Latency: 3.1 s → 8.9 s per question in this run, measured on the Mac with 3 questions in parallel competing for the
CPU (the reranker runs 2–3 times per question). A single user on B3 should see roughly 4–6 s; check after deploy.

Known small issue: the conservative typo correction still changes a few correct words
("vidjeti" → "vijesti", "teretanu" → "tretmanu", "tice" → "stiće"). It did not cause errors in this run, but it
is worth a later fix in `chatbot/query_processor.py` (not part of v5).
