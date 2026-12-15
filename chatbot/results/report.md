# Rezultati eksperimenata

## Eksperiment A — hibridna pretraga (RQ1)

Pitanja s odgovorom u bazi: n = 40

| rag_type | alpha | hit_at_1 | hit_at_3 | hit_at_5 | MRR |
|---|---|---|---|---|---|
| naive | 0.000 | 0.300 | 0.450 | 0.575 | 0.394 |
| naive | 0.250 | 0.325 | 0.450 | 0.625 | 0.425 |
| naive | 0.500 | 0.325 | 0.475 | 0.525 | 0.403 |
| naive | 0.750 | 0.300 | 0.425 | 0.475 | 0.367 |
| naive | 1.000 | 0.100 | 0.275 | 0.275 | 0.175 |
| parent | 0.000 | 0.325 | 0.550 | 0.650 | 0.449 |
| parent | 0.250 | 0.350 | 0.575 | 0.625 | 0.467 |
| parent | 0.500 | 0.325 | 0.525 | 0.650 | 0.447 |
| parent | 0.750 | 0.325 | 0.500 | 0.600 | 0.433 |
| parent | 1.000 | 0.250 | 0.375 | 0.450 | 0.316 |

**naive** — Friedman (RR preko α): χ² = 16.69, p = 0.002

- α=0.5 vs α=0.0: Δ MRR = +0.009, p_Holm = 1.000
- α=0.5 vs α=0.25: Δ MRR = -0.022, p_Holm = 1.000
- α=0.5 vs α=0.75: Δ MRR = +0.036, p_Holm = 0.813
- α=0.5 vs α=1.0: Δ MRR = +0.228, p_Holm = 0.016

**parent** — Friedman (RR preko α): χ² = 7.85, p = 0.097

- α=0.5 vs α=0.0: Δ MRR = -0.002, p_Holm = 1.000
- α=0.5 vs α=0.25: Δ MRR = -0.020, p_Holm = 1.000
- α=0.5 vs α=0.75: Δ MRR = +0.014, p_Holm = 1.000
- α=0.5 vs α=1.0: Δ MRR = +0.131, p_Holm = 0.381

Naive vs Parent-Document (Wilcoxon, RR):

- α=0.0: MRR naive 0.394 vs parent 0.449, Wilcoxon p = 0.247
- α=0.25: MRR naive 0.425 vs parent 0.467, Wilcoxon p = 0.318
- α=0.5: MRR naive 0.403 vs parent 0.447, Wilcoxon p = 0.413
- α=0.75: MRR naive 0.367 vs parent 0.433, Wilcoxon p = 0.247
- α=1.0: MRR naive 0.175 vs parent 0.316, Wilcoxon p = 0.039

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
| S korekcijom | 0.325 | 0.550 | 0.410 |
| Bez korekcije | 0.325 | 0.500 | 0.375 |

- Wilcoxon (RR): p = 0.411
- McNemar (Hit@1): 2 vs 2 neusklađenih parova, p = 1.000
- McNemar (Hit@5): 3 vs 1 neusklađenih parova, p = 0.625

Upita s tipfelerima u kojima je korekcija nešto promijenila: 49/50

Lažne korekcije (ispravno napisana pitanja koja je korekcija izmijenila): 43/50 (86%)

## Eksperiment C — bosanski vs engleski upiti (RQ3)

| varijanta | hit_at_1 | hit_at_5 | reciprocal_rank |
|---|---|---|---|
| Bosanski | 0.325 | 0.525 | 0.403 |
| Engleski | 0.000 | 0.000 | 0.000 |

- Wilcoxon (RR): p = < 0.001
- McNemar (Hit@1): 13 vs 0 neusklađenih parova, p = < 0.001
- McNemar (Hit@5): 21 vs 0 neusklađenih parova, p = < 0.001

## Eksperiment D — poređenje modela (RQ2)

Ukupno poziva: 424, grešaka (isključene iz analize): 24

Izvor broja tokena (api = usage_metadata iz API-ja):

| model | api |
|---|---|
| gemini-3.8-flash | 200 |
| openai/gpt-oss-120b | 200 |

| model | n | latency_median | latency_iqr | generation_median | tps_median | prompt_tokens_mean | completion_tokens_mean |
|---|---|---|---|---|---|---|---|
| gemini-3.8-flash | 150 | 2.29 | 0.59 | 2.25 | 25.18 | 1652.46 | 75.03 |
| openai/gpt-oss-120b | 150 | 0.70 | 0.40 | 0.66 | 142.57 | 1617.18 | 101.13 |

- Wilcoxon (latency, gemini-3.8-flash vs openai/gpt-oss-120b, n = 50): p = < 0.001

- Wilcoxon (tokens_per_second, gemini-3.8-flash vs openai/gpt-oss-120b, n = 50): p = < 0.001

Udio odbijenih odgovora (automatski, po standardnoj poruci):

| model | variant | answerable | n | refusal_rate |
|---|---|---|---|---|
| gemini-3.8-flash | bs | False | 30 | 1.000 |
| gemini-3.8-flash | bs | True | 120 | 0.442 |
| gemini-3.8-flash | en | False | 10 | 1.000 |
| gemini-3.8-flash | en | True | 40 | 1.000 |
| openai/gpt-oss-120b | bs | False | 30 | 1.000 |
| openai/gpt-oss-120b | bs | True | 120 | 0.350 |
| openai/gpt-oss-120b | en | False | 10 | 1.000 |
| openai/gpt-oss-120b | en | True | 40 | 1.000 |

Odbijanje kod BS pitanja s odgovorom, prema Hit@5 pretrage (Hit@5 = 0 → model nije dobio tačan izvor):

| model | hit_at_5 | n | refusal_rate |
|---|---|---|---|
| gemini-3.8-flash | 0.000 | 57 | 0.930 |
| gemini-3.8-flash | 1.000 | 63 | 0.000 |
| openai/gpt-oss-120b | 0.000 | 57 | 0.737 |
| openai/gpt-oss-120b | 1.000 | 63 | 0.000 |

- McNemar (odbijanje kad Hit@5 = 0, gemini-3.8-flash vs openai/gpt-oss-120b, n = 57 parova): 11 vs 0 neusklađenih, p = < 0.001

## LLM ocjene odgovora (NEPOTVRĐENE — služe kao pomoć, ne kao rezultat)

| model | variant | answerable | correct | incorrect | partial | refused |
|---|---|---|---|---|---|---|
| openai/gpt-oss-120b | bs | False | 10 | 0 | 0 | 0 |
| openai/gpt-oss-120b | bs | True | 21 | 5 | 1 | 13 |
| openai/gpt-oss-120b | en | False | 10 | 0 | 0 | 0 |
| openai/gpt-oss-120b | en | True | 0 | 0 | 0 | 40 |

## Ručna ocjena odgovora

Ocijenjeno: 200/200 odgovora

| model | variant | answerable | correct | incorrect | partial | refused |
|---|---|---|---|---|---|---|
| gemini-3.8-flash | bs | False | 0.000 | 0.000 | 0.000 | 1.000 |
| gemini-3.8-flash | bs | True | 0.500 | 0.050 | 0.025 | 0.425 |
| gemini-3.8-flash | en | False | 0.000 | 0.000 | 0.000 | 1.000 |
| gemini-3.8-flash | en | True | 0.000 | 0.000 | 0.000 | 1.000 |
| openai/gpt-oss-120b | bs | False | 0.000 | 0.000 | 0.000 | 1.000 |
| openai/gpt-oss-120b | bs | True | 0.525 | 0.100 | 0.050 | 0.325 |
| openai/gpt-oss-120b | en | False | 0.000 | 0.000 | 0.000 | 1.000 |
| openai/gpt-oss-120b | en | True | 0.000 | 0.000 | 0.000 | 1.000 |

- McNemar (tačni odgovori, gemini-3.8-flash vs openai/gpt-oss-120b, n = 40): p = 1.000

- Slaganje ocjenjivača: Cohen's κ = 0.98, sirovo slaganje 99% (n = 100)

- Neslaganja (pitanja s odgovorom):

| row_id | question_id | model | grade | grade_2 |
|---|---|---|---|---|
| R011 | P11 | openai/gpt-oss-120b | partial | incorrect |
