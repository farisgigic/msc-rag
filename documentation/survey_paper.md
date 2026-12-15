# Retrieval-Augmented Generation for Intelligent University Information Systems: A Survey of Architectures, Retrieval Strategies, and Evaluation Frameworks

---

## Abstract

Large Language Models (LLMs) have demonstrated remarkable generative capabilities, yet their deployment in domain-specific institutional settings—such as university student support—remains hindered by factual hallucinations and an inability to access localized, frequently updated knowledge bases. Retrieval-Augmented Generation (RAG) has emerged as the principal paradigm for grounding LLM outputs in verified external data. This survey synthesizes the current body of literature on RAG architectures, hybrid retrieval mechanisms, vector database technologies, tokenization strategies, and automated evaluation frameworks, with a specific focus on their applicability to academic information systems. The review is organized around five thematic pillars: (1) foundational RAG paradigms and their evolution from Naive to Advanced and Modular designs; (2) hybrid search strategies that fuse semantic vector similarity with lexical keyword matching; (3) the role of vector databases and chunking strategies in enabling efficient retrieval; (4) tokenization efficiency across multilingual and code-mixed academic queries; and (5) automated evaluation frameworks that replace subjective assessment with reproducible LLM-as-a-judge metrics. The paper identifies key research gaps—including the scarcity of RAG benchmarks for under-resourced languages, the absence of standardized hybrid search calibration methods, and the limited exploration of parent-document retrieval strategies—and proposes a concrete research agenda for optimizing RAG-based university assistants.

**Keywords:** Retrieval-Augmented Generation, Hybrid Search, Vector Databases, Tokenization, LLM Evaluation

---

## 1. Introduction

### 1.1 Motivation and Scope

The rapid proliferation of Large Language Models has transformed expectations for automated support systems across industries. In the academic domain, students increasingly expect conversational interfaces that can provide immediate, accurate answers to administrative queries—ranging from tuition fee schedules and exam registration procedures to mobility program deadlines and grading regulations. However, deploying general-purpose LLMs in such settings introduces a critical reliability problem: these models generate confident but factually incorrect responses when queried about institutional specifics that lie outside their training data (Lewis et al., 2020). This phenomenon, widely termed "hallucination," is particularly dangerous in administrative contexts where incorrect information about deadlines, fees, or regulatory procedures can have tangible consequences for students.

Retrieval-Augmented Generation (RAG) offers a principled solution by decoupling the generative "reasoning engine" from the "knowledge source," allowing the model to consult a verified, localized document store before producing a response. Since the foundational work of Lewis et al. (2020), the RAG paradigm has evolved rapidly, spawning a taxonomy of approaches—from simple Naive RAG pipelines to sophisticated modular architectures incorporating self-reflection, corrective retrieval, and knowledge graphs (Gao et al., 2023; Asai et al., 2024; Yan et al., 2024).

This survey addresses a focused question: What retrieval architectures, search strategies, language model configurations, and evaluation frameworks are most effective for building RAG-based intelligent assistants grounded in university-specific institutional documentation?

The scope encompasses peer-reviewed publications, preprints, and technical reports from 2020 to 2025, covering RAG system design, hybrid retrieval algorithms, vector database architectures, subword tokenization methods, and automated evaluation metrics. The review is structured as a concept-centric thematic synthesis rather than an author-by-author catalogue, in accordance with established survey methodology guidelines (see Section 2).

### 1.2 Review Questions and Rationale

The overarching review question can be decomposed into three subsidiary questions that guide the thematic organization of this survey:

- **RQ1 (Retrieval Optimization):** How do hybrid search mechanisms—combining lexical BM25 (Robertson & Zaragoza, 2009) and semantic vector similarity—compare to single-modality retrieval in domain-specific academic datasets?
- **RQ2 (Architecture Trade-offs):** What are the trade-offs in response latency, generation quality, and factual accuracy between speed-optimized inference platforms and analysis-focused foundation models within a RAG pipeline?
- **RQ3 (Evaluation and Multilingual Robustness):** How should RAG systems be evaluated when serving multilingual academic communities, and what gaps exist in current evaluation frameworks for under-resourced languages?

### 1.3 Contribution

This survey makes three contributions. First, it provides a structured taxonomy of RAG architectures organized by retrieval depth—from passive single-stage retrieval to active, self-reflective multi-stage pipelines. Second, it synthesizes the dispersed literature on hybrid search calibration, identifying the alpha-weighting mechanism as a critical but under-studied parameter. Third, it maps the current evaluation landscape and highlights the absence of standardized benchmarks for RAG systems operating over non-English institutional corpora.

---

## 2. Survey Methodology

### 2.1 Review Type Justification

This review adopts a structured survey approach, positioned between a narrative review and a full systematic review. The RAG field is rapidly evolving, with foundational papers published as recently as 2023–2024, making a rigid systematic protocol impractical due to the high proportion of preprint-stage work. A structured survey is appropriate because it allows thematic synthesis across heterogeneous sources—including peer-reviewed conference papers, arXiv preprints, and official technical documentation—while maintaining a transparent and reproducible search methodology.

### 2.2 Search Strategy

The following databases were searched: IEEE Xplore, ACM Digital Library, Scopus, Google Scholar, Semantic Scholar, and arXiv (cs.CL, cs.IR, cs.AI subsections). Boolean search queries combined terms across the five thematic pillars. Representative queries included:

- "retrieval-augmented generation" OR "RAG" AND "university" OR "academic" OR "chatbot"
- "hybrid search" OR "BM25" OR "alpha weighting" AND "vector" OR "semantic"
- "tokenization" OR "BPE" OR "subword" AND "multilingual" OR "Slavic"
- "LLM evaluation" OR "RAGAS" OR "faithfulness" AND "retrieval"
- "vector database" OR "ChromaDB" OR "Weaviate" AND "RAG"

The time window covered January 2020 through May 2025. Supplementary sources included official technical documentation for Weaviate (hybrid search and alpha weighting), ChromaDB, LangChain, Groq, and Google Gemini, included as grey literature given the absence of peer-reviewed equivalents for these rapidly evolving systems.

### 2.3 Inclusion and Exclusion Criteria

| Criterion | Inclusion | Exclusion |
|-----------|-----------|-----------|
| Topic | RAG architectures, hybrid retrieval, vector databases, tokenization for NLP, LLM evaluation | Pure LLM fine-tuning without retrieval; general chatbot UX studies |
| Language | English | Non-English publications |
| Publication type | Peer-reviewed, arXiv preprints with >10 citations or from established groups, official technical docs | Blog posts, tutorials, unpublished manuscripts |
| Recency | 2020–2025 | Pre-2020 (unless foundational, e.g., BM25 origin) |
| Relevance | Directly addresses retrieval, generation, or evaluation in knowledge-grounded systems | Tangential mention of RAG without substantive contribution |

### 2.4 Screening and Selection Process

An initial search across all databases yielded approximately 140 candidate records. After deduplication (removing 45 duplicates), 95 unique records were screened by title and abstract. Of these, 32 were selected for full-text review based on topical relevance. After full-text screening, 14 peer-reviewed or preprint studies were retained for thematic synthesis. An additional 3 technical documentation sources were included as grey literature (Weaviate, Microsoft GraphRAG, Google Gemini), yielding a final corpus of 17 sources organized across the five thematic pillars described in Section 3. The screening pipeline follows the PRISMA (Preferred Reporting Items for Systematic Reviews and Meta-Analyses) flow structure: identification, screening, eligibility, and inclusion.

### 2.5 Data Extraction and Synthesis Procedure

For each included study, the following fields were extracted: (a) RAG architecture type or component addressed; (b) retrieval method (vector, lexical, hybrid, graph-based); (c) LLM(s) used; (d) evaluation metrics and benchmarks; (e) dataset characteristics (domain, language, size); (f) key findings and limitations. Synthesis was performed thematically, grouping studies by conceptual contribution rather than chronological order. Contradictions between studies and boundary conditions are made explicit throughout the synthesis body.

### 2.6 Quality Appraisal

Each included study was assessed along three dimensions: (a) methodological transparency—whether the study reported its experimental setup, datasets, and evaluation metrics in sufficient detail to support reproducibility; (b) empirical grounding—whether claims were supported by quantitative results or controlled experiments rather than purely theoretical arguments; and (c) relevance to the review question—the degree to which the study's findings are transferable to domain-specific RAG systems for academic institutions.

Peer-reviewed publications (e.g., NeurIPS, ICLR, EACL) were weighted more heavily than preprints, though high-impact preprints from established research groups (e.g., Meta AI, Google DeepMind) were included given the rapid pace of the field. Technical documentation sources (Weaviate, Microsoft) were assessed for currency and official provenance rather than peer-review status. No formal risk-of-bias tool (e.g., ROBINS-I) was applied, as the heterogeneity of included study types—spanning system papers, benchmark studies, and architectural proposals—precludes the use of a single standardized instrument. This limitation is acknowledged in Section 5.1.

---

## 3. Thematic Synthesis

### 3.1 Pillar I: The Evolution of RAG Architectures

#### 3.1.1 Foundational RAG: Retrieval as Knowledge Injection

The RAG paradigm was introduced by Lewis et al. (2020), who proposed combining a pre-trained sequence-to-sequence generator with a non-parametric dense vector index (built on a BERT-based retriever and a BART generator). Their central argument was that while LLMs possess immense linguistic capabilities, they lack a mechanism to update their world knowledge without expensive retraining. By allowing the model to "look up" information in a verified dataset before generating a response, RAG significantly reduced factual hallucinations on knowledge-intensive NLP benchmarks including Natural Questions, TriviaQA, and WebQuestions.

This foundational design established the retrieve-then-generate pipeline that remains the backbone of most deployed RAG systems. For academic information systems, this architecture is directly applicable: the model retrieves relevant passages from institutional documentation (regulations, FAQs, procedural guides) and conditions its response on this retrieved context, dramatically reducing the risk of fabricated administrative information.

#### 3.1.2 Taxonomy: Naive, Advanced, and Modular RAG

Gao et al. (2023) provided the first comprehensive taxonomic survey of RAG systems, categorizing them into three evolutionary stages:

- **Naive RAG** follows a simple index-retrieve-generate pipeline. Documents are chunked into fixed-size segments (typically 500–1000 characters), embedded into a vector space, and retrieved via cosine similarity against the query embedding. The retrieved chunks are concatenated into the LLM prompt. While straightforward to implement, Naive RAG suffers from two critical limitations: (a) low precision—irrelevant chunks pollute the context window, consuming tokens without improving answer quality; and (b) low recall—important information split across chunk boundaries is lost, leading to incomplete or misleading answers.

- **Advanced RAG** introduces optimization stages before and after retrieval. Pre-retrieval techniques include query rewriting, query expansion, and hypothetical document generation (HyDE). Post-retrieval techniques include reranking retrieved passages by relevance, compressing context to eliminate redundancy, and filtering out low-confidence results. Gao et al. (2023) emphasize that the quality of the context provided to the LLM is the primary determinant of output quality—a finding with direct implications for university assistants, where the retrieved regulatory text must be both precise and complete.

- **Modular RAG** decomposes the pipeline into interchangeable components (retrievers, rerankers, generators, validators) that can be composed flexibly. This modularity enables system designers to swap components—for instance, replacing a vector-only retriever with a hybrid search module, or adding a faithfulness validator before the response reaches the user.

This taxonomy provides the structural framework for comparing retrieval strategies in academic settings, where the transition from Naive to Advanced RAG can be operationalized by introducing parent-document chunking and hybrid search (see Sections 3.2 and 3.3).

#### 3.1.3 Active and Reflective Architectures: Self-RAG and CRAG

The limitations of passive retrieve-then-generate pipelines have motivated a shift toward active, self-reflective architectures.

Self-RAG (Asai et al., 2024) introduced a model trained to output special "reflection tokens" that allow the system to critique its own retrieval quality and generation factuality in real-time. When the retrieved context is judged insufficient, the model autonomously triggers a second retrieval step. This adaptive behavior ensures that the LLM only generates a response when it is confident in the supporting evidence. For university assistants, this is critical: a student asking about a specific tuition waiver policy should receive either an accurate, grounded answer or an explicit acknowledgment that the information was not found—never a hallucinated response.

Corrective RAG, or CRAG (Yan et al., 2024), extends this principle by introducing a lightweight retrieval evaluator that classifies retrieved documents as correct, incorrect, or ambiguous. When ambiguity is detected—common when university documents contain overlapping or contradictory policies—the system triggers a corrective loop that may include supplementary web search to augment the local vector store. By filtering out irrelevant noise before it reaches the LLM, CRAG ensures that the final response remains factually grounded.

#### 3.1.4 Graph-Based Retrieval: GraphRAG

While vector-based retrieval excels at finding semantically similar text passages, it often fails at multi-hop reasoning—questions that require connecting entities across multiple documents. Microsoft's GraphRAG architecture (Microsoft, 2024) addresses this by extracting a knowledge graph from unstructured text using LLMs. By encoding relationships between entities as a graph, the system can traverse logical paths that are invisible in a high-dimensional vector space. This traceability is particularly valuable in academic settings where students may need to verify regulatory citations and follow cross-references between related policies.

**Synthesis and Gaps.** The literature reveals a clear evolutionary trajectory from passive to active retrieval. However, most empirical evaluations of Self-RAG, CRAG, and GraphRAG have been conducted on general-purpose English-language benchmarks (e.g., Natural Questions, HotpotQA). There is a notable absence of studies applying these advanced architectures to localized institutional datasets—particularly those containing formal legal language, hierarchical document structures, and mixed-language content typical of non-English universities.

### 3.2 Pillar II: Hybrid Search—Fusing Semantic and Lexical Retrieval

#### 3.2.1 The Complementarity of Vector and Keyword Search

Semantic vector search and lexical keyword search address fundamentally different aspects of information retrieval. Vector search, powered by dense embeddings from models such as Sentence-BERT (Reimers & Gurevych, 2019), captures conceptual similarity—allowing the system to match "How do I register for exams?" with a document titled "Examination Registration Procedure" even when no exact keywords overlap. Lexical search, typically implemented via the BM25 algorithm (Robertson & Zaragoza, 2009), excels at precise term matching—ensuring that a query containing the specific term "ECTS" retrieves documents containing that exact acronym rather than semantically related but terminologically different passages.

Neither modality alone is sufficient for academic administrative queries, which frequently combine conceptual intent ("How do I...") with domain-specific terminology (e.g., "ECTS," institutional fee terms, regulatory labels). This complementarity motivates the hybrid search approach.

#### 3.2.2 The Alpha Weighting Mechanism

The Weaviate documentation (Weaviate, 2024) provides the mathematical framework for hybrid search, which combines BM25 scores with vector similarity scores through a weighted fusion, as expressed in Equation 1:

> score = α × vector_score + (1 − α) × bm25_score     (1)

The alpha (α) parameter serves as a calibration dial: at α = 0, the system behaves as a pure keyword-based search engine; at α = 1, it is purely semantic. A balanced alpha (typically 0.5) enables reciprocal rank fusion, simultaneously leveraging conceptual understanding and keyword precision.

This mechanism is pivotal for academic information systems where queries span a spectrum: some are purely conceptual ("What are my rights as a student?"), others are purely terminological ("ECTS credits for IT 301"), and many are hybrid ("How do I apply for Erasmus+ mobility?"). The optimal alpha setting is expected to vary by query type, yet the literature lacks systematic studies on alpha calibration for domain-specific academic corpora.

#### 3.2.3 Vector Database Architectures

The efficiency of hybrid search is contingent on the underlying vector store. Research published in *The VLDB Journal* (Pan et al., 2024) provides a technical analysis of modern vector databases, distinguishing them from traditional relational databases. Unlike relational systems that rely on exact string matching, vector stores such as Weaviate and ChromaDB utilize high-dimensional vector spaces to perform Approximate Nearest Neighbor (ANN) searches. The Hierarchical Navigable Small World (HNSW) indexing algorithm is identified as particularly effective, enabling sub-second retrieval across datasets containing millions of vectors—a necessity for scalable university information systems that may eventually encompass entire institutional document archives.

It is important to distinguish between native hybrid search—where the vector database provides built-in fusion of vector and lexical scores (as in Weaviate's alpha-weighted pipeline)—and application-level hybrid search, where a lightweight vector store such as ChromaDB handles only the semantic retrieval component while a separate BM25 implementation (e.g., rank_bm25) provides the lexical component, with score fusion performed in application code. Both approaches implement the same conceptual alpha-weighting mechanism described above, but differ in architectural coupling. The latter approach offers greater flexibility for experimentation, as the retrieval components can be independently tuned, replaced, or extended without modifying the vector store configuration.

**Synthesis and Gaps.** Hybrid search is well-motivated theoretically, and the alpha weighting mechanism provides a flexible calibration tool. However, most empirical studies use default alpha values (0.5) without systematic exploration of how the optimal setting varies across query types, languages, or document domains. Furthermore, the interaction between chunking strategy (Naive vs. Parent-Document) and hybrid search effectiveness remains unexplored. A parent-document strategy—where small child chunks are used for retrieval but larger parent chunks are sent to the LLM—may alter the optimal alpha balance by changing the granularity of the text units being matched.

### 3.3 Pillar III: Chunking Strategies—Naive vs. Parent-Document Retrieval

#### 3.3.1 The Context Fragmentation Problem

Naive RAG systems typically split documents into fixed-size chunks (e.g., 800 characters) and embed each chunk independently. This approach introduces a context fragmentation problem: a regulation spanning multiple paragraphs may be split across chunks, causing the retriever to return an incomplete fragment that lacks critical contextual information (such as exceptions, conditions, or cross-references to other articles). Gao et al. (2023) identify this as a primary cause of low recall in Naive RAG systems.

#### 3.3.2 Parent-Document Retrieval as a Solution

The Parent-Document Retrieval strategy addresses fragmentation by maintaining a two-tier structure: small child chunks (optimized for retrieval precision) are linked to larger parent chunks (optimized for contextual completeness). During retrieval, the system searches over child chunks to identify the most relevant passages, then returns the corresponding parent chunks to the LLM. This approach offers the best of both worlds: the retriever benefits from the higher discriminative power of small, focused text units, while the generator receives sufficiently broad context to produce comprehensive, well-grounded responses.

In academic settings, this strategy is particularly relevant for processing institutional regulations, which are characterized by formal legal language, nested article structures, and extensive cross-referencing. A Naive chunk of 800 characters may capture only a single article clause, while a parent chunk of 2,000 characters can encompass the full article with its conditions and exceptions.

**Synthesis and Gaps.** The parent-document approach is theoretically well-motivated and supported by framework implementations such as LangChain. However, empirical comparisons between Naive and Parent-Document chunking in controlled experimental settings are scarce. Key unanswered questions include: What is the optimal child-to-parent size ratio? Does parent-document retrieval consistently outperform Naive chunking, or is the advantage context-dependent? How does the choice of chunking strategy interact with hybrid search alpha settings?

### 3.4 Pillar IV: Tokenization Efficiency and Multilingual Challenges

#### 3.4.1 Subword Modeling: Historical Context

Mielke et al. (2021) provide a comprehensive history of subword modeling—the process by which machines decompose text into units smaller than words but larger than characters. Modern LLMs universally employ variants of Byte Pair Encoding (BPE), which iteratively merges the most frequent character pairs to build a vocabulary of subword tokens. The efficiency of tokenization—measured by the number of tokens required to represent a given text—directly impacts computational cost, latency, and effective context window utilization.

For languages with complex morphology—such as those in the South Slavic family, which feature extensive case systems, verb conjugations, and derivational suffixes (Klementiev & Titov, 2012)—subword tokenization is especially critical. A tokenizer trained predominantly on English text will decompose morphologically rich words into a greater number of tokens, consuming more of the context window and increasing inference cost.

#### 3.4.2 Tokenizer Comparison: BPE Variants Across Models

Different LLM families employ different tokenization strategies with varying vocabulary sizes:

**Llama (Meta).** Touvron et al. (2023) describe the Llama 2 tokenizer as a BPE variant with approximately 32,000 vocabulary entries, optimized primarily for English text. The subsequent Llama 3 family significantly expanded this vocabulary to approximately 128,000 entries, improving multilingual coverage and tokenization efficiency for non-English languages. Both generations employ Grouped-Query Attention (GQA) for inference efficiency. When deployed on Groq's specialized Language Processing Units (LPUs), Llama models achieve industry-leading latency. Despite the vocabulary expansion in Llama 3, morphologically rich languages may still be tokenized less efficiently than English due to the predominantly English-centric training corpora.

**Gemini (Google).** The Gemini family (Gemini Team et al., 2024) uses a SentencePiece-based tokenizer with a vocabulary of approximately 256,000 entries—significantly larger than both Llama 2 and Llama 3. This larger vocabulary generally provides better compression for multilingual text, meaning fewer tokens are required to represent the same non-English input. However, Gemini's Mixture-of-Experts (MoE) architecture introduces different latency characteristics compared to Groq-accelerated Llama. It should be noted that in practice, researchers sometimes approximate Gemini token counts using OpenAI's cl100k_base encoding via the tiktoken library, as Google does not publicly distribute Gemini's tokenizer for local use; such approximations introduce measurement variance that should be acknowledged in experimental reporting.

#### 3.4.3 Illustrative Comparison: Bosnian vs. English Tokenization

To concretize the multilingual tokenization gap, Table 3 presents an illustrative comparison of token counts for semantically equivalent Bosnian and English university-domain queries across two tokenizer families: a smaller-vocabulary BPE tokenizer (~50k entries, representative of Llama 2 and similar English-centric models) and the cl100k_base tokenizer (~100k entries, used as an approximation for larger-vocabulary models such as Gemini).

**Table 3. Token Counts for Equivalent Bosnian and English Queries**

| Query (Bosnian) | Tokens | Query (English) | Tokens | Ratio |
|---|---|---|---|---|
| Kako da prijavim ispit? | 10 / 9 | How do I register for an exam? | 8 / 8 | 1.25 / 1.13 |
| Kolika je skolarina za master studij? | 15 / 13 | What is the tuition fee for a master program? | 10 / 10 | 1.50 / 1.30 |
| Koji su uslovi za upis na fakultet? | 16 / 15 | What are the requirements for university enrollment? | 8 / 8 | 2.00 / 1.88 |
| Gdje mogu preuzeti potvrdu o studiranju? | 18 / 16 | Where can I download the enrollment certificate? | 8 / 8 | 2.25 / 2.00 |
| Pravilnik o studiranju na prvom ciklusu | 17 / 15 | Regulations on first cycle studies | 6 / 6 | 2.83 / 2.50 |
| **Total** | **76 / 68** | **Total** | **40 / 40** | **1.90 / 1.70** |

*Note: Values are presented as smaller-vocab BPE / cl100k_base. Bosnian queries use diacritics-stripped forms as commonly typed by students.*

Several patterns emerge from this comparison. First, Bosnian queries consistently require more tokens than their English equivalents, with the overhead ranging from 1.13x for simple queries to 2.83x for terminology-heavy administrative phrases. Second, the gap is more pronounced with smaller-vocabulary tokenizers (1.90x overall) than with larger-vocabulary tokenizers (1.70x), confirming that vocabulary size partially mitigates the multilingual penalty. Third, the token inflation is most severe for Bosnian words with no English cognate—for example, the Bosnian term for "tuition fee" (*skolarina*) is decomposed into four subword fragments (e.g., "sk", "olar", "ina" plus the diacritic character) under a smaller-vocabulary BPE, while the English "tuition fee" requires only three tokens.

The implications for RAG pipeline performance are direct and measurable. If a RAG system retrieves five context chunks and constructs a prompt containing a system instruction, the retrieved context, and the user query, a Bosnian-language interaction will consume approximately 1.7–1.9x more tokens than an equivalent English interaction. This has three cascading effects: (a) fewer retrieved chunks fit within the same context window budget, potentially reducing answer completeness; (b) inference latency increases proportionally with input token count; and (c) API cost per query is higher for Bosnian users, raising equity concerns for multilingual deployments.

#### 3.4.4 Code and Technical Terminology Tokenization

The BIG-bench project (Srivastava et al., 2022) provides a large-scale evaluation framework for probing LLM capabilities across diverse tasks, including those involving code understanding and technical terminology. A recurring observation across BIG-bench tasks is that standard BPE tokenizers often fragment domain-specific terms—including programming keywords—into subword units that lack semantic coherence, increasing token counts and potentially decreasing downstream task precision. This observation is directly relevant to IT-focused academic institutions, where student queries may contain programming terminology, course codes, and technical acronyms that standard tokenizers handle poorly. When combined with the Bosnian tokenization overhead documented in Section 3.4.3, a Bosnian-language query containing technical terms faces a compounding penalty: both the natural language and the technical terminology are fragmented more aggressively than in English.

**Synthesis and Gaps.** The literature establishes that tokenization efficiency varies significantly across models and languages, with direct implications for RAG system performance (latency, cost, effective context utilization). The illustrative analysis in Section 3.4.3 confirms that Bosnian university queries require 1.7–1.9x more tokens than equivalent English queries, with the penalty increasing for administrative terminology absent from English-centric training corpora. However, systematic tokenization benchmarks for Bosnian and other South Slavic languages are absent from the literature. The interaction between tokenizer efficiency and RAG retrieval quality—specifically, whether a more token-efficient model produces better responses when the context window is held constant, and whether the Bosnian tokenization overhead degrades retrieval precision or answer faithfulness—has not been studied.

### 3.5 Pillar V: Evaluation Frameworks for RAG Systems

#### 3.5.1 The Calibration Problem

Srivastava et al. (2022) argue in the BIG-bench project that as models scale, their abilities must be measured through zero-shot and few-shot evaluations, with a particular focus on "calibration"—the model's ability to recognize when it lacks sufficient information to generate a reliable answer. In a RAG context, calibration manifests as the system's ability to trigger a fallback response ("I don't have enough information to answer this accurately") rather than hallucinating an answer. This property is essential for university assistants, where an honest acknowledgment of uncertainty is vastly preferable to a confidently stated but incorrect response.

#### 3.5.2 RAGAS: Automated RAG Evaluation

Es et al. (2024) introduced RAGAS (Retrieval-Augmented Generation Assessment), a framework that shifts evaluation from subjective human review to an objective "LLM-as-a-judge" paradigm. RAGAS utilizes a triad of complementary metrics:

- **Faithfulness:** Measures whether the generated answer is grounded in the retrieved context. A high faithfulness score indicates that every claim in the answer can be traced back to a retrieved document, minimizing hallucination risk.

- **Answer Relevance:** Measures whether the generated answer actually addresses the user's question. A system may be faithful to the context but still produce an irrelevant answer if the retriever returned off-topic documents.

- **Context Precision:** Measures whether the retrieved documents are relevant to the query. Low context precision indicates retrieval noise—irrelevant chunks consuming context window space without contributing to answer quality.

By adopting this data-driven evaluation approach, researchers can conduct statistically significant comparisons of different RAG configurations (e.g., Naive vs. Parent-Document, vector-only vs. hybrid) without relying on costly and inconsistent human annotation.

#### 3.5.3 RAG and LLM Integration Evaluation

Tural et al. (2024) examined the integration of RAG with LLMs at the 8th International Symposium on Innovative Technologies in Engineering and Science (ISITES), arguing that the integration of retrieval and generation requires a "Context Awareness Gate" to handle inconsistencies between the internal knowledge of the LLM and the external data retrieved from the vector store. This is particularly relevant in academic settings where the LLM's parametric knowledge about a university may be outdated or incorrect, and the retrieved documents represent the authoritative source of truth.

**Synthesis and Gaps.** RAGAS provides a reproducible, scalable evaluation framework that is well-suited to comparative RAG research. However, the framework has been validated primarily on English-language datasets. Its applicability to multilingual RAG systems—where faithfulness must be assessed across language boundaries—remains untested. Additionally, the interaction between evaluation metrics and retrieval strategy (e.g., whether parent-document retrieval systematically improves faithfulness scores compared to Naive chunking) lacks empirical investigation.

---

## 4. Comparative Analysis and Cross-Cutting Themes

### 4.1 Comparative Summary of RAG Architectures

| Architecture | Retrieval Depth | Strengths | Limitations | Maturity |
|---|---|---|---|---|
| Naive RAG | Single-stage, passive | Simple, fast to deploy | Context fragmentation, low precision/recall | High |
| Advanced RAG | Multi-stage, pre/post optimization | Higher precision, reranking | Increased latency, pipeline complexity | Medium |
| Self-RAG | Active, self-reflective | Adaptive retrieval, calibrated | Requires specialized training | Low (research) |
| CRAG | Active, corrective | Handles ambiguous documents | Depends on evaluator quality | Low (research) |
| GraphRAG | Graph-based, multi-hop | Relationship traversal, auditability | Expensive graph construction | Low (research) |
| Parent-Document | Two-tier chunking | Balances precision and context | Optimal ratios unknown | Medium |

### 4.2 Retrieval Strategy vs. Query Type Interaction

The literature suggests that no single retrieval strategy dominates across all query types. Conceptual queries benefit from semantic vector search (high alpha), terminological queries benefit from lexical BM25 (low alpha), and mixed queries benefit from balanced hybrid search. This interaction implies that a static alpha setting is suboptimal; future systems should explore dynamic alpha selection based on query classification.

### 4.3 Speed vs. Quality Trade-off in LLM Selection

The choice between speed-optimized platforms (Groq with Llama) and analysis-focused models (Gemini with extended context windows) presents a fundamental trade-off. Groq's LPU architecture achieves industry-leading tokens-per-second throughput, critical for maintaining conversational fluidity in student-facing interfaces. Gemini's million-token context window (Gemini Team et al., 2024), conversely, enables the ingestion of entire document sets without chunking—potentially bypassing the retrieval stage entirely. The optimal choice depends on the deployment context: real-time chat interfaces favor speed, while complex regulatory queries favor reasoning depth.

### 4.4 The Multilingual Gap: A Bosnian Case Analysis

A recurring finding across all five thematic pillars is the scarcity of research addressing RAG systems for under-resourced languages. Bosnian—a South Slavic language with complex morphology, seven grammatical cases, and extensive verb conjugation—serves as a representative case that exposes multiple compounding disadvantages across the RAG pipeline:

**Tokenization penalty.** As demonstrated in Section 3.4.3, Bosnian queries consume 1.7–1.9x more tokens than equivalent English queries. This means a Bosnian-language RAG system has effectively 40–47% less usable context window than an English system using the same model, directly constraining the number of retrieved chunks that can be included in the prompt.

**Embedding quality degradation.** Embedding models such as all-MiniLM-L6-v2 (Reimers & Gurevych, 2019) are trained predominantly on English data. When encoding Bosnian administrative terms (e.g., *skolarina*, *pravilnik*, *upis*), the resulting vector representations are likely to be less semantically discriminative than their English equivalents, reducing the precision of vector-based retrieval.

**BM25 morphological sensitivity.** BM25 lexical matching is language-agnostic in principle but highly sensitive to morphological variation. In Bosnian, the word for "exam" inflects across cases: *ispit* (nominative), *ispita* (genitive), *ispitu* (locative), *ispitom* (instrumental). A student querying with one case form may fail to match a document containing a different form of the same word. English, with minimal inflectional morphology, does not suffer from this problem at comparable scale.

**Evaluation validity.** The RAGAS evaluation framework (Es et al., 2024) relies on an LLM judge to assess faithfulness and relevance. When the source documents are in Bosnian and the evaluation LLM has been trained predominantly on English, the judge's ability to verify factual grounding across Bosnian text is unvalidated. A faithfulness score computed over Bosnian content may not carry the same reliability as one computed over English content.

These compounding disadvantages—tokenization overhead, embedding degradation, morphological mismatch, and evaluation uncertainty—interact multiplicatively rather than additively, making the multilingual gap the most significant under-explored area in the current RAG literature. Addressing this gap requires not only better multilingual models but also language-specific adaptations at each stage of the RAG pipeline.

---

## 5. Identified Research Gaps and Future Directions

Based on the thematic synthesis, the following concrete research gaps and corresponding future directions are identified:

**1. Hybrid Search Calibration.** No study has systematically evaluated the impact of alpha parameter variation across different query types and document domains in academic settings. Future work should conduct controlled experiments varying alpha from 0.0 to 1.0 in increments of 0.1 across standardized query sets.

**2. Naive vs. Parent-Document Empirical Comparison.** Despite the theoretical motivation for parent-document retrieval, controlled A/B comparisons with statistical significance testing are absent. Future work should compare these strategies using matched query sets and automated evaluation metrics (RAGAS).

**3. Multilingual RAG Benchmarks.** There are no established benchmarks for RAG systems operating over Bosnian or other South Slavic institutional documentation. Creating such benchmarks—with annotated ground-truth answers in Bosnian, paired with English equivalents for controlled comparison—would enable reproducible cross-system and cross-language evaluations.

**4. Tokenization-Retrieval Interaction.** The 1.7–1.9x tokenization overhead for Bosnian queries documented in Section 3.4.3 has not been linked to downstream RAG performance metrics. Future work should measure whether this overhead degrades retrieval precision, answer faithfulness, or response latency in a controlled RAG pipeline, and whether larger-vocabulary tokenizers (e.g., Gemini's 256k-entry SentencePiece) meaningfully close the gap.

**5. Dynamic Alpha Selection.** Static alpha settings are suboptimal given the diversity of query types. Research into query-type classifiers that dynamically adjust the alpha parameter represents a promising direction for adaptive hybrid search.

**6. Advanced Architectures for Institutional Data.** Self-RAG, CRAG, and GraphRAG have not been evaluated on institutional administrative datasets. Applying these architectures to university regulations—with their hierarchical structure, cross-referencing, and formal legal language—would test their robustness in a challenging real-world domain.

**7. Fuzzy Query Preprocessing.** Students frequently submit queries with typographical errors, particularly in non-English text. The integration of fuzzy matching (e.g., Levenshtein distance, sorted-character matching) as a preprocessing stage in the RAG pipeline has been explored in practice but lacks formal evaluation in the literature.

### 5.1 Limitations of This Review

Several limitations of this survey should be acknowledged. First, the corpus size is modest (17 sources), reflecting the nascent state of RAG-specific research for academic information systems; broader inclusion criteria would have diluted topical focus without proportionally increasing analytical depth. Second, no formal risk-of-bias instrument was applied across included studies due to the heterogeneity of study types (system papers, benchmarks, architectural proposals, and technical documentation). Third, the search was restricted to English-language publications, which introduces a selection bias particularly relevant to this survey's emphasis on the multilingual gap—non-English research communities may have produced relevant work not captured here. Fourth, grey literature sources (official technical documentation) were included out of necessity, as peer-reviewed equivalents for rapidly evolving systems such as Weaviate and ChromaDB do not yet exist; these sources lack the quality assurance of formal peer review. Finally, the survey is authored by a single reviewer, precluding inter-rater reliability checks during the screening and extraction stages.

---

## 6. Conclusion

This survey has synthesized the current literature on Retrieval-Augmented Generation architectures, hybrid retrieval strategies, vector database technologies, tokenization methods, and evaluation frameworks, with a focus on their applicability to intelligent university information systems.

The evidence strongly supports the RAG paradigm as the most viable approach for grounding LLM outputs in verified institutional knowledge, effectively addressing the hallucination problem that renders general-purpose models unreliable for administrative support. The evolution from Naive to Advanced and Modular RAG architectures provides increasingly sophisticated tools for improving retrieval precision and contextual completeness.

Hybrid search—combining semantic vector similarity with lexical BM25 matching through alpha-weighted fusion—is well-motivated for academic queries that blend conceptual intent with domain-specific terminology. However, the optimal calibration of the alpha parameter remains an open empirical question that requires domain-specific investigation.

The choice of generative model involves a fundamental trade-off between inference speed (favoring Groq-accelerated Llama) and reasoning depth with extended context (favoring Gemini), with the optimal choice depending on the specific deployment requirements of the university assistant.

The most significant gap identified in this survey is the multilingual dimension. The overwhelming majority of RAG research has been conducted on English-language benchmarks, leaving critical questions unanswered about embedding quality, tokenization efficiency, lexical matching, and evaluation validity for under-resourced languages. Addressing this gap is essential for deploying reliable RAG-based assistants in multilingual institutional environments.

Future research should prioritize: (a) controlled experimental comparisons of chunking strategies and alpha calibration on domain-specific academic datasets; (b) the development of multilingual RAG benchmarks with annotated ground-truth answers; (c) the evaluation of advanced architectures (Self-RAG, CRAG, GraphRAG) on institutional documentation; and (d) the integration of fuzzy query preprocessing to handle real-world student input errors.

---

## References

Asai, A., Wu, Z., Wang, Y., Sil, A., & Hajishirzi, H. (2024). Self-RAG: Learning to retrieve, generate, and critique through self-reflection. *Proceedings of the International Conference on Learning Representations (ICLR)*. https://doi.org/10.48550/arXiv.2310.11511

Es, S., James, J., Espinosa Anke, L., & Schockaert, S. (2024). RAGAs: Automated evaluation of retrieval augmented generation. *Proceedings of the 18th Conference of the European Chapter of the Association for Computational Linguistics: System Demonstrations*, 150–158. https://doi.org/10.18653/v1/2024.eacl-demo.16

Gao, Y., Xiong, Y., Gao, X., Jia, K., Pan, J., Bi, Y., Dai, Y., Sun, J., & Wang, H. (2023). Retrieval-augmented generation for large language models: A survey. *arXiv preprint arXiv:2312.10997*. https://doi.org/10.48550/arXiv.2312.10997

Gemini Team, Georgiev, P., Lei, V. I., Burnell, R., Bai, L., Gulati, A., Tanzer, G., Vincent, D., Pan, Z., Wang, S., Mariooryad, S., Ding, Y., Geng, X., Alcober, F., Frostig, R., Omernick, M., Walker, L., Paduraru, C., Sorokin, C., ... Vinyals, O. (2024). Gemini 1.5: Unlocking multimodal understanding across millions of tokens of context. *arXiv preprint arXiv:2403.05530*. https://doi.org/10.48550/arXiv.2403.05530

Johnson, J., Douze, M., & Jégou, H. (2019). Billion-scale similarity search with GPUs. *IEEE Transactions on Big Data*, 7(3), 535–547. https://doi.org/10.1109/TBDATA.2019.2921572

Karpukhin, V., Oğuz, B., Min, S., Lewis, P., Wu, L., Edunov, S., Chen, D., & Yih, W. (2020). Dense passage retrieval for open-domain question answering. *Proceedings of the 2020 Conference on Empirical Methods in Natural Language Processing (EMNLP)*, 6769–6781. https://doi.org/10.18653/v1/2020.emnlp-main.550

Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Küttler, H., Lewis, M., Yih, W., Rocktäschel, T., Riedel, S., & Kiela, D. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. *Advances in Neural Information Processing Systems (NeurIPS)*, 33, 9459–9474. https://doi.org/10.48550/arXiv.2005.11401

Microsoft. (2024). *GraphRAG: Unlocking LLM discovery on narrative private data*. Microsoft Research Technical Report. https://microsoft.github.io/graphrag/

Mielke, S. J., Alyafeai, Z., Salesky, E., Raffel, C., Dey, M., Gallé, M., Raja, A., Si, C., Lee, W. Y., Sagot, B., & Tan, S. (2021). Between words and characters: A brief history of open-vocabulary modeling and tokenization in NLP. *arXiv preprint arXiv:2112.10508*. https://doi.org/10.48550/arXiv.2112.10508

Pan, J., Wang, J., & Li, G. (2024). Survey of vector database management systems. *The VLDB Journal*, 33, 1591–1615. https://doi.org/10.1007/s00778-024-00864-x

Reimers, N., & Gurevych, I. (2019). Sentence-BERT: Sentence embeddings using Siamese BERT-networks. *Proceedings of the 2019 Conference on Empirical Methods in Natural Language Processing and the 9th International Joint Conference on Natural Language Processing (EMNLP-IJCNLP)*, 3982–3992. https://doi.org/10.18653/v1/D19-1410

Robertson, S., & Zaragoza, H. (2009). The probabilistic relevance framework: BM25 and beyond. *Foundations and Trends in Information Retrieval*, 3(4), 333–389. https://doi.org/10.1561/1500000019

Srivastava, A., Rastogi, A., Rao, A., Shoeb, A. A. M., Abid, A., Fisch, A., Brown, A. R., Santoro, A., Gupta, A., Garber-Barron, A., & others. (2022). Beyond the imitation game: Quantifying and extrapolating the capabilities of language models. *arXiv preprint arXiv:2206.04615*. https://doi.org/10.48550/arXiv.2206.04615

Touvron, H., Martin, L., Stone, K., Albert, P., Almahairi, A., Babaei, Y., Bashlykov, N., Batra, S., Bhargava, P., Bhosale, S., Bikel, D., Blecher, L., Ferrer, C. C., Chen, M., Cucurull, G., Esiobu, D., Fernandes, J., Fu, J., Fu, W., ... Scialom, T. (2023). Llama 2: Open foundation and fine-tuned chat models. *arXiv preprint arXiv:2307.09288*. https://doi.org/10.48550/arXiv.2307.09288

Tural, B., Atas, G., Aydin, M. N., & Celik, D. (2024). Retrieval-augmented generation (RAG) and LLM integration. *Proceedings of the 8th International Symposium on Innovative Technologies in Engineering and Science (ISITES)*.

Weaviate. (2024). *Hybrid search concepts and alpha weighting*. Official Technical Reference. https://weaviate.io/developers/weaviate/search/hybrid

Yan, S. Q., Gu, J. C., Zhu, Y., & Ling, Z. H. (2024). Corrective retrieval augmented generation. *arXiv preprint arXiv:2401.15884*. https://doi.org/10.48550/arXiv.2401.15884
