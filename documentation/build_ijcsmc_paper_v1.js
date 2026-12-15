const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, AlignmentType, Table, TableRow, TableCell,
  WidthType, BorderStyle, HeadingLevel, TabStopType, LevelFormat, ShadingType,
} = require("docx");

const F = "Times New Roman";
const pt = (n) => n * 2;
// A4, margins per IJCSMC template: top 19mm, bottom 43mm, left/right 14.32mm
const PAGE = { width: 11906, height: 16838 };
const MARGIN = { top: 1077, bottom: 2438, left: 812, right: 812 };
const TEXT_W = PAGE.width - MARGIN.left - MARGIN.right; // 10282

const r = (text, o = {}) => new TextRun({ text, font: F, size: pt(10), ...o });

// Body paragraph: 10pt, justified, first-line indent. Accepts string or runs.
const P = (content, o = {}) =>
  new Paragraph({
    alignment: AlignmentType.JUSTIFIED,
    indent: { firstLine: 202 },
    spacing: { after: 0, line: 240 },
    children: typeof content === "string" ? [r(content)] : content,
    ...o,
  });

const H1 = (num, text) =>
  new Paragraph({
    heading: HeadingLevel.HEADING_1,
    alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: num ? `${num}. ${text}` : text, font: F, size: pt(10), smallCaps: true })],
  });

const H2 = (letter, text) =>
  new Paragraph({
    heading: HeadingLevel.HEADING_2,
    children: [new TextRun({ text: `${letter}.  ${text}`, font: F, size: pt(10), italics: true })],
  });

const bullet = (content) =>
  new Paragraph({
    numbering: { reference: "bullets", level: 0 },
    alignment: AlignmentType.JUSTIFIED,
    spacing: { after: 0 },
    children: typeof content === "string" ? [r(content)] : content,
  });

const numbered = (content) =>
  new Paragraph({
    numbering: { reference: "nums", level: 0 },
    alignment: AlignmentType.JUSTIFIED,
    spacing: { after: 0 },
    children: typeof content === "string" ? [r(content)] : content,
  });

// "Label. rest" with italic label, used for RQ/H items
const labeled = (label, rest) => [r(label, { italics: true }), r(" " + rest)];

const tableCaption = (num, text) => [
  new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { before: 200, after: 0 }, keepNext: true,
    children: [new TextRun({ text: `TABLE ${num}`, font: F, size: pt(8) })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { after: 80 }, keepNext: true,
    children: [new TextRun({ text, font: F, size: pt(8), smallCaps: true })],
  }),
];

const thin = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };

function makeTable(widths, rows) {
  const total = widths.reduce((a, b) => a + b, 0);
  return new Table({
    width: { size: total, type: WidthType.DXA },
    columnWidths: widths,
    alignment: AlignmentType.CENTER,
    rows: rows.map((cells, ri) =>
      new TableRow({
        tableHeader: ri === 0,
        cantSplit: true,
        children: cells.map((txt, ci) =>
          new TableCell({
            width: { size: widths[ci], type: WidthType.DXA },
            borders: {
              top: ri <= 1 ? thin : none,
              bottom: ri === rows.length - 1 ? thin : none,
              left: none, right: none,
            },
            margins: { top: 30, bottom: 30, left: 80, right: 80 },
            children: [new Paragraph({
              spacing: { after: 0 },
              keepNext: ri < rows.length - 1,
              children: [new TextRun({ text: txt, font: F, size: pt(9), bold: ri === 0 })],
            })],
          })
        ),
      })
    ),
  });
}

const spacer = () => new Paragraph({ spacing: { after: 0 }, children: [r("")] });

// Display equation with right-aligned number
const equation = (runs, num) =>
  new Paragraph({
    spacing: { before: 120, after: 120 },
    tabStops: [
      { type: TabStopType.CENTER, position: Math.round(TEXT_W / 2) },
      { type: TabStopType.RIGHT, position: TEXT_W },
    ],
    children: [r("\t"), ...runs, r(`\t(${num})`)],
  });

// ---------- References (IEEE style, 8pt, hanging [n]) ----------
const rr = (text, o = {}) => new TextRun({ text, font: F, size: pt(8), ...o });
const REFS = [
  [rr("P. Lewis, E. Perez, A. Piktus, F. Petroni, V. Karpukhin, N. Goyal, H. Küttler, M. Lewis, W. Yih, T. Rocktäschel, S. Riedel, and D. Kiela, “Retrieval-augmented generation for knowledge-intensive NLP tasks,” in "), rr("Advances in Neural Information Processing Systems", { italics: true }), rr(", vol. 33, 2020, pp. 9459–9474.")],
  [rr("Y. Gao, Y. Xiong, X. Gao, K. Jia, J. Pan, Y. Bi, Y. Dai, J. Sun, M. Wang, and H. Wang, “Retrieval-augmented generation for large language models: A survey,” arXiv preprint arXiv:2312.10997, 2023.")],
  [rr("Y. A. Malkov and D. A. Yashunin, “Efficient and robust approximate nearest neighbor search using hierarchical navigable small world graphs,” "), rr("IEEE Trans. Pattern Anal. Mach. Intell.", { italics: true }), rr(", vol. 42, no. 4, pp. 824–836, 2020.")],
  [rr("S. Robertson and H. Zaragoza, “The probabilistic relevance framework: BM25 and beyond,” "), rr("Foundations and Trends in Information Retrieval", { italics: true }), rr(", vol. 3, no. 4, pp. 333–389, 2009.")],
  [rr("(2024) Weaviate Documentation – Hybrid search. [Online]. Available: https://weaviate.io/developers/weaviate/search/hybrid")],
  [rr("H. Touvron, L. Martin, K. Stone, "), rr("et al.", { italics: true }), rr(", “Llama 2: Open foundation and fine-tuned chat models,” arXiv preprint arXiv:2307.09288, 2023.")],
  [rr("A. Grattafiori, A. Dubey, A. Jauhri, "), rr("et al.", { italics: true }), rr(", “The Llama 3 herd of models,” arXiv preprint arXiv:2407.21783, 2024.")],
  [rr("Gemini Team, P. Georgiev, V. I. Lei, "), rr("et al.", { italics: true }), rr(", “Gemini 1.5: Unlocking multimodal understanding across millions of tokens of context,” arXiv preprint arXiv:2403.05530, 2024.")],
  [rr("S. J. Mielke, Z. Alyafeai, E. Salesky, C. Raffel, M. Dey, M. Gallé, A. Raja, C. Si, W. Y. Lee, B. Sagot, and S. Tan, “Between words and characters: A brief history of open-vocabulary modeling and tokenization in NLP,” arXiv preprint arXiv:2112.10508, 2021.")],
  [rr("A. Asai, Z. Wu, Y. Wang, A. Sil, and H. Hajishirzi, “Self-RAG: Learning to retrieve, generate, and critique through self-reflection,” in "), rr("Proc. Int. Conf. Learning Representations (ICLR)", { italics: true }), rr(", 2024.")],
  [rr("S.-Q. Yan, J.-C. Gu, Y. Zhu, and Z.-H. Ling, “Corrective retrieval augmented generation,” arXiv preprint arXiv:2401.15884, 2024.")],
  [rr("D. Edge, H. Trinh, N. Cheng, J. Bradley, A. Chao, A. Mody, S. Truitt, and J. Larson, “From local to global: A graph RAG approach to query-focused summarization,” Microsoft Research, arXiv preprint arXiv:2404.16130, 2024.")],
  [rr("A. Srivastava, A. Rastogi, A. Rao, "), rr("et al.", { italics: true }), rr(", “Beyond the imitation game: Quantifying and extrapolating the capabilities of language models,” "), rr("Transactions on Machine Learning Research", { italics: true }), rr(", 2023.")],
  [rr("S. Es, J. James, L. Espinosa Anke, and S. Schockaert, “RAGAs: Automated evaluation of retrieval augmented generation,” in "), rr("Proc. 18th Conf. European Chapter of the Association for Computational Linguistics: System Demonstrations", { italics: true }), rr(", 2024, pp. 150–158.")],
  [rr("B. Tural, "), rr("et al.", { italics: true }), rr(", “Retrieval-augmented generation (RAG) and LLM integration,” in "), rr("Proc. 8th Int. Symp. Innovative Technologies in Engineering and Science (ISITES)", { italics: true }), rr(", 2024.")],
  [rr("N. Reimers and I. Gurevych, “Sentence-BERT: Sentence embeddings using Siamese BERT-networks,” in "), rr("Proc. Conf. Empirical Methods in Natural Language Processing and Int. Joint Conf. Natural Language Processing (EMNLP-IJCNLP)", { italics: true }), rr(", 2019, pp. 3982–3992.")],
];

// ---------- Content ----------
const children = [];

// Title & authors
children.push(new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { after: 200 },
  children: [new TextRun({ text: "Evaluation and Optimization of RAG Architectures for Intelligent University Information Systems", font: F, size: pt(24) })],
}));
children.push(new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { after: 60 },
  children: [r("Faris Gigić", { size: pt(11) }), r("1", { size: pt(11), superScript: true }), r(", Dino Kečo", { size: pt(11) }), r("2", { size: pt(11), superScript: true })],
}));
for (const [n, aff] of [["1", "Department of Information Technologies, International Burch University, Bosnia and Herzegovina"], ["2", "Department of Information Technologies, International Burch University, Bosnia and Herzegovina"]]) {
  children.push(new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { after: 0 },
    children: [r(n, { italics: true, superScript: true }), r(aff, { italics: true })],
  }));
}
children.push(new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { after: 240 },
  children: [
    new TextRun({ text: "1", font: "Courier New", size: pt(9), superScript: true }),
    new TextRun({ text: "[first author email]; ", font: "Courier New", size: pt(9) }),
    new TextRun({ text: "2", font: "Courier New", size: pt(9), superScript: true }),
    new TextRun({ text: "[second author email]", font: "Courier New", size: pt(9) }),
  ],
}));

// Abstract & keywords, framed by rules as in the template
const abs = (label, text, o = {}) => new Paragraph({
  alignment: AlignmentType.JUSTIFIED,
  spacing: { before: 60, after: 60 },
  ...o,
  children: [
    new TextRun({ text: label, font: F, size: pt(9), bold: true, italics: true }),
    new TextRun({ text, font: F, size: pt(9), bold: true, italics: true }),
  ],
});
children.push(abs("Abstract— ",
  "Large Language Models (LLMs) deployed for university administrative support frequently produce factually incorrect statements (“hallucinations”) about institutional regulations, tuition fees and examination procedures. This paper presents the design and evaluation framework of a Retrieval-Augmented Generation (RAG) assistant grounded in the official documentation of International Burch University (IBU). Two retrieval strategies are compared: Naive RAG with fixed 800-character chunks and Parent-Document Retrieval, in which 400-character child chunks are used for matching while 2000-character parent chunks are passed to the generator. Retrieval is performed by a hybrid engine that linearly combines dense vector similarity (ChromaDB) with lexical BM25 scoring through a tunable α parameter, and a two-stage fuzzy query processor corrects typographical errors common in Bosnian-language input. Two LLM providers are benchmarked, Groq (Llama 3.3 70B) and Google Gemini 2.0 Flash, and input and output token consumption, latency and generation throughput are recorded for each query. Every interaction is logged with twelve variables, including latency, similarity score, token counts and fallback status. Retrieval quality is assessed against manually annotated source passages for a set of 50 standardized questions. The framework enables a quantitative assessment of the trade-off between retrieval depth and generation speed and provides a blueprint for reliable, low-hallucination academic assistants in specialized institutional settings.",
  { border: { top: { style: BorderStyle.SINGLE, size: 6, color: "000000", space: 4 } } }));
children.push(abs("Keywords— ",
  "Retrieval-Augmented Generation, Hybrid Search, BM25, Large Language Models, Tokenization Efficiency, Academic Chatbots",
  { border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: "000000", space: 4 } }, spacing: { before: 60, after: 120 } }));

// I. Introduction
children.push(H1("I", "Introduction"));
children.push(P("The rapid advancement of Large Language Models (LLMs) has transformed automated student support. In an academic environment where precision is paramount, however, generic models often “hallucinate”, generating confident but incorrect statements about university regulations, tuition fees and administrative procedures. Retrieval-Augmented Generation (RAG) bridges the gap between generative capability and factual reliability by grounding the model in a verified document collection before a response is produced [1]. This study explores the implementation and optimization of RAG within the context of International Burch University (IBU), Sarajevo."));
children.push(P("The primary motivation stems from the growing complexity of university documentation. Students must navigate extensive PDF rulebooks and heterogeneous web sources, and traditional keyword search frequently fails to capture the semantic nuance of natural-language questions. A vector-based knowledge assistant can centralize access to institutional knowledge and provide immediate, accurate and context-aware support."));
children.push(P("Several technical challenges nevertheless remain. Standard Naive RAG suffers from context fragmentation, where small chunks lose the broader meaning of the source document [2]. Lexical search (BM25) and semantic vector search have complementary strengths that are rarely balanced for low-resource languages such as Bosnian. Moreover, for an IT-oriented university, the tokenization efficiency of technical queries constitutes a relevant dimension of performance and cost."));
children.push(P("The objective of this work is to evaluate and optimize a RAG architecture for intelligent university information systems. Its contributions are as follows:"));
children.push(bullet("a comparison of retrieval accuracy and efficiency between Naive RAG and Parent-Document Retrieval;"));
children.push(bullet("an analysis of hybrid search effectiveness as a function of the α balance between semantic and lexical retrieval;"));
children.push(bullet("a benchmark of response latency, token consumption and throughput for Groq (Llama 3.3 70B) and Google Gemini 2.0 Flash;"));
children.push(bullet("a two-stage fuzzy query-correction module that improves robustness to misspelled Bosnian queries."));
children.push(P("The remainder of the paper is organized as follows. Section II reviews related work. Section III states the research questions and hypotheses. Section IV describes the dataset, and Section V presents the system architecture and methodology. Section VI discusses the expected results, and Section VII concludes the paper."));

// II. Related Work
children.push(H1("II", "Related Work"));
children.push(H2("A", "Foundations and Taxonomy of RAG"));
children.push(P("Lewis et al. [1] established RAG by separating the reasoning engine from the knowledge source. Although LLMs possess strong linguistic capabilities, they cannot update their world knowledge without expensive retraining. By combining a pre-trained sequence-to-sequence transformer with a non-parametric dense vector index, RAG allows the model to look up information in a verified corpus prior to generation, substantially reducing factual hallucinations. This architecture is the technical blueprint for university assistants that must remain grounded in administrative documentation."));
children.push(P("Gao et al. [2] categorize the evolution of these systems into Naive, Advanced and Modular RAG. They show that Naive RAG suffers from low precision, retrieving irrelevant chunks, and low recall, failing to retrieve all necessary evidence. Advanced RAG counters these issues with pre-retrieval optimization and post-retrieval re-ranking, and the authors emphasize that the quality of the context supplied to the LLM is the primary determinant of answer quality. This taxonomy motivates the transition from simple vector search to multi-stage retrieval pipelines tailored to academic environments."));
children.push(H2("B", "Vector Stores and Hybrid Retrieval"));
children.push(P("Unlike relational databases that rely on exact string matching, vector stores embed documents in a high-dimensional space and perform Approximate Nearest Neighbour (ANN) search, so semantically related content can be found even when a query shares no keywords with it. Graph-based indices such as Hierarchical Navigable Small World (HNSW) graphs [3] provide sub-second retrieval over large collections and underpin modern engines including ChromaDB and Weaviate."));
children.push(P("Semantic similarity alone is often insufficient for administrative queries that depend on specific terminology. The probabilistic BM25 ranking function [4] remains a strong lexical baseline, and hybrid search combines it with dense retrieval through a weighting parameter α [5]: at α = 0 the system behaves as a keyword search engine, at α = 1 it is purely semantic, and intermediate values fuse both signals. This mechanism is central to the present work, since academic terms require both conceptual understanding and exact keyword matching."));
children.push(H2("C", "Generative Models"));
children.push(P("The generator dictates the reasoning depth of the system. The Llama family [6], [7] is a strong open-weight alternative to proprietary models; architectural refinements such as Grouped-Query Attention improve inference speed and memory efficiency, and when served on Groq’s Language Processing Units these models achieve very low latency, which is essential for a fluid conversational experience. Google’s Gemini family [8] follows a different paradigm; the Gemini 1.5 models are based on a sparse Mixture-of-Experts architecture with a context window of up to one million tokens. This long-context capability challenges traditional RAG, since an entire rulebook can be supplied in a single prompt, and “needle-in-a-haystack” experiments report near-perfect recall of facts embedded in very long inputs."));
children.push(H2("D", "Tokenization"));
children.push(P("Regardless of the model, input text is governed by tokenization. Mielke et al. [9] trace the history of open-vocabulary and subword modeling and discuss its implications for morphologically rich languages. For Slavic languages such as Bosnian, subword segmentation determines whether the root of a word is preserved across grammatical cases and suffixes. Vocabularies trained predominantly on English text tend to fragment both Bosnian words and programming keywords into many short units, which increases token counts, latency and cost. This observation justifies the IT-centric tokenization analysis performed in this study."));
children.push(H2("E", "Advanced RAG Architectures"));
children.push(P("Recent work has moved from passive retrieval to active, reflective pipelines. Self-RAG [10] trains the model to emit reflection tokens that critique retrieval quality and generation factuality, enabling an additional retrieval step when the context is insufficient. Corrective RAG (CRAG) [11] introduces a lightweight retrieval evaluator that labels retrieved documents as correct, incorrect or ambiguous and triggers a corrective loop, possibly including web search, when ambiguity is detected; this is relevant when university documents contain conflicting policies. Vector retrieval also struggles with multi-hop questions that require connecting entities across documents. GraphRAG [12] addresses this limitation by extracting a knowledge graph from unstructured text with an LLM, yielding traceable reasoning paths that are invisible in a purely vector-based space."));
children.push(H2("F", "Evaluation Frameworks"));
children.push(P("The BIG-bench project [13] argues that model capabilities must be measured through zero- and few-shot evaluation with attention to calibration, i.e. the ability of a model to recognize when it lacks sufficient information. RAGAS [14] operationalizes this for retrieval-augmented systems through an LLM-as-a-judge paradigm with three metrics: faithfulness, answer relevance and context precision. Tural et al. [15] further argue that integrating retrieval and generation requires mechanisms for reconciling inconsistencies between the internal knowledge of the LLM and external retrieved data. Following these works, the present study adopts a data-driven evaluation that enables statistically grounded comparisons between RAG configurations."));

// III. Research Questions and Hypotheses
children.push(H1("III", "Research Questions and Hypotheses"));
children.push(P("The study determines which combination of settings yields the most accurate and efficient responses when querying a local institutional knowledge base. Three research questions (RQ) are posed:"));
children.push(bullet(labeled("RQ1 – Hybrid search optimization.", "Does combining keyword-based search (BM25) with semantic vector search yield more precise results than either method in isolation?")));
children.push(bullet(labeled("RQ2 – Model architecture trade-offs.", "What are the differences in response latency, throughput, token consumption and answer correctness between Llama 3.3 70B served on Groq LPU hardware and Google Gemini 2.0 Flash?")));
children.push(bullet(labeled("RQ3 – Cross-lingual performance.", "How do retrieval and generation accuracy compare for student queries formulated in Bosnian versus English over the same institutional knowledge base?")));
children.push(P("The corresponding hypotheses (H) are:"));
children.push(bullet(labeled("H1 – Hybrid superiority.", "A balanced hybrid configuration (α = 0.5) is the most effective, as it simultaneously recognizes specific administrative terms and the general intent of the student’s question.")));
children.push(bullet(labeled("H2 – Speed versus depth.", "LPU-accelerated Llama 3.3 70B exhibits significantly lower latency and higher throughput than Gemini 2.0 Flash, while the difference in answer correctness between the two models is small.")));
children.push(bullet(labeled("H3 – Linguistic variance.", "Retrieval and generation accuracy differ between Bosnian and English queries, because the embedding model is trained predominantly on English data while the knowledge base is largely in Bosnian; the resulting gaps in semantic mapping and keyword matching are expected to be measurable in hit rate and fallback rate.")));

// IV. Dataset
children.push(H1("IV", "Dataset"));
children.push(P("The dataset consists of two parts: an internal knowledge base, which serves as the source of truth for the RAG system, and experimental interaction logs, which record system performance for statistical analysis."));
children.push(H2("A", "Internal Knowledge Base"));
children.push(P("The knowledge base comprises unstructured and semi-structured documents provided by IBU and covers the main pillars of student administration:"));
children.push(bullet(labeled("Institutional regulations:", "the official IBU study rulebook and the rulebook on final theses, written in formal legal language with a complex hierarchical structure.")));
children.push(bullet(labeled("Financial and administrative data:", "a JSON FAQ collection of 35 question–answer pairs with specific data points such as tuition fees, payment deadlines and bank account details.")));
children.push(bullet(labeled("Student guides:", "the Erasmus+ mobility guide and the eStudent information-system guide, which contain procedural, time-sensitive information.")));
children.push(P("The documents were indexed using two chunking schemes: naive chunking (800-character segments with 150-character overlap) and parent–child chunking (400-character child segments with 50-character overlap mapped to 2000-character parent segments with 200-character overlap)."));
children.push(H2("B", "Experimental Interaction Logs"));
children.push(P("During testing the system generates a dynamic dataset in which each query is recorded with the twelve variables listed in Table I. The logged inputs include well-formed natural-language questions, keyword-only queries (e.g. “ispit”) and queries with severe typographical errors (e.g. “kako da rpjiavm ispit”). The α parameter varies from 0.0 to 1.0 and the RAG type alternates between naive and parent-document retrieval, enabling direct comparison of retrieval quality. In the pilot sample of 38 interactions, latency ranges from 0.23 s to 41.4 s."));
children.push(...tableCaption("I", "Variables Recorded for Each Interaction"));
children.push(makeTable([2700, 7000], [
  ["Variable", "Description"],
  ["Timestamp", "UTC time of the interaction (ISO 8601)"],
  ["Question", "User query as submitted"],
  ["Model", "LLM used for generation (e.g. llama-3.3-70b-versatile)"],
  ["RAG_Type", "Retrieval strategy: naive or parent"],
  ["Alpha", "Hybrid weighting parameter α ∈ [0, 1]"],
  ["Input_Tokens", "Tokens in the full prompt (system prompt, context, question)"],
  ["Output_Tokens", "Tokens in the generated answer"],
  ["Latency", "End-to-end response time in seconds"],
  ["Similarity_Score", "Fused hybrid score of the top-ranked chunk, see (1)"],
  ["Tokens_Per_Second", "Generation throughput (output tokens / latency)"],
  ["Retrieved_Chunks", "Number of context chunks passed to the LLM"],
  ["Fallback_Used", "Whether the system fell back to a no-answer response"],
]));
children.push(spacer());
children.push(H2("C", "Data Relevance and Integrity"));
children.push(P("The dataset reflects real student behavior, including informal language and typographical errors. The Fallback_Used flag identifies the breaking points of the system and provides a transparent view of its reliability, while timestamped CSV storage keeps the data sequential and auditable."));

// V. Methodology
children.push(H1("V", "Methodology"));
children.push(H2("A", "System Architecture"));
children.push(P("A custom research application was developed in Python on top of the LangChain framework. Its pipeline consists of the following stages:"));
children.push(numbered([r("Ingestion: ", { italics: true }), r("PDF, HTML and JSON sources are loaded, split according to both chunking schemes and embedded with the all-MiniLM-L6-v2 sentence-transformer model [16]. Naive chunks and child chunks are stored in separate ChromaDB collections, and parent chunks are kept in a document store.")]));
children.push(numbered([r("Query processing: ", { italics: true }), r("a fuzzy correction module built on a vocabulary of all words with four or more characters from the knowledge base replaces misspelled tokens. Stage one uses the normalized edit-distance similarity of the RapidFuzz library (threshold 82%) to catch ordinary typos, e.g. “skolarnia” → “školarina”; stage two applies the same measure to alphabetically sorted characters (threshold 85%) to catch scrambled words, e.g. “rpjiavm” → “prijava”.")]));
children.push(numbered([r("Hybrid retrieval: ", { italics: true }), r("for each candidate chunk d and query q, the cosine relevance score s"), r("vec", { subScript: true }), r(" and the min–max normalized BM25 score s"), r("bm25", { subScript: true }), r(" are fused according to (1); chunks with a fused score below 0.3 are discarded, the top-k remaining chunks (k = 5) are selected, and in parent-document mode they are replaced by their parent segments.")]));
children.push(numbered([r("Generation: ", { italics: true }), r("the system prompt, retrieved context and question are sent to the selected LLM; input and output tokens are counted with the Llama 3 tokenizer for Groq, while for Gemini, whose tokenizer is not publicly released, the cl100k_base encoding is used as an approximation.")]));
children.push(numbered([r("Logging: ", { italics: true }), r("all variables in Table I are appended to thesis_data.csv, while full interaction records are stored as JSONL.")]));
children.push(equation([
  r("score(q, d) = α · s", { italics: false }), r("vec", { subScript: true }), r("(q, d) + (1 − α) · s"), r("bm25", { subScript: true }), r("(q, d)"),
], 1));
children.push(P("A Gradio-based research panel allows the researcher to switch the LLM provider, the RAG strategy and the α value in real time, while a command-line interface supports scripted test runs."));
children.push(H2("B", "Experimental Design"));
children.push(P("Table II summarizes the experimental factors, their levels and the metrics used to compare them."));
children.push(...tableCaption("II", "Experimental Evaluation Matrix"));
children.push(makeTable([2400, 3700, 3600], [
  ["Factor", "Levels", "Metrics"],
  ["Retrieval strategy", "Naive RAG, Parent-Document RAG", "Hit rate @ 5, MRR, input tokens"],
  ["Hybrid weight α", "0.0 (BM25), 0.5 (hybrid), 1.0 (vector)", "Hit rate @ 5, MRR, fallback rate"],
  ["LLM provider", "Groq Llama 3.3 70B, Gemini 2.0 Flash", "Latency, tokens/s, answer correctness"],
  ["Query form", "Correct, misspelled", "Hit rate @ 5, fallback rate"],
  ["Query language", "Bosnian, English", "Hit rate @ 5, answer correctness"],
]));
children.push(spacer());
children.push(H2("C", "Data Collection"));
children.push(P("Data are collected through a series of stress tests in which a set of 50 standardized student questions is submitted under different configurations. For every question, the knowledge-base passage(s) containing the correct answer are annotated manually in advance, which serves as the ground truth for retrieval evaluation:"));
children.push(bullet(labeled("Retrieval tests:", "identical questions are run with α = 0.0 (keyword only), 0.5 (hybrid) and 1.0 (vector only).")));
children.push(bullet(labeled("Model tests:", "each question is answered by Groq Llama 3.3 70B and Gemini 2.0 Flash to compare generation speed and token usage.")));
children.push(bullet(labeled("Correction tests:", "questions with intentional typos (e.g. “skolarnia” instead of “školarina”) verify whether the query processor restores the correct term and retrieves the relevant information.")));
children.push(bullet(labeled("Language tests:", "each question is also submitted in an English translation to compare retrieval and generation accuracy across languages.")));
children.push(H2("D", "Data Analysis"));
children.push(P("The collected logs are analyzed with pandas and SciPy using the following techniques:"));
children.push(bullet(labeled("Quantitative analysis:", "average latency and token counts are compared to identify the fastest and most cost-effective model.")));
children.push(bullet(labeled("Retrieval accuracy:", "hit rate @ 5 and mean reciprocal rank (MRR) are computed against the annotated passages for each α value and retrieval strategy. The logged similarity score is not used for this comparison, since the scale of the fused score in (1) depends on α.")));
children.push(bullet(labeled("Answer correctness:", "each generated answer is judged manually against the annotated passage as correct, partially correct or incorrect.")));
children.push(bullet(labeled("Comparative analysis:", "the fallback rate, i.e. the proportion of unanswered queries, is evaluated to assess the effectiveness of fuzzy correction and hybrid search.")));
children.push(bullet(labeled("Statistical testing:", "differences between two configurations are tested with the Mann–Whitney U test, differences across the three α levels with the Kruskal–Wallis test, and proportions such as fallback rate with the chi-square test, at a significance level of 0.05.")));

// VI. Expected Results and Discussion
children.push(H1("VI", "Expected Results and Discussion"));
children.push(P("The experiments are expected to yield a quantitative assessment of response latency, token consumption and retrieval precision across RAG configurations. In line with H1, the hybrid configuration should outperform both pure lexical and pure semantic retrieval, because administrative questions combine exact terms (e.g. ECTS, tuition) with paraphrased intent. Parent-document retrieval is expected to increase input token counts relative to naive chunking while providing more coherent context, so its benefit must be weighed against additional latency and cost."));
children.push(P("With respect to H2, Groq-hosted Llama is expected to deliver lower latency and higher throughput, whereas Gemini 2.0 Flash may handle longer regulatory contexts more thoroughly owing to its larger context window. Regarding H3, the predominantly English training data of the all-MiniLM-L6-v2 embedding model and of the tokenizers is expected to produce measurable differences between Bosnian and English queries, which the fuzzy query processor partially compensates for by reducing failures caused by misspellings."));

// VII. Conclusion
children.push(H1("VII", "Conclusion and Future Work"));
children.push(P("This paper presented the architecture and evaluation framework of a RAG-based assistant for academic support at International Burch University. The proposed system combines a ChromaDB-based hybrid engine, which balances semantic vector similarity with BM25 lexical precision, with a fuzzy query processor designed for misspelled Bosnian input. The experimental design allows the hypotheses on hybrid retrieval, model trade-offs and linguistic variance to be tested with ground-truth retrieval metrics and non-parametric statistical tests. If confirmed, the results will indicate that specialized, cost-effective assistants can serve institutional settings reliably by prioritizing context-aware retrieval over generative scale. Future research will address automated α scaling, evaluation with RAGAS metrics, and the extension of the framework to multimodal data such as scanned institutional documents."));

// References
children.push(H1(null, "References"));
children.push(...REFS.map((runs, i) => new Paragraph({
  alignment: AlignmentType.LEFT,
  spacing: { after: 0 },
  indent: { left: 397, hanging: 397 },
  tabStops: [{ type: TabStopType.LEFT, position: 397 }],
  children: [new TextRun({ text: `[${i + 1}]\t`, font: F, size: pt(8) }), ...runs],
})));

const doc = new Document({
  creator: "Faris Gigić",
  title: "Evaluation and Optimization of RAG Architectures for Intelligent University Information Systems",
  styles: {
    default: { document: { run: { font: F, size: pt(10) } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: F, size: pt(10), bold: false, color: "000000" },
        paragraph: { spacing: { before: 240, after: 80 }, keepNext: true, alignment: AlignmentType.CENTER, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: F, size: pt(10), italics: true, bold: false, color: "000000" },
        paragraph: { spacing: { before: 120, after: 60 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: {
    config: [
      { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 504, hanging: 216 } } } }] },
      { reference: "nums", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1)", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 504, hanging: 288 } } } }] },
    ],
  },
  sections: [{
    properties: { page: { size: PAGE, margin: MARGIN } },
    children,
  }],
});

Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(process.argv[2], buf);
  console.log("written", process.argv[2]);
});
