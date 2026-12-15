// IJCSMC paper — v2 with experimental results.
// Build:  NODE_PATH=<dir with node_modules/docx> node build_ijcsmc_paper.js IJCSMC_RAG_Paper.docx
// Figures: run  ../documentation/make_paper_figures.py  from chatbot/ first.
// Yellow-highlighted text = placeholder that depends on the author's manual grading.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, AlignmentType, Table, TableRow, TableCell,
  WidthType, BorderStyle, HeadingLevel, TabStopType, LevelFormat, ImageRun,
} = require("docx");

const F = "Times New Roman";
const pt = (n) => n * 2;
// A4, margins per IJCSMC template: top 19mm, bottom 43mm, left/right 14.32mm
const PAGE = { width: 11906, height: 16838 };
const MARGIN = { top: 1077, bottom: 2438, left: 812, right: 812 };
const TEXT_W = PAGE.width - MARGIN.left - MARGIN.right; // 10282

const r = (text, o = {}) => new TextRun({ text, font: F, size: pt(10), ...o });
const todo = (text, o = {}) => r(text, { highlight: "yellow", ...o });
const sub = (text) => r(text, { subScript: true });

// ---------- References: numbered automatically in order of first citation ----------
const rr = (text, o = {}) => new TextRun({ text, font: F, size: pt(8), ...o });
const it = (text) => rr(text, { italics: true });
const REF = {
  lewis: [rr("P. Lewis, E. Perez, A. Piktus, F. Petroni, V. Karpukhin, N. Goyal, H. Küttler, M. Lewis, W. Yih, T. Rocktäschel, S. Riedel, and D. Kiela, “Retrieval-augmented generation for knowledge-intensive NLP tasks,” in "), it("Advances in Neural Information Processing Systems"), rr(", vol. 33, 2020, pp. 9459–9474.")],
  gao: [rr("Y. Gao, Y. Xiong, X. Gao, K. Jia, J. Pan, Y. Bi, Y. Dai, J. Sun, M. Wang, and H. Wang, “Retrieval-augmented generation for large language models: A survey,” arXiv preprint arXiv:2312.10997, 2023.")],
  hnsw: [rr("Y. A. Malkov and D. A. Yashunin, “Efficient and robust approximate nearest neighbor search using hierarchical navigable small world graphs,” "), it("IEEE Trans. Pattern Anal. Mach. Intell."), rr(", vol. 42, no. 4, pp. 824–836, 2020.")],
  bm25: [rr("S. Robertson and H. Zaragoza, “The probabilistic relevance framework: BM25 and beyond,” "), it("Foundations and Trends in Information Retrieval"), rr(", vol. 3, no. 4, pp. 333–389, 2009.")],
  weaviate: [rr("(2024) Weaviate Documentation – Hybrid search. [Online]. Available: https://weaviate.io/developers/weaviate/search/hybrid")],
  llama2: [rr("H. Touvron, L. Martin, K. Stone, "), it("et al."), rr(", “Llama 2: Open foundation and fine-tuned chat models,” arXiv preprint arXiv:2307.09288, 2023.")],
  llama3: [rr("A. Grattafiori, A. Dubey, A. Jauhri, "), it("et al."), rr(", “The Llama 3 herd of models,” arXiv preprint arXiv:2407.21783, 2024.")],
  gptoss: [rr("OpenAI, “gpt-oss-120b & gpt-oss-20b model card,” arXiv preprint arXiv:2508.10925, 2025.")],
  groq: [rr("(2026) GroqCloud Documentation – Supported models. [Online]. Available: https://console.groq.com/docs/models")],
  gemini15: [rr("Gemini Team, P. Georgiev, V. I. Lei, "), it("et al."), rr(", “Gemini 1.5: Unlocking multimodal understanding across millions of tokens of context,” arXiv preprint arXiv:2403.05530, 2024.")],
  geminidocs: [rr("(2026) Google AI for Developers – Gemini API models. [Online]. Available: https://ai.google.dev/gemini-api/docs/models")],
  mielke: [rr("S. J. Mielke, Z. Alyafeai, E. Salesky, C. Raffel, M. Dey, M. Gallé, A. Raja, C. Si, W. Y. Lee, B. Sagot, and S. Tan, “Between words and characters: A brief history of open-vocabulary modeling and tokenization in NLP,” arXiv preprint arXiv:2112.10508, 2021.")],
  selfrag: [rr("A. Asai, Z. Wu, Y. Wang, A. Sil, and H. Hajishirzi, “Self-RAG: Learning to retrieve, generate, and critique through self-reflection,” in "), it("Proc. Int. Conf. Learning Representations (ICLR)"), rr(", 2024.")],
  crag: [rr("S.-Q. Yan, J.-C. Gu, Y. Zhu, and Z.-H. Ling, “Corrective retrieval augmented generation,” arXiv preprint arXiv:2401.15884, 2024.")],
  graphrag: [rr("D. Edge, H. Trinh, N. Cheng, J. Bradley, A. Chao, A. Mody, S. Truitt, and J. Larson, “From local to global: A graph RAG approach to query-focused summarization,” arXiv preprint arXiv:2404.16130, 2024.")],
  bigbench: [rr("A. Srivastava, A. Rastogi, A. Rao, "), it("et al."), rr(", “Beyond the imitation game: Quantifying and extrapolating the capabilities of language models,” "), it("Transactions on Machine Learning Research"), rr(", 2023.")],
  ragas: [rr("S. Es, J. James, L. Espinosa Anke, and S. Schockaert, “RAGAs: Automated evaluation of retrieval augmented generation,” in "), it("Proc. 18th Conf. European Chapter of the Association for Computational Linguistics: System Demonstrations"), rr(", 2024, pp. 150–158.")],
  tural: [rr("B. Tural, "), it("et al."), rr(", “Retrieval-augmented generation (RAG) and LLM integration,” in "), it("Proc. 8th Int. Symp. Innovative Technologies in Engineering and Science (ISITES)"), rr(", 2024.")],
  sbert: [rr("N. Reimers and I. Gurevych, “Sentence-BERT: Sentence embeddings using Siamese BERT-networks,” in "), it("Proc. Conf. Empirical Methods in Natural Language Processing and Int. Joint Conf. Natural Language Processing (EMNLP-IJCNLP)"), rr(", 2019, pp. 3982–3992.")],
  rapidfuzz: [rr("M. Bachmann, “RapidFuzz: Rapid fuzzy string matching in Python,” 2024. [Online]. Available: https://github.com/rapidfuzz/RapidFuzz")],
  mcnemar: [rr("Q. McNemar, “Note on the sampling error of the difference between correlated proportions or percentages,” "), it("Psychometrika"), rr(", vol. 12, no. 2, pp. 153–157, 1947.")],
  holm: [rr("S. Holm, “A simple sequentially rejective multiple test procedure,” "), it("Scandinavian Journal of Statistics"), rr(", vol. 6, no. 2, pp. 65–70, 1979.")],
  kappa: [rr("J. Cohen, “A coefficient of agreement for nominal scales,” "), it("Educational and Psychological Measurement"), rr(", vol. 20, no. 1, pp. 37–46, 1960.")],
  bgem3: [rr("J. Chen, S. Xiao, P. Zhang, K. Luo, D. Lian, and Z. Liu, “BGE M3-Embedding: Multi-lingual, multi-functionality, multi-granularity text embeddings through self-knowledge distillation,” arXiv preprint arXiv:2402.03216, 2024.")],
  me5: [rr("L. Wang, N. Yang, X. Huang, L. Yang, R. Majumder, and F. Wei, “Multilingual E5 text embeddings: A technical report,” arXiv preprint arXiv:2402.05672, 2024.")],
};
const order = [];
const c = (...keys) => keys.map((k) => {
  if (!REF[k]) throw new Error("unknown ref " + k);
  if (!order.includes(k)) order.push(k);
  return `[${order.indexOf(k) + 1}]`;
}).join(", ");

// ---------- Building blocks ----------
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

const labeled = (label, rest) => [r(label, { italics: true }), ...(typeof rest === "string" ? [r(" " + rest)] : [r(" "), ...rest])];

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

// Cells: plain string, or string starting with "§" = yellow placeholder.
function makeTable(widths, rows, { note } = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  const table = new Table({
    width: { size: total, type: WidthType.DXA },
    columnWidths: widths,
    alignment: AlignmentType.CENTER,
    rows: rows.map((cells, ri) =>
      new TableRow({
        tableHeader: ri === 0,
        cantSplit: true,
        children: cells.map((txt, ci) => {
          const ph = txt.startsWith("§");
          return new TableCell({
            width: { size: widths[ci], type: WidthType.DXA },
            borders: {
              top: ri <= 1 ? thin : none,
              bottom: ri === rows.length - 1 ? thin : none,
              left: none, right: none,
            },
            margins: { top: 30, bottom: 30, left: 80, right: 80 },
            children: [new Paragraph({
              spacing: { after: 0 },
              alignment: ci === 0 ? AlignmentType.LEFT : AlignmentType.CENTER,
              keepNext: ri < rows.length - 1,
              children: [new TextRun({ text: ph ? txt.slice(1) : txt, font: F, size: pt(8), bold: ri === 0, highlight: ph ? "yellow" : undefined })],
            })],
          });
        }),
      })
    ),
  });
  const out = [table];
  if (note) out.push(new Paragraph({ alignment: AlignmentType.LEFT, spacing: { before: 40, after: 0 }, indent: { left: Math.round((TEXT_W - total) / 2) },
    children: [new TextRun({ text: note, font: F, size: pt(7), italics: true })] }));
  return out;
}

const spacer = () => new Paragraph({ spacing: { after: 0 }, children: [r("")] });

const equation = (runs, num) =>
  new Paragraph({
    spacing: { before: 120, after: 120 },
    tabStops: [
      { type: TabStopType.CENTER, position: Math.round(TEXT_W / 2) },
      { type: TabStopType.RIGHT, position: TEXT_W },
    ],
    children: [r("\t"), ...runs, r(`\t(${num})`)],
  });

const FIG_DIR = path.join(__dirname, "figures");
const figure = (file, widthPx, aspect, num, caption) => [
  new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { before: 160, after: 40 }, keepNext: true,
    children: [new ImageRun({ type: "png", data: fs.readFileSync(path.join(FIG_DIR, file)),
      transformation: { width: widthPx, height: Math.round(widthPx * aspect) } })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { after: 160 },
    children: [new TextRun({ text: `Fig. ${num}. `, font: F, size: pt(8) }), new TextRun({ text: caption, font: F, size: pt(8) })],
  }),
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
    new TextRun({ text: "[first author email]; ", font: "Courier New", size: pt(9), highlight: "yellow" }),
    new TextRun({ text: "2", font: "Courier New", size: pt(9), superScript: true }),
    new TextRun({ text: "[second author email]", font: "Courier New", size: pt(9), highlight: "yellow" }),
  ],
}));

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
  "Large Language Models (LLMs) deployed for university administrative support frequently produce confident but incorrect statements about institutional regulations. This paper presents and evaluates a Retrieval-Augmented Generation (RAG) assistant grounded in six official rulebooks and guides (101 pages, Bosnian) of International Burch University. Two retrieval strategies, Naive RAG (800-character chunks) and Parent-Document Retrieval (400-character child and 2000-character parent chunks), are combined with a hybrid engine that fuses dense vector similarity and BM25 through a weight α, and two hosted LLMs are compared: gpt-oss-120b served on Groq and Gemini 3.8 Flash. On a ground-truth set of 50 questions, each posed in Bosnian, in English and with typing errors, pure vector retrieval performed worst (MRR 0.175 for Naive RAG vs. 0.403 for α = 0.5, p = 0.016), whereas all settings with a lexical component performed similarly (MRR 0.37–0.47, Hit@5 up to 0.65). Parent-Document Retrieval was at least as accurate as Naive RAG at every α. English queries retrieved no relevant passage at all (Hit@5 = 0), and fuzzy typo correction gave no significant gain. Over 400 generation calls, gpt-oss-120b on Groq answered with a median latency of 0.70 s versus 2.29 s for Gemini (p < 0.001). Both models refused every unanswerable question, and manual grading showed no difference in correctness (21 vs. 20 of 40 answerable questions correct, p = 1.0): with the relevant passage retrieved, 41 of 42 answers were correct, whereas every incorrect answer occurred when retrieval failed, a situation in which Gemini refused more consistently (93% vs. 74%, p < 0.001). The results identify retrieval, not generation, as the bottleneck of low-resource-language institutional assistants.",
  { border: { top: { style: BorderStyle.SINGLE, size: 6, color: "000000", space: 4 } } }));
children.push(abs("Keywords— ",
  "Retrieval-Augmented Generation, Hybrid Search, BM25, Large Language Models, Low-Resource Languages, Academic Chatbots",
  { border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: "000000", space: 4 } }, spacing: { before: 60, after: 120 } }));

// I. Introduction
children.push(H1("I", "Introduction"));
children.push(P(`The rapid advancement of Large Language Models (LLMs) has transformed automated student support. In an academic environment where precision is paramount, however, generic models often “hallucinate”, generating confident but incorrect statements about university regulations, tuition fees and administrative procedures. Retrieval-Augmented Generation (RAG) bridges the gap between generative capability and factual reliability by grounding the model in a verified document collection before a response is produced ${c("lewis")}. This study explores the implementation and optimization of RAG within the context of International Burch University (IBU), Sarajevo.`));
children.push(P("The primary motivation stems from the growing complexity of university documentation. Students must navigate extensive PDF rulebooks that differ between the first, second and third study cycles, and traditional keyword search frequently fails to capture the semantic nuance of natural-language questions. A knowledge assistant can centralize access to institutional knowledge and provide immediate, accurate and context-aware support."));
children.push(P(`Several technical challenges nevertheless remain. Standard Naive RAG suffers from context fragmentation, where small chunks lose the broader meaning of the source document ${c("gao")}. Lexical search (BM25) and semantic vector search have complementary strengths that are rarely balanced for low-resource languages such as Bosnian, for which most off-the-shelf embedding models are poorly trained. Students also write informally and with typing errors, and the choice of the generating model affects both latency and the risk of ungrounded answers.`));
children.push(P("The objective of this work is to evaluate and optimize a RAG architecture for intelligent university information systems. Its contributions are as follows:"));
children.push(bullet("a ground-truth evaluation set of 50 questions over official IBU documents, with Bosnian, English and misspelled variants and passage-level relevance annotations;"));
children.push(bullet("a paired comparison of Naive RAG and Parent-Document Retrieval across five values of the hybrid weight α;"));
children.push(bullet("a benchmark of latency, throughput, token consumption and refusal behavior of gpt-oss-120b served on Groq and Gemini 3.8 Flash;"));
children.push(bullet("an assessment of cross-lingual retrieval and of a fuzzy query-correction module for misspelled Bosnian queries."));
children.push(P("The remainder of the paper is organized as follows. Section II reviews related work. Section III states the research questions and hypotheses. Section IV describes the dataset, and Section V the system and experimental methodology. Section VI reports the results, Section VII discusses them together with the limitations of the study, and Section VIII concludes the paper."));

// II. Related Work
children.push(H1("II", "Related Work"));
children.push(H2("A", "Foundations and Taxonomy of RAG"));
children.push(P(`Lewis et al. ${c("lewis")} established RAG by separating the reasoning engine from the knowledge source. Although LLMs possess strong linguistic capabilities, they cannot update their world knowledge without expensive retraining. By combining a pre-trained sequence-to-sequence transformer with a non-parametric dense vector index, RAG allows the model to look up information in a verified corpus prior to generation, substantially reducing factual hallucinations. This architecture is the technical blueprint for university assistants that must remain grounded in administrative documentation.`));
children.push(P(`Gao et al. ${c("gao")} categorize the evolution of these systems into Naive, Advanced and Modular RAG. They show that Naive RAG suffers from low precision, retrieving irrelevant chunks, and low recall, failing to retrieve all necessary evidence. Advanced RAG counters these issues with pre-retrieval optimization and post-retrieval re-ranking, and the authors emphasize that the quality of the context supplied to the LLM is the primary determinant of answer quality.`));
children.push(H2("B", "Vector Stores and Hybrid Retrieval"));
children.push(P(`Unlike relational databases that rely on exact string matching, vector stores embed documents in a high-dimensional space and perform Approximate Nearest Neighbour (ANN) search, so semantically related content can be found even when a query shares no keywords with it. Graph-based indices such as Hierarchical Navigable Small World (HNSW) graphs ${c("hnsw")} provide sub-second retrieval over large collections and underpin modern engines including ChromaDB and Weaviate.`));
children.push(P(`Semantic similarity alone is often insufficient for administrative queries that depend on specific terminology. The probabilistic BM25 ranking function ${c("bm25")} remains a strong lexical baseline, and hybrid search combines it with dense retrieval through a weighting parameter α ${c("weaviate")}: at α = 0 the system behaves as a keyword search engine, at α = 1 it is purely semantic, and intermediate values fuse both signals.`));
children.push(H2("C", "Generative Models"));
children.push(P(`The generator dictates the reasoning depth of the system. Open-weight model families such as Llama ${c("llama2", "llama3")} and OpenAI’s gpt-oss ${c("gptoss")} are strong alternatives to proprietary models; gpt-oss-120b is a sparse Mixture-of-Experts model with configurable reasoning effort, and when served on Groq’s Language Processing Units ${c("groq")} such models reach very high generation throughput. Google’s Gemini family ${c("gemini15", "geminidocs")} follows a proprietary paradigm with very long context windows, which challenges traditional RAG, since an entire rulebook can be supplied in a single prompt; for frequently updated institutional corpora and cost-sensitive deployments, however, retrieval remains attractive.`));
children.push(H2("D", "Tokenization"));
children.push(P(`Input text is governed by tokenization. Mielke et al. ${c("mielke")} trace the history of open-vocabulary and subword modeling and discuss its implications for morphologically rich languages. For Slavic languages such as Bosnian, subword segmentation determines whether the root of a word is preserved across grammatical cases and suffixes, and vocabularies trained predominantly on English text fragment Bosnian words into many short units, which increases token counts, latency and cost.`));
children.push(H2("E", "Advanced RAG Architectures"));
children.push(P(`Recent work has moved from passive retrieval to active, reflective pipelines. Self-RAG ${c("selfrag")} trains the model to emit reflection tokens that critique retrieval quality and generation factuality. Corrective RAG (CRAG) ${c("crag")} introduces a lightweight retrieval evaluator that labels retrieved documents as correct, incorrect or ambiguous and triggers a corrective loop when needed, which is relevant when university documents contain similar or conflicting policies. GraphRAG ${c("graphrag")} extracts a knowledge graph from unstructured text to support multi-hop questions that connect entities across documents.`));
children.push(H2("F", "Evaluation Frameworks"));
children.push(P(`The BIG-bench project ${c("bigbench")} argues that model capabilities must be measured with attention to calibration, i.e. the ability of a model to recognize when it lacks sufficient information. RAGAS ${c("ragas")} operationalizes this for retrieval-augmented systems through an LLM-as-a-judge paradigm with faithfulness, answer relevance and context precision metrics. Tural et al. ${c("tural")} further argue that integrating retrieval and generation requires mechanisms for reconciling inconsistencies between the internal knowledge of the LLM and external retrieved data. Following these works, the present study combines ground-truth retrieval metrics, refusal behavior and manual answer grading.`));

// III. Research Questions and Hypotheses
children.push(H1("III", "Research Questions and Hypotheses"));
children.push(P("The study determines which combination of settings yields the most accurate and efficient responses when querying a local institutional knowledge base. Three research questions (RQ) are posed:"));
children.push(bullet(labeled("RQ1 – Hybrid search optimization.", "Does combining keyword-based search (BM25) with semantic vector search yield more precise results than either method in isolation, and does Parent-Document Retrieval improve on Naive RAG?")));
children.push(bullet(labeled("RQ2 – Model trade-offs.", "What are the differences in response latency, throughput, token consumption, refusal behavior and answer correctness between gpt-oss-120b served on Groq and Gemini 3.8 Flash?")));
children.push(bullet(labeled("RQ3 – Cross-lingual performance.", "How do retrieval and generation accuracy compare for student queries formulated in Bosnian versus English over the same institutional knowledge base?")));
children.push(P("The corresponding hypotheses (H) are:"));
children.push(bullet(labeled("H1 – Hybrid superiority.", "A balanced hybrid configuration (α = 0.5) is the most effective, as it simultaneously recognizes specific administrative terms and the general intent of the student’s question.")));
children.push(bullet(labeled("H2 – Speed versus depth.", "The LPU-served model exhibits significantly lower latency and higher throughput than Gemini Flash, while the difference in answer correctness between the two models is small.")));
children.push(bullet(labeled("H3 – Linguistic variance.", "Retrieval and generation accuracy differ between Bosnian and English queries, because the embedding model is trained predominantly on English data while the knowledge base is in Bosnian.")));

// IV. Dataset
children.push(H1("IV", "Dataset"));
children.push(H2("A", "Knowledge Base"));
children.push(P("The knowledge base consists exclusively of official IBU documents in Bosnian, published as PDF files (Table I). They are written in formal legal language with a hierarchical structure of articles and paragraphs, and the three study-cycle rulebooks share large portions of nearly identical wording. The rulebook on academic appointments contains no information relevant to the evaluation questions and is indexed as a realistic distractor."));
children.push(...tableCaption("I", "Documents in the Knowledge Base"));
children.push(...makeTable([6200, 1300, 2200], [
  ["Document", "Pages", "Evaluation questions"],
  ["Study rules – first cycle (Bachelor)", "22", "14"],
  ["Study rules – second cycle (Master)", "16", "7"],
  ["Study rules – third cycle (PhD)", "17", "6"],
  ["Rulebook on student scholarships (2025)", "14", "7"],
  ["IBU student guide", "13", "6"],
  ["Rulebook on academic appointments", "19", "0"],
  ["Total", "101", "40"],
]));
children.push(spacer());
children.push(P("The documents were indexed with two chunking schemes: naive chunking (800-character segments with 150-character overlap), yielding 418 chunks, and parent–child chunking (400-character child segments with 50-character overlap mapped to 2000-character parent segments with 200-character overlap), yielding 833 child and 182 parent chunks. A 35-item FAQ collection used in an earlier pilot was excluded, because several of its answers (e.g. grading rules and office locations) contradicted the official rulebooks."));
children.push(H2("B", "Evaluation Questions"));
children.push(P("The evaluation set contains 50 questions: 40 answerable questions distributed over five documents (Table I) and 10 unanswerable questions on plausible student topics that the documents do not cover (e.g. parking or cafeteria prices), for which the correct behavior is to refuse. Each question exists in three variants: a natural Bosnian formulation, an English translation and a Bosnian version with realistic typing errors. For every answerable question, the ground truth consists of the source file, the page and one or more verbatim phrases that contain the answer, together with the expected answer and its key facts. The questions were drafted with LLM assistance and checked against the source documents; an automatic validator confirmed that every ground-truth phrase occurs on the stated page and that at least one naive and one parent chunk contains it, so that a retrieval hit is always attainable."));
children.push(H2("C", "Experimental Logs"));
children.push(P("Every retrieval and generation run is appended to CSV files with the variables listed in Table II, which allows each reported number to be traced back to individual runs."));
children.push(...tableCaption("II", "Variables Recorded for Each Run"));
children.push(...makeTable([2700, 7000], [
  ["Variable", "Description"],
  ["Question_ID, Variant", "Evaluation item and its form (Bosnian, English, typo)"],
  ["RAG_Type, Alpha", "Retrieval strategy (naive/parent) and hybrid weight α"],
  ["Query_Correction", "Whether fuzzy correction was applied, and the corrected query"],
  ["Retrieved_IDs", "Identifiers of the top-k retrieved chunks"],
  ["Hit@k, RR", "Hit at k = 1, 3, 5 and reciprocal rank against the ground truth"],
  ["Model, Repeat", "LLM used for generation and repetition index"],
  ["Latency", "End-to-end response time (retrieval + generation) in seconds"],
  ["Retrieval/Generation_Time", "Duration of each stage in seconds"],
  ["Input/Output_Tokens", "Token counts reported by the provider API"],
  ["Tokens_Per_Second", "Output tokens / generation time"],
  ["Answer, Error", "Generated text and error message, if any"],
]));
children.push(spacer());

// V. Methodology
children.push(H1("V", "Methodology"));
children.push(H2("A", "System Architecture"));
children.push(P("A research application was developed in Python on top of the LangChain framework, with a Gradio research panel and a command-line interface. Its pipeline consists of the following stages:"));
children.push(numbered([r("Ingestion: ", { italics: true }), r(`PDF documents are split according to both chunking schemes and embedded with the all-MiniLM-L6-v2 sentence-transformer model ${c("sbert")}. Naive and child chunks are stored in separate ChromaDB collections, and parent chunks in a document store.`)]));
children.push(numbered([r("Query processing: ", { italics: true }), r(`a fuzzy correction module built on a vocabulary of all words with four or more characters from the knowledge base replaces tokens that do not occur in it. Stage one uses the normalized edit-distance similarity of the RapidFuzz library ${c("rapidfuzz")} (threshold 82%) to catch ordinary typos; stage two applies the same measure to alphabetically sorted characters (threshold 85%) to catch scrambled words.`)]));
children.push(numbered([r("Hybrid retrieval: ", { italics: true }), r("for each candidate chunk d and query q, the vector relevance score s"), sub("vec"), r(", derived from the L2 distance between normalized embeddings and clipped to [0, 1], and the min–max normalized BM25 score s"), sub("bm25"), r(" are fused according to (1). Chunks with a fused score below 0.3 are discarded, the top k = 5 chunks are selected, and in parent-document mode they are replaced by their parent segments.")]));
children.push(numbered([r("Generation: ", { italics: true }), r("the system prompt, retrieved context and question are sent to the selected LLM. The prompt instructs the model to answer only from the context, in the language of the question, and otherwise to reply with a fixed refusal message that directs the student to the student office. Temperature is 0.2, the output limit 1024 tokens and the reasoning level “low” for both models.")]));
children.push(numbered([r("Logging: ", { italics: true }), r("token counts are taken from the usage metadata returned by each API, and all variables in Table II are recorded.")]));
children.push(equation([
  r("score(q, d) = α · s"), sub("vec"), r("(q, d) + (1 − α) · s"), sub("bm25"), r("(q, d)"),
], 1));
children.push(H2("B", "Experimental Design"));
children.push(P("Four experiments were conducted (Table III). Experiments B–D use a fixed configuration chosen in advance, Naive RAG with α = 0.5 and query correction enabled, so that both models in Experiment D receive identical contexts. In Experiment D every Bosnian question was submitted three times per model and every English question once, giving 200 calls per model; a pause of 2.5 s separated consecutive calls. Calls were limited by a hard timeout of 90 s without hidden client retries, and transient provider errors were retried by the experiment harness. Calls that failed in earlier sessions (24) were repeated successfully and excluded from the analysis."));
children.push(P("The retrieval experiments were run on 10 November 2026 and the generation experiments between 10 and 11 November 2026 (gpt-oss-120b) and on 11 November 2026 (Gemini). The models were accessed through the GroqCloud API (model identifier openai/gpt-oss-120b) and the Gemini API (gemini-3.8-flash); because hosted models can be updated without a change of identifier, the dates are reported to delimit the model versions evaluated. gpt-oss-120b was used on the free tier of GroqCloud, whose daily token limit required the experiment to be split over two days, whereas Gemini was used on the paid tier (Tier 1) of the Gemini API, as the free tier repeatedly returned capacity errors. The software environment comprised Python 3.12, LangChain 1.2 (langchain-groq 1.1.2, langchain-google-genai 4.2.1), ChromaDB 1.5.5, rank-bm25 0.2.2, RapidFuzz 3.14, sentence-transformers 3.0.1 and SciPy 1.13; all experiments were run from a single client in Sarajevo."));
children.push(...tableCaption("III", "Experimental Evaluation Matrix"));
children.push(...makeTable([1500, 3900, 4300], [
  ["Experiment", "Factor and levels", "Metrics"],
  ["A (RQ1)", "Naive vs. Parent-Document × α ∈ {0, 0.25, 0.5, 0.75, 1}", "Hit@1/3/5, MRR, retrieval-level fallback"],
  ["B", "Misspelled queries, correction on vs. off", "Hit@1/5, MRR, false-correction rate"],
  ["C (RQ3)", "Bosnian vs. English queries", "Hit@1/5, MRR"],
  ["D (RQ2, RQ3)", "gpt-oss-120b (Groq) vs. Gemini 3.8 Flash", "Latency, tokens/s, tokens, refusal rate, correctness"],
]));
children.push(spacer());
children.push(H2("C", "Evaluation Metrics and Statistical Analysis"));
children.push(P("A retrieved chunk is relevant if it comes from a ground-truth file and contains one of the ground-truth phrases (after whitespace normalization). Hit@k indicates whether a relevant chunk appears among the top k results, and the mean reciprocal rank is"));
children.push(equation([r("MRR = (1 / |Q|) · Σ"), sub("q∈Q"), r(" 1 / rank"), sub("q"), r(" ,")], 2));
children.push(P([r("where rank"), sub("q"), r(" is the position of the first relevant chunk (the term is 0 if none is retrieved). A response is classified as a refusal when it contains the fixed refusal message in either language. Each answer to an answerable question is additionally graded by the first author as correct, partially correct, incorrect or refused, with the ground-truth passage at hand.")]));
children.push(P(`Because the same questions are evaluated under all configurations, the samples are paired. Differences across the five α values are tested with the Friedman test on reciprocal ranks, followed by Wilcoxon signed-rank tests against α = 0.5 with Holm correction ${c("holm")}; two configurations are compared with the Wilcoxon signed-rank test for continuous measures and with the exact McNemar test ${c("mcnemar")} for binary outcomes. Latency and throughput are compared on per-question medians over the three repetitions. As a consistency check, the answers of gpt-oss-120b were also graded by an LLM judge (Claude) and agreement is reported with Cohen’s κ ${c("kappa")}; for part of these answers the human annotator could see the judge’s comments, so κ is not an independent reliability estimate. The significance level is 0.05.`));

// VI. Results
children.push(H1("VI", "Results"));
children.push(H2("A", "Hybrid Retrieval and Chunking Strategy (RQ1)"));
children.push(P("Table IV and Fig. 1 show retrieval accuracy for the 40 answerable Bosnian questions. The α value had a significant effect for Naive RAG (Friedman χ² = 16.69, p = 0.002) but not for Parent-Document Retrieval (χ² = 7.85, p = 0.097). Pure vector retrieval (α = 1) was clearly the weakest setting: for Naive RAG its MRR of 0.175 was less than half of the 0.403 obtained at α = 0.5 (Holm-adjusted p = 0.016). In contrast, the differences between α = 0, 0.25, 0.5 and 0.75 were small and not significant (all adjusted p ≥ 0.38); the highest MRR, 0.467, was obtained by Parent-Document Retrieval at α = 0.25, and the highest Hit@5, 0.650, by Parent-Document Retrieval at α = 0 and α = 0.5."));
children.push(P("Parent-Document Retrieval achieved a higher MRR than Naive RAG at every α value (by 0.04–0.14), but the paired difference was significant only at α = 1 (Wilcoxon p = 0.039; p ≥ 0.25 otherwise). The similarity threshold of 0.3 never rejected a query: none of the 10 unanswerable questions was stopped at the retrieval stage under any configuration, so refusals depend entirely on the generator."));
children.push(...tableCaption("IV", "Retrieval Accuracy on 40 Answerable Bosnian Questions"));
children.push(...makeTable([1300, 1300, 1450, 1450, 1450, 1450], [
  ["Strategy", "α", "Hit@1", "Hit@3", "Hit@5", "MRR"],
  ["Naive", "0.00", "0.300", "0.450", "0.575", "0.394"],
  ["Naive", "0.25", "0.325", "0.450", "0.625", "0.425"],
  ["Naive", "0.50", "0.325", "0.475", "0.525", "0.403"],
  ["Naive", "0.75", "0.300", "0.425", "0.475", "0.367"],
  ["Naive", "1.00", "0.100", "0.275", "0.275", "0.175"],
  ["Parent", "0.00", "0.325", "0.550", "0.650", "0.449"],
  ["Parent", "0.25", "0.350", "0.575", "0.625", "0.467"],
  ["Parent", "0.50", "0.325", "0.525", "0.650", "0.447"],
  ["Parent", "0.75", "0.325", "0.500", "0.600", "0.433"],
  ["Parent", "1.00", "0.250", "0.375", "0.450", "0.316"],
]));
children.push(...figure("fig1_retrieval_alpha.png", 600, 2.5 / 6.4, 1, "MRR (left) and Hit@5 (right) as a function of the hybrid weight α for both retrieval strategies (n = 40)."));
children.push(H2("B", "Fuzzy Query Correction"));
children.push(P("For the 50 misspelled queries, enabling correction raised the MRR from 0.375 to 0.410 and Hit@5 from 0.500 to 0.550 (Naive RAG, α = 0.5), but neither difference was significant (Wilcoxon p = 0.41; McNemar for Hit@5: 3 vs. 1 discordant pairs, p = 0.63). Misspellings themselves reduced accuracy only slightly compared with correctly written queries (MRR 0.403). The corrector altered 49 of the 50 misspelled queries, but it also altered 43 of the 50 correctly written ones (86%), replacing valid inflected words with similar vocabulary entries (e.g. “smijem” → “mjestima”, “čekati” → “kartice”). A supplementary run on the correctly written queries without correction gave an MRR of 0.420 vs. 0.403 for Naive RAG (p = 0.86) and 0.415 vs. 0.447 for Parent-Document Retrieval (p = 0.13), so these false corrections did not significantly harm retrieval either, but they show that the module offers no measurable benefit with a vocabulary of this size."));
children.push(H2("C", "Bosnian versus English Queries (RQ3)"));
children.push(P("Cross-lingual retrieval failed completely. For the English versions of the 40 answerable questions, not a single relevant chunk was retrieved (Hit@1 = Hit@5 = MRR = 0), compared with Hit@1 = 0.325, Hit@5 = 0.525 and MRR = 0.403 for the Bosnian versions (McNemar for Hit@5: 21 vs. 0 discordant pairs, p < 0.001). Consequently, both models answered all 40 answerable English questions with the refusal message, in English, as instructed by the prompt."));
children.push(H2("D", "Model Comparison (RQ2)"));
children.push(P("Table V summarizes the 150 Bosnian calls per model. All 400 calls completed without error, and token counts were available from the provider APIs in every case. gpt-oss-120b on Groq answered with a median end-to-end latency of 0.70 s, about three times faster than Gemini 3.8 Flash (2.29 s), and generated output about six times faster (median 143 vs. 25 tokens/s); both differences were significant (Wilcoxon on per-question medians, n = 50, p < 0.001). Retrieval took a median of 0.03 s, so latency is dominated by generation. Gemini latencies were more tightly concentrated, whereas Groq showed occasional outliers of up to 21.6 s (Fig. 2). Input token counts were similar (≈1,620–1,650 tokens), as both models received the same context, while gpt-oss-120b produced somewhat longer outputs (101 vs. 75 tokens on average)."));
children.push(...tableCaption("V", "Performance of the Two LLMs on Bosnian Questions (150 Calls Each)"));
children.push(...makeTable([3100, 2300, 2300], [
  ["Metric", "gpt-oss-120b (Groq)", "Gemini 3.8 Flash"],
  ["Latency, median (IQR) [s]", "0.70 (0.40)", "2.29 (0.59)"],
  ["Generation time, median [s]", "0.66", "2.25"],
  ["Throughput, median [tokens/s]", "142.6", "25.2"],
  ["Input tokens, mean", "1,617", "1,652"],
  ["Output tokens, mean", "101", "75"],
], { note: "Token counts as reported by each provider; providers may count internal reasoning tokens differently." }));
children.push(...figure("fig2_latency.png", 330, 2.5 / 3.4, 2, "Distribution of end-to-end latency per model on Bosnian questions (logarithmic scale, 150 calls each)."));
children.push(H2("E", "Grounding and Refusal Behavior"));
children.push(P("Both models refused all unanswerable questions in both languages (Table VI). For answerable Bosnian questions, refusals were tied almost entirely to retrieval: whenever a relevant chunk was among the top five (Hit@5 = 1, 63 calls per model), neither model refused. When it was not (Hit@5 = 0, 57 calls), Gemini refused in 93.0% of the cases and gpt-oss-120b in 73.7%; in 11 paired calls only Gemini refused, and in none only gpt-oss-120b (McNemar p < 0.001). gpt-oss-120b therefore more often produced an answer from context that did not contain the ground-truth passage, which is where incorrect or mixed answers (e.g. rules of a different study cycle) can arise."));
children.push(...tableCaption("VI", "Refusal Rate by Question Type and Retrieval Outcome"));
children.push(...makeTable([4300, 900, 2200, 2200], [
  ["Questions", "n", "gpt-oss-120b", "Gemini 3.8 Flash"],
  ["Unanswerable, Bosnian", "30", "100%", "100%"],
  ["Unanswerable, English", "10", "100%", "100%"],
  ["Answerable, Bosnian – all", "120", "35.0%", "44.2%"],
  ["   relevant chunk retrieved (Hit@5 = 1)", "63", "0.0%", "0.0%"],
  ["   relevant chunk not retrieved (Hit@5 = 0)", "57", "73.7%", "93.0%"],
  ["Answerable, English", "40", "100%", "100%"],
], { note: "Bosnian questions: three repetitions per question; English questions: one repetition." }));
children.push(spacer());
children.push(H2("F", "Answer Correctness"));
children.push(P("Table VII reports the manual grades of the first-repetition answers to the 40 answerable Bosnian questions. gpt-oss-120b answered 21 questions correctly (52.5%) and Gemini 3.8 Flash 20 (50.0%); the difference was not significant (McNemar, 1 vs. 0 discordant pairs, p = 1.0). gpt-oss-120b gave more incorrect or partially correct answers (6 vs. 3), and Gemini refused more often (17 vs. 13). The grades depended almost entirely on retrieval: when a relevant chunk was among the top five (21 questions), gpt-oss-120b answered all 21 correctly and Gemini 20, with one partially correct answer. All incorrect answers, and all but one partially correct answer, occurred when retrieval had failed; typical errors were rules taken from the rulebook of a different study cycle and statements that the rulebook does not specify a value that it does specify. All unanswerable questions and all English questions were refused by both models. The agreement between the human and LLM grades was κ = 0.98 (99% identical grades, n = 100), with a single disagreement between “partially correct” and “incorrect”."));
children.push(...tableCaption("VII", "Manual Grading of Answers to 40 Answerable Bosnian Questions"));
children.push(...makeTable([2600, 1500, 1500, 1500, 1500], [
  ["Model / retrieval outcome", "Correct", "Partial", "Incorrect", "Refused"],
  ["gpt-oss-120b (Groq) – all", "21", "2", "4", "13"],
  ["   Hit@5 = 1 (n = 21)", "21", "0", "0", "0"],
  ["   Hit@5 = 0 (n = 19)", "0", "2", "4", "13"],
  ["Gemini 3.8 Flash – all", "20", "1", "2", "17"],
  ["   Hit@5 = 1 (n = 21)", "20", "1", "0", "0"],
  ["   Hit@5 = 0 (n = 19)", "0", "0", "2", "17"],
], { note: "First repetition; graded by the first author." }));
children.push(spacer());

// VII. Discussion
children.push(H1("VII", "Discussion"));
children.push(H2("A", "Hypotheses"));
children.push(P([r("H1", { italics: true }), r(" is only partially supported. Adding a lexical component to vector search was essential, as pure vector retrieval was by far the weakest setting, but the balanced setting α = 0.5 was not better than BM25 alone or than the other mixed settings. On this corpus the lexical signal carries most of the useful information, which is consistent with an embedding model trained predominantly on English text being applied to formal Bosnian. Parent-Document Retrieval was consistently, though mostly not significantly, more accurate than Naive RAG, at the cost of passing longer contexts to the generator.")]));
children.push(P([r("H2", { italics: true }), r(" is supported with respect to speed: the Groq-served model was about three times faster end to end and six times faster in generation. The latency comparison reflects the complete hosted services, including network and provider load, rather than the models alone. "), r("The correctness part of H2 is also supported: the two models answered almost the same number of questions correctly (21 vs. 20 of 40), and both were correct whenever the relevant passage was retrieved."), r(" Beyond speed, the models differed in calibration: Gemini declined more reliably when the retrieved context did not contain the answer, which is the safer behavior for an institutional assistant.")]));
children.push(P([r("H3", { italics: true }), r(` is strongly supported. The monolingual pipeline cannot serve English-speaking students at all: BM25 finds no lexical overlap between English queries and Bosnian documents, and the English-centric embeddings do not map them across languages. Both models then correctly refused, so the failure is visible to the user rather than hidden. Multilingual embedding models such as BGE-M3 ${c("bgem3")} or multilingual E5 ${c("me5")}, or translation of the query into the language of the corpus, are the obvious remedies.`)]));
children.push(H2("B", "Retrieval as the Bottleneck"));
children.push(P("The clearest finding is that answer quality is bounded by retrieval. With the relevant passage in the context, neither model ever refused and 41 of 42 answers were correct, while every incorrect answer followed a retrieval failure; with only about half of the answerable Bosnian questions retrieving the relevant passage in the top five, most refusals and ungrounded answers originate before generation. The three study-cycle rulebooks share nearly identical wording, so retrieval often returns the corresponding article of the wrong cycle. Filtering by document metadata (e.g. the study cycle stated in the question), multilingual embeddings and a re-ranking stage are therefore more promising than changing the generator. The fixed similarity threshold did not act as a safeguard, because min–max normalization assigns a high BM25 score to the best candidate of every query; refusing unanswerable questions was left entirely to the LLM, which handled it reliably."));
children.push(H2("C", "Limitations"));
children.push(bullet("The evaluation set is small (50 questions, one institution, 101 pages), the questions were drafted with LLM assistance, and answers were graded by a single human annotator; the LLM-based second grading was not fully blind."));
children.push(bullet("Experiments B–D used a single retrieval configuration fixed in advance (Naive RAG, α = 0.5), which is not the best configuration found in Experiment A."));
children.push(bullet("Hosted models change over time, and latency depends on provider load and network conditions; the measurements come from a single client location within two days."));
children.push(bullet("The two models were used on different service tiers (free tier for GroqCloud, paid tier for Gemini). Tier affects rate limits and possibly queuing priority, so the latency comparison reflects the services as they were accessed rather than a controlled hardware comparison; the free tier could, if anything, have disadvantaged gpt-oss-120b."));
children.push(bullet("Token counts and throughput are as reported by the providers, which may differ in how internal reasoning tokens are counted."));
children.push(bullet("The fuzzy corrector frequently altered correctly written words; a frequency-aware or edit-distance-bounded correction would be required before production use."));

// VIII. Conclusion
children.push(H1("VIII", "Conclusion and Future Work"));
children.push(P([r("This paper evaluated a RAG assistant grounded in official IBU documents along three dimensions: retrieval configuration, generating model and query language. Hybrid retrieval with a lexical component clearly outperformed pure vector search, Parent-Document Retrieval was at least as accurate as Naive RAG, and the Groq-served gpt-oss-120b answered about three times faster than Gemini 3.8 Flash, while Gemini declined more consistently when the context lacked the answer. Both models refused every unanswerable question, and neither refused when the relevant passage was retrieved. Cross-lingual retrieval failed completely, and retrieval accuracy, with Hit@5 of at most 0.65, was the main factor limiting the usefulness of the assistant. "), r("Manual grading confirmed this: both models were correct on almost every question for which the relevant passage was retrieved, and all incorrect answers followed retrieval failures, so the two models did not differ significantly in correctness."), r(" Future work will address multilingual embeddings, metadata filtering and re-ranking, evaluation with RAGAS metrics on a larger question set, and a user study measuring the effect of the assistant on the efficiency of student support.")]));

// Declarations
children.push(H1(null, "Data Availability"));
children.push(P("The evaluation questions with their ground-truth annotations, the experiment and analysis code, the raw run logs and the manual grades are available from the corresponding author upon reasonable request. The knowledge-base documents are publicly available IBU regulations."));
children.push(H1(null, "Declaration of Generative AI Use"));
children.push(P("Generative AI tools (Claude, Anthropic) were used in this work to draft the evaluation questions, which were subsequently checked against the source documents, to assist in implementing the experiment and analysis scripts, to provide the second, LLM-based grading of answers described in Section V, and to assist with drafting and language editing of the manuscript. The authors reviewed and edited all AI-assisted content, performed the primary grading of all answers, and take full responsibility for the content of this publication."));

// References
children.push(H1(null, "References"));
children.push(...order.map((k, i) => new Paragraph({
  alignment: AlignmentType.LEFT,
  spacing: { after: 0 },
  indent: { left: 397, hanging: 397 },
  tabStops: [{ type: TabStopType.LEFT, position: 397 }],
  children: [new TextRun({ text: `[${i + 1}]\t`, font: F, size: pt(8) }), ...REF[k]],
})));
const unused = Object.keys(REF).filter((k) => !order.includes(k));
if (unused.length) console.warn("Uncited references (omitted):", unused.join(", "));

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
  console.log("written", process.argv[2], "| references:", order.length);
});
