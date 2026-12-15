# Rezultati eksperimenata

## Eksperiment A — hibridna pretraga (RQ1)

Pitanja s odgovorom u bazi: n = 40

| rag_type | alpha | hit_at_1 | hit_at_3 | hit_at_5 | MRR |
|---|---|---|---|---|---|
| naive | 0.000 | 0.750 | 0.875 | 0.950 | 0.823 |
| naive | 0.250 | 0.750 | 0.950 | 0.950 | 0.837 |
| naive | 0.500 | 0.750 | 0.925 | 0.950 | 0.840 |
| naive | 0.750 | 0.800 | 0.900 | 0.900 | 0.850 |
| naive | 1.000 | 0.500 | 0.775 | 0.825 | 0.637 |
| parent | 0.000 | 0.750 | 0.850 | 0.925 | 0.815 |
| parent | 0.250 | 0.750 | 0.925 | 0.950 | 0.827 |
| parent | 0.500 | 0.775 | 0.925 | 0.950 | 0.844 |
| parent | 0.750 | 0.825 | 0.900 | 0.900 | 0.858 |
| parent | 1.000 | 0.500 | 0.775 | 0.825 | 0.637 |

**naive** — Friedman (RR preko α): χ² = 16.36, p = 0.003

- α=0.5 vs α=0.0: Δ MRR = +0.017, p_Holm = 1.000
- α=0.5 vs α=0.25: Δ MRR = +0.002, p_Holm = 1.000
- α=0.5 vs α=0.75: Δ MRR = -0.010, p_Holm = 1.000
- α=0.5 vs α=1.0: Δ MRR = +0.202, p_Holm = 0.062

**parent** — Friedman (RR preko α): χ² = 14.95, p = 0.005

- α=0.5 vs α=0.0: Δ MRR = +0.029, p_Holm = 0.880
- α=0.5 vs α=0.25: Δ MRR = +0.017, p_Holm = 1.000
- α=0.5 vs α=0.75: Δ MRR = -0.015, p_Holm = 1.000
- α=0.5 vs α=1.0: Δ MRR = +0.206, p_Holm = 0.084

Naive vs Parent-Document (Wilcoxon, RR):

- α=0.0: MRR naive 0.823 vs parent 0.815, Wilcoxon p = 0.180
- α=0.25: MRR naive 0.837 vs parent 0.827, Wilcoxon p = 0.180
- α=0.5: MRR naive 0.840 vs parent 0.844, Wilcoxon p = 0.705
- α=0.75: MRR naive 0.850 vs parent 0.858, Wilcoxon p = 0.655
- α=1.0: MRR naive 0.637 vs parent 0.637, Wilcoxon p = 1.000

Udio pravilno odbijenih pitanja bez odgovora (fallback na nivou pretrage):

| rag_type | alpha | fallback |
|---|---|---|
| naive | 0.000 | 0.000 |
| naive | 0.250 | 0.000 |
| naive | 0.500 | 0.000 |
| naive | 0.750 | 0.000 |
| naive | 1.000 | 0.000 |
| parent | 0.000 | 0.000 |
| parent | 0.250 | 0.000 |
| parent | 0.500 | 0.000 |
| parent | 0.750 | 0.000 |
| parent | 1.000 | 0.000 |

## Eksperiment B — fuzzy korekcija upita s tipfelerima

| varijanta | hit_at_1 | hit_at_5 | reciprocal_rank |
|---|---|---|---|
| S korekcijom | 0.725 | 0.950 | 0.811 |
| Bez korekcije | 0.400 | 0.825 | 0.582 |

- Wilcoxon (RR): p = < 0.001
- McNemar (Hit@1): 13 vs 0 neusklađenih parova, p = < 0.001
- McNemar (Hit@5): 5 vs 0 neusklađenih parova, p = 0.062

Upita u kojima je korekcija nešto promijenila: 50/50

## Eksperiment C — bosanski vs engleski upiti (RQ3)

| varijanta | hit_at_1 | hit_at_5 | reciprocal_rank |
|---|---|---|---|
| Bosanski | 0.750 | 0.950 | 0.840 |
| Engleski | 0.125 | 0.375 | 0.215 |

- Wilcoxon (RR): p = < 0.001
- McNemar (Hit@1): 25 vs 0 neusklađenih parova, p = < 0.001
- McNemar (Hit@5): 24 vs 1 neusklađenih parova, p = < 0.001

## Eksperiment D — poređenje modela (RQ2)

Ukupno poziva: 204, grešaka (isključene iz analize): 4

Izvor broja tokena (api = usage_metadata iz API-ja):

| model | api |
|---|---|
| openai/gpt-oss-120b | 200 |

| model | n | latency_median | latency_iqr | generation_median | tps_median | prompt_tokens_mean | completion_tokens_mean |
|---|---|---|---|---|---|---|---|
| openai/gpt-oss-120b | 150 | 1.18 | 0.84 | 1.15 | 57.04 | 877.95 | 79.65 |

## LLM ocjene odgovora (NEPOTVRĐENE — služe kao pomoć, ne kao rezultat)

| model | variant | answerable | correct | partial | refused |
|---|---|---|---|---|---|
| openai/gpt-oss-120b | bs | False | 10 | 0 | 0 |
| openai/gpt-oss-120b | bs | True | 36 | 2 | 2 |
| openai/gpt-oss-120b | en | False | 10 | 0 | 0 |
| openai/gpt-oss-120b | en | True | 15 | 0 | 25 |

## Ručna ocjena odgovora

Još nema ocjena u `results/grading_sheet.csv` (kolona `grade`: correct / partial / incorrect / refused).
