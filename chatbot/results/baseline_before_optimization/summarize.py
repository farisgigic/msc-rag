"""Sažetak baseline runova → SUMMARY.md (Hit@1/3/5, MRR, odbijanje) iz live.csv i bgem3.csv."""
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent
frames = [pd.read_csv(p) for p in sorted(OUT.glob("*.csv")) if p.stem in ("live", "bgem3")]
d = pd.concat(frames)
keys = ["kb", "variant", "correction", "rag_type", "alpha"]

ans = d[d.answerable == True]  # noqa: E712
ret = ans.groupby(keys).agg(
    n=("question_id", "size"), hit1=("hit_at_1", "mean"), hit3=("hit_at_3", "mean"),
    hit5=("hit_at_5", "mean"), MRR=("reciprocal_rank", "mean"),
    false_refusal=("fallback", "mean"), p50_s=("retrieval_time", "median"),
)
unans = d[d.answerable == False]  # noqa: E712
ref = unans.groupby(keys + ["set"]).fallback.mean().unstack("set").rename(
    columns={"base": "refusal_unans_base10", "hard_unanswerable": "refusal_unans_hard20"})
t = ret.join(ref).round(3).reset_index()
t.to_csv(OUT / "summary.csv", index=False)

lines = ["# Baseline prije optimizacije (samo retrieval)", "",
         "Generisano iz `live.csv` / `bgem3.csv` (`run_baseline.py`). Odbijanje = retrieval vratio 0 chunkova",
         "(prag RAG_SIMILARITY_THRESHOLD=0.3 na kombinovanom skoru), top_k=5. 40 odgovorljivih pitanja;",
         "neodgovorljiva: 10 iz eval_questions.json + 20 iz eval_questions_hard_unanswerable.json.", "",
         "## Glavne konfiguracije (bs, korekcija uključena; en bez korekcije)", ""]
main = t[((t.variant == "bs") & (t.correction == 1)) | ((t.variant == "en") & (t.correction == 0))
         | ((t.variant == "typo") & (t.correction == 1))]
cols = list(main.columns)
lines.append("| " + " | ".join(cols) + " |")
lines.append("|" + "---|" * len(cols))
for r in main.itertuples(index=False):
    lines.append("| " + " | ".join(str(v) for v in r) + " |")
lines += ["", "Puna tabela: `summary.csv`."]
(OUT / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
