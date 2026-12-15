#!/bin/zsh
# Preostali koraci B4 (re-ingest kb_v3), B1, B2, B6 iz NEXT_STEPS.md — pokreće se iz roota projekta:
#   caffeinate -i scripts/run_pending_evals.sh 2>&1 | tee results/run_logs/pending_evals.log
# Trajanje na CPU (M-serija, 16 GB): ingest ~20 min (s kešom iz kb_v2) + 7 eval runova ~1,5 h.
# Koraci 3–4 (step11_*) koriste Groq za prevod/prepisivanje upita (internet + API kvota).
set -e
cd "$(dirname "$0")/.."
LOGDIR=results/run_logs/pending
mkdir -p $LOGDIR

# 1) B4: novi indeks s boljim čišćenjem PDF-a (preskače se ako već postoji kompletan)
if [ ! -f kb_v3/store/index_meta.json ]; then
  rm -rf kb_v3
  echo "=== INGEST kb_v3 $(date +%T)"
  EMBEDDING_DEVICE=cpu EMBED_CACHE_FROM=./kb_v2/chroma \
    venv/bin/python ingest.py --chroma-path kb_v3/chroma --parent-store-path kb_v3/store > $LOGDIR/ingest_kb_v3.log 2>&1
  echo "=== INGEST gotov $(date +%T)"
fi

V3=(--set CHROMA_PATH=./kb_v3/chroma --set PARENT_STORE_PATH=./kb_v3/store)
run() {
  local name=$2
  if [ -f results/optimization/${name}_summary.csv ]; then echo "=== SKIP $name (već urađeno)"; return; fi
  echo "=== START $name $(date +%T)"
  venv/bin/python eval.py "$@" > $LOGDIR/$name.log 2>&1
  grep -E "^\s+(naive|parent)\s" $LOGDIR/$name.log | grep -v gotovo || echo "   (nema tabele — vidi $LOGDIR/$name.log)"
  echo "=== END $name $(date +%T)"
}

# 2) B4: novi indeks na skupu iz rada (poređenje s final na kb_v2)
run --config step9_kbv3 $V3 --rag-types naive --compare final
# 3) referenca na full suite: stari (kb_v2) i novi indeks
run --config final_full --suite full --rag-types naive --variants bs en
run --config step9_kbv3_full --suite full --rag-types naive --variants bs en $V3 --compare final_full
# 4) B1: program/ciklus
run --config step10_boost_full --suite full --rag-types naive --variants bs en $V3 --set PROGRAM_FILTER=boost --compare step9_kbv3_full
run --config step10_filter_full --suite full --rag-types naive --variants bs en $V3 --set PROGRAM_FILTER=filter --compare step9_kbv3_full
# 5) B2 + B6: prevod upita i prepisivanje follow-up pitanja (LLM pozivi, Groq)
run --config step11_translate_full --suite full --rag-types naive --variants bs en $V3 --set QUERY_TRANSLATE=on --compare step9_kbv3_full
run --config step11_rewrite_full --suite full --rag-types naive --variants bs en $V3 --set QUERY_REWRITE=on --compare step9_kbv3_full
echo "=== SVE GOTOVO $(date +%T) — rezultati: results/optimization/step9_* step10_* step11_*"
