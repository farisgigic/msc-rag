# Plan optimizacije RAG pipelinea (faza 2: analiza, bez izmjena koda)

Datum: 2026-12-03. Reference `fajl:linija` odnose se na baseline commit `6cb3f8d`.
Brojke o korpusu izmjerene su na živom indeksu (`chroma_db/`, `parent_docs_store/`).
Baseline metrike su u `results/baseline_before_optimization/` (vidi `SUMMARY.md` tamo).

## Činjenice o trenutnom stanju koje oblikuju prioritete

- Živi indeks = puna baza (44 PDF-a + 123 HTML stranice kurikuluma), MiniLM:
  10.337 naive chunkova / 20.197 child chunkova / 4.826 parenta.
- **86 % naive chunkova su kurikulumi** (8.858 od 10.337), a svih 40 odgovorljivih
  evaluacijskih pitanja ciljaju pravilnike (ostalih 14 %).
- **~88 % chunkova je pretežno na engleskom** (kurikulumi), pitanja su na bosanskom.
  MiniLM je engleski model, pa vektorska grana sistematski favorizuje engleske kurikulume.
- 170 chunkova su tačni duplikati (isti tekst u više chunkova/fajlova); nema identičnih PDF-ova.
- PyPDF artefakti: rastavljene riječi ("ocjenjivanj a", "stud enta"), stranice sadržaja
  (TOC) kao chunkovi, 24 riječi prelomljene crticom na kraju reda.
- `results/tables/I_full_kb_summary.csv`: na punoj bazi BGE-M3 (α=1.0, bs, naive) MRR 0,632
  vs MiniLM znatno niže; EN pitanja s α ≤ 0,5 daju MRR ≈ 0 kod **svih** modela — to je
  problem fuzije/BM25, ne embeddinga (vidi D).

## A) Ingestion i chunking

| # | Problem (fajl:linija) | Prijedlog | Očekivani efekat | Cijena | Prioritet |
|---|---|---|---|---|---|
| A1 | `ingest.py:82` PyPDFLoader: rastavljene riječi, TOC stranice, zaglavlja/podnožja ulaze u chunkove | pymupdf4llm (Markdown, tabele, brže) kao opcija `PDF_LOADER=pypdf\|pymupdf4llm`; čišćenje: spajanje `-\n`, uklanjanje ponovljenih zaglavlja/podnožja (linije koje se ponavljaju na >50 % stranica), preskakanje TOC stranica | bolji BM25 (cijele riječi), manje šuma | jednokratno pri ingestu; +1 zavisnost (pymupdf4llm, ~20 MB). docling je preciznija za tabele, ali vuče torch modele (~1 GB) i sporija je → ne preporučujem | P2 |
| A2 | `ingest.py:39-50` fiksni 800/2000/400 znakova po **stranici** (PyPDF vraća stranicu po stranicu) → član se siječe na granici stranice i usred stava | Strukturni splitter: spojiti stranice dokumenta, cijepati na `Član N` / rimske naslove poglavlja; član > 1.500 znakova cijepati po stavovima uz ponavljanje zaglavlja člana; kurikulume po predmetu/semestru. Opcija `CHUNKING=fixed\|structural` | chunk = semantička jedinica; bolji Hit@1 i citiranje člana | re-ingest (BGE-M3 na CPU ≈ 50 min za punu bazu) | P2 |
| A3 | `ingest.py:85-86` metapodaci samo `type`, `filename`, `page`; `category` prazan za PDF (`rag_engine.py:401` ispisuje prazno) | Dodati `doc_title`, `doc_type` (pravilnik/kurikulum/vodič), `cycle` (prvi/drugi/treći/integrisani — iz naziva fajla), `program`, `article` (broj člana), `page`, `lang` | omogućava filtriranje/boost pravilnika, izvor "Pravila studiranja (prvi ciklus), čl. 12, str. 5" | zanemarljivo | P2 |
| A4 | chunk nema kontekst dokumenta: "Član 21" iz 1. i 2. ciklusa izgleda identično | Contextual chunk header: `[Pravila studiranja za drugi ciklus › Član 21]` na početak teksta koji se embeduje i ulazi u BM25 (originalni tekst ostaje u metapodacima za prikaz) | razlikovanje ciklusa — najčešći tip greške kod pravila studiranja | ~+5 % tokena po chunku | P2 |
| A5 | 170 duplikat-chunkova | dedup po hash-u normalizovanog teksta pri ingestu (čuvati listu svih izvora u metapodacima) | top-5 bez ponavljanja | zanemarljivo | P3 |
| A6 | `ingest.py:170` `parent_id = parent_{i}` zavisi od redoslijeda `glob` → mijenja se kad se doda fajl; `rag_engine.py:115-124` `doc_key` = `fajl#pN` nije jedinstven (više chunkova po stranici) | stabilan ID: `sha1(filename + article/page + chunk_index + text)[:16]`, upisan kao Chroma `ids` i u metapodatke | ispravna fuzija (D1), reproducibilni logovi | zanemarljivo | P1 (preduslov za D) |

## B) Embedding

| # | Problem | Prijedlog | Efekat | Cijena | Prioritet |
|---|---|---|---|---|---|
| B1 | `.env` i defaulti u `ingest.py:34`, `rag_engine.py:57`, `query_processor.py:54` → `all-MiniLM-L6-v2` (engleski) | `EMBEDDING_MODEL=BAAI/bge-m3` (vlastiti rezultati, tabela I); indeks `kb_full/chroma_bgem3` već postoji → prvi korak ne zahtijeva re-ingest | najveći pojedinačni dobitak na bs i en pitanjima | RAM +~2,3 GB (model 568M param.), upit ~0,2–0,5 s na CPU umjesto ~0,02 s; ingest ~50 min | **P1** |
| B2 | prefiksi postoje samo u `run_multilingual_retrieval.py:22-27`; `rag_engine.py:242` i `ingest.py:130` ih ne poznaju → e5 bi u produkciji radio bez prefiksa | jedan modul `embeddings.py` s registrom modela (`name`, `query_prefix`, `passage_prefix`), koriste ga ingest, rag_engine i skripte eksperimenata | ispravno za e5; BGE-M3 ne treba prefiks za dense retrieval | — | P1 (uz B1) |
| B3 | ime modela nije zapisano uz indeks → tihi mismatch (indeks MiniLM, upit BGE-M3) | `index_meta.json` u store-u (model, chunking, datum); `RAGEngine` odbija start pri mismatchu | sprječava tihe greške | — | P1 |

## C) Leksička pretraga (BM25)

| # | Problem | Prijedlog | Efekat | Cijena | Prioritet |
|---|---|---|---|---|---|
| C1 | `ingest.py:117` i `rag_engine.py:166` `.lower().split()` → "ispit," ≠ "ispit", "ispita" ≠ "ispit", "skolarina" ≠ "školarina" | zajednički `text_utils.tokenize()`: NFKC, lowercase, uklanjanje interpunkcije, dijakritici š→s, č/ć→c, ž→z, đ→dj; stop-riječi (bs + en); lagani sufiksni stemmer za bosanski (npr. pravila iz Ljubešić & Pandžić "Croatian stemmer" ili jednostavno odsijecanje padežnih nastavaka -a/-e/-i/-u/-om/-ima/-ama…). Opcija `BM25_TOKENIZER=whitespace\|normalized\|stemmed` | jači BM25 na bs pitanjima i tipfelerima bez dijakritika; manje "lažnih" pogodaka na engleskim kurikulumima | rebuild samo BM25 pickle (sekunde, bez re-embedanja) | **P1** |
| C2 | BM25 pickle sadrži cijeli `Document` dvaput (naive+child) → 37 MB, učitavanje sporo | sačuvati tokene + ID-ove; tekst iz Chrome/parents.json | brži start | — | P3 |

## D) Fuzija i rangiranje

| # | Problem | Prijedlog | Efekat | Cijena | Prioritet |
|---|---|---|---|---|---|
| D1 | `rag_engine.py:166-174`: BM25 min-max preko **cijelog** korpusa (top dokument uvijek = 1,0), vektor nenormalizovan i samo top `k_fetch`; spajanje po `page_content` (`:161`, `:171`) → duplikati se stapaju, isti tekst iz 2 fajla gubi jedan izvor. Dodatno: Chroma `similarity_search_with_relevance_scores` (`:157`) za L2 daje negativne vrijednosti (Chroma u baseline runu stalno upozorava "Relevance scores must be between 0 and 1"), koje `max(0, …)` na `:163` svodi na 0, pa vektorska grana za takve upite praktično nestaje | RRF (`score = Σ 1/(60 + rank)`) nad top-N iz obje grane, spajanje po stabilnom ID-u (A6). Opcija `FUSION=weighted\|rrf`; weighted ostaje default za stare eksperimente | uklanja kolaps EN pitanja na α ≤ 0,5 (BM25 bs-korpusa na EN upitu daje šum s maksimumom 1,0); manje osjetljivo na α | ništa | **P1** |
| D2 | nema rerankera | cross-encoder `BAAI/bge-reranker-v2-m3` nad top 20–30 kandidata → top 5. Opcija `RERANKER=none\|bge-v2-m3` | tipično najveći skok Hit@1/MRR nakon dobrog embeddinga; daje kalibrisaniji skor za odbijanje (F) | RAM +~2,2 GB; CPU ~1–3 s za 30 parova (568M param.) — to je dominantni trošak latencije; na MPS/GPU ~0,2 s | **P1** |
| D3 | `rag_engine.py:348,374` svi parenti dobijaju `top_score` prvog childa | skor parenta = max skorova njegove djece (opcija `sum`) | ispravan rang i prag kod Parent strategije | — | P2 |
| D4 | top-5 često 3–5 chunkova iste stranice/dokumenta | MMR (λ≈0,7) ili limit ≤2 chunka po (fajl, stranica) | veća pokrivenost za pitanja s više dijelova | malo | P3 |
| D5 | kurikulumi (86 %) istiskuju pravilnike | boost/filter po `doc_type` kad upit nema ime programa/predmeta (jednostavan klasifikator ključnih riječi) | manje istiskivanja (vidi `diag_full_kb.py`) | malo | P3 |

## E) Obrada upita

| # | Problem | Prijedlog | Efekat | Cijena | Prioritet |
|---|---|---|---|---|---|
| E1 | `query_processor.py:53-62` učitava **cijeli embedding model** samo da pročita tekst iz Chrome (s BGE-M3: +2,3 GB RAM i drugo učitavanje) | čitati `collection.get()` bez embedding funkcije (ili vokabular iz BM25 pickla / `vocab.json` iz ingesta) | −RAM, brži start | — | **P1** (blokira B1 u praksi) |
| E2 | `query_processor.py:137` `vocab_sorted` se gradi **za svaki token** (~50k riječi); `:121` i `:150` linearna pretraga po listi | precompute jednom u `_ensure_vocab`; `set` za lookup, dict za indeks | brzina (sada dio od ~0,1 s retrievala) | — | P2 |
| E3 | korekcija mijenja engleske riječi i imena (vokabular je 88 % engleski, pa i obrnuto: bs riječ → engleska) | ne ispravljati ako je token u engleskom rječniku ili ako je upit detektovan kao EN; ne ispravljati riječi s velikim početnim slovom usred rečenice i akronime; izmjeriti stopu lažnih korekcija na čistim bs/en upitima (`B_clean_queries_correction_check.csv` je postojeći početak) | manje štete na čistim upitima | — | P2 |
| E4 | EN pitanje → BM25 nad bs pravilnicima ne radi | LLM prevod EN→BS samo za BM25 granu ili multi-query (orig + prevod); alternativa bez LLM-a: osloniti se na vektor (RRF to radi automatski) | bolji EN recall | +1 LLM poziv (~0,3–1 s, Groq) | P3 |
| E5 | follow-up pitanja ("a za drugi ciklus?") — `app.py:78-79` šalje samo zadnju poruku | prepisivanje u samostalno pitanje uz zadnjih N poruka (samo kad historija postoji) | ispravnost u razgovoru | +1 LLM poziv po follow-upu | P3 |
| E6 | sinonimi/akronimi (IBU, ECTS, eStudent, "master" ↔ "drugi ciklus", "doktorski" ↔ "treći ciklus") | mali rječnik proširenja upita za BM25 granu | bolji Hit za ciklus-pitanja | — | P2 |
| E7 | HyDE | ne preporučujem za ovu bazu: dodaje latenciju i halucinira brojke koje onda vuku retrieval | — | — | — |

## F) Odbijanje i pragovi

**Zašto je fallback 0 %**: u `rag_engine.py:168` BM25 se min-max normalizuje preko cijelog
korpusa, pa najbolji BM25 dokument uvijek ima 1,0. Kombinovani skor tog dokumenta je
≥ (1 − α) = 0,5 za α=0,5, što je uvijek iznad praga 0,3 (`rag_engine.py:193`). Prag na tom
skoru strukturalno ne može odbiti (osim za α ≈ 1).

| # | Prijedlog | Efekat | Cijena | Prioritet |
|---|---|---|---|---|
| F1 | prag na skoru rerankera (sigmoid izlaz bge-reranker-a je smisleno kalibrisan); `REFUSAL_MODE=none\|retrieval_threshold\|reranker_threshold\|llm_check`, prag kalibrisan na dev polovini (10+20 unanswerable vs 40 answerable), prijava precision/recall/F1 odbijanja na drugoj polovini | realno odbijanje bez LLM-a | uz D2 besplatno | **P1** (uz D2) |
| F2 | LLM provjera "sadrži li kontekst odgovor" (JSON da/ne) prije generisanja, ili strukturisan izlaz generatora `{"answerable": bool, ...}` | najprecizniji signal | +1 LLM poziv ili ~0 (strukturisani izlaz) | P2 |
| F3 | mjeriti i lažna odbijanja na answerable pitanjima (stopa koja je sada 0 jer se nikad ne odbija) | pošten trade-off | — | P1 (u eval.py) |

## G) Generisanje

| # | Problem | Prijedlog | Efekat | Cijena | Prioritet |
|---|---|---|---|---|---|
| G1 | `rag_engine.py:400-402` izvor = puna putanja `data/pravilnici/X.pdf`, `Kategorija:` prazna za PDF | `[1] Pravila studiranja za prvi ciklus — Član 12, str. 5` | čitljivi citati | — | P2 |
| G2 | `SYSTEM_PROMPT` (`rag_engine.py:72-82`) ne traži citate | obavezni `[n]` iza svake tvrdnje; UI (`app.py:82-91`) prikazuje listu izvora mapiranu na `[n]` | provjerljivost odgovora | — | P2 |
| G3 | nema pravila za različite cikluse/programe | "ako se izvori razlikuju po ciklusu/programu, navedi razliku; ako pitanje ne precizira ciklus, navedi sve varijante ili pitaj" | manje tihe greške 1. vs 2. ciklus | — | P2 |
| G4 | poruka odbijanja je uvijek bosanska (`rag_engine.py:77`, `:459-463`) i na EN pitanje | dvojezična poruka odbijanja / detekcija jezika | pravilo "jezik pitanja" | — | P2 |
| G5 | redoslijed i budžet | najrelevantniji na početku i kraju ("lost in the middle"), budžet ~6k tokena konteksta | malo | — | P3 |

## H) Evaluacija

| # | Problem | Prijedlog | Prioritet |
|---|---|---|---|
| H1 | metrike su raspršene u `run_experiments.py`, `run_multilingual_retrieval.py`, `check_*.py`; ništa ne računa recall@k/nDCG ni precision/recall odbijanja | `eval.py --config <ime>`: Hit@1/3/5, MRR, nDCG@5, recall@5 (udio `relevant_contains` fraza pokrivenih), stopa odbijanja (unanswerable) i lažnog odbijanja (answerable), p50/p95 latencija; opcionalno `--generate` + LLM-as-judge (faithfulness, answer relevance, ispravnost jezika, prisustvo citata). Piše u `results/optimization/<config>.csv` i dodaje red u `optimization_log.md`. Koristi istu definiciju relevantnosti (`run_experiments.is_relevant`) da su brojke uporedive s radom | **P0** |
| H2 | 40 odgovorljivih pitanja, sva iz 6 pravilnika iz rada; **0 pitanja o kurikulumima** iako su 86 % baze; nema multi-hop pitanja; EN = prevodi bs pitanja | dodati: ~15 pitanja o kurikulumima (ECTS predmeta, semestar, obavezni/izborni), ~10 multi-hop (dva člana / dva dokumenta), ~10 izvorno engleskih pitanja, ~10 pitanja koja razlikuju cikluse; ostaviti postojeći set netaknut i dodati novi fajl (`eval_questions_v2.json`) da stari rezultati ostanu uporedivi. **Pitanja treba da napišeš/provjeriš ti** — ja mogu predložiti nacrt sa stranicom i frazom za provjeru | P2 |
| H3 | 40 pitanja → 1 pitanje = 2,5 p.p. Hit@1; razlike < ~10 p.p. su šum | uz svaku deltu prijaviti upareni bootstrap CI (postoji u `bootstrap_mrr_ci.py`) | P1 |

## Preporučeni redoslijed (faza 3)

Slažem se s tvojim redoslijedom uz dvije izmjene: **eval.py ide prvi** (bez njega nema
uporedivih delti), a **E1 ide zajedno s B1** (inače BGE-M3 učitava dva puta i troši ~4,6 GB).

| Korak | Promjena | Re-ingest? | Opcija za stari režim |
|---|---|---|---|
| 0 | `eval.py` + `optimization_log.md` | ne | — |
| 1 | B1+B2+B3+E1: BGE-M3, `embeddings.py`, `index_meta.json`, query_processor bez modela | ne (koristi `kb_full/chroma_bgem3`) | `EMBEDDING_MODEL=...MiniLM`, `CHROMA_PATH=./chroma_db` |
| 2 | C1: tokenizacija BM25 | samo BM25 pickle | `BM25_TOKENIZER=whitespace` |
| 3 | D1: RRF + spajanje po ID-u (A6 stabilni ID-ovi) | samo ID-ovi → spojiti s korakom 4 ako treba | `FUSION=weighted` |
| 4 | A1–A5: PDF čišćenje, strukturni chunking, metapodaci, headers, dedup | **da** (~50 min) | `CHUNKING=fixed`, `PDF_LOADER=pypdf` |
| 5 | D2: reranker | ne | `RERANKER=none` |
| 6 | F1/F3: prag odbijanja na reranker skoru | ne | `REFUSAL_MODE=retrieval_threshold` |
| 7 | G1–G4: prompt, citati, izvori u UI | ne | `PROMPT_VERSION=v1` |
| 8 | D3, E2, E3, E6 | ne | flagovi |
| 9 | E4/E5 (LLM rewriting) — samo ako ostane jaz na EN/follow-up | ne | `QUERY_REWRITE=off` |

Koraci 7 i 9 traže LLM pozive za evaluaciju (Groq/Gemini kvote) — pokrenut ću ih tek uz
tvoju potvrdu.
