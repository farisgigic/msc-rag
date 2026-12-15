// IJCSMC paper — v3: structure and writing style aligned with published IJCSMC papers (vol. 15, no. 11, 2026).
// v2 (same results, previous layout) is kept as build_ijcsmc_paper_v2.js.
// Build:  node build_ijcsmc_paper.js ../IJCSMC_RAG_Paper.docx   (docx module is in documentation/node_modules)
// Figures: run make_paper_figures.py and make_architecture_figure.py from chatbot/ first.
// Yellow-highlighted text (todo()) = placeholder the authors must verify; none remain as of v6.
// v5 (2026-11-24): review fixes — title, abstract, refusal statistics, bootstrap CIs, references, template formatting.
// v6 (2026-11-27): second review, points 1–5 — author order/emails, corresponding author, data availability,
//   exact fusion description + normalization sensitivity check, grading rubric/blinding, scoped claims, prompt appendix.
// v7 (2026-11-28): second human grader (κ), equal-budget Parent vs. Naive check, results by topic, worked examples,
//   extended related work, reference fixes, editorial fixes, competing-interest statement.
// v8 (2026-11-28): Experiment E — multilingual embedding models (multilingual-e5-base, BGE-M3), retrieval only.
// v10 (2026-11-28): Experiment I — full document collection (retrieval only); corrected matched-fusion numbers
//   (BM25 alignment bug in check_fusion_normalization.py); abstract shortened to ~250 words.
// v9 (2026-11-28): second strict review fixes 1–5 — contradictions/title, oracle (F), BGE-M3 generation (G),
//   held-out α selection, hard unanswerable questions (H); automatic key-fact grading validated against human grades.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, AlignmentType, Table, TableRow, TableCell,
  WidthType, BorderStyle, HeadingLevel, TabStopType, LevelFormat, ImageRun,
} = require("docx");

const F = "Times New Roman";
const MONO = "Courier New"; // template: e-mail addresses in 9 pt Courier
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
  hnsw: [rr("Y. A. Malkov and D. A. Yashunin, “Efficient and robust approximate nearest neighbor search using hierarchical navigable small world graphs,” "), it("IEEE Trans. Pattern Anal. Mach. Intell."), rr(", vol. 42, no. 4, pp. 824–836, 2020, doi: 10.1109/TPAMI.2018.2889473.")],
  bm25: [rr("S. Robertson and H. Zaragoza, “The probabilistic relevance framework: BM25 and beyond,” "), it("Foundations and Trends in Information Retrieval"), rr(", vol. 3, no. 4, pp. 333–389, 2009, doi: 10.1561/1500000019.")],
  bruch: [rr("S. Bruch, S. Gai, and A. Ingber, “An analysis of fusion functions for hybrid retrieval,” "), it("ACM Trans. Inf. Syst."), rr(", vol. 42, no. 1, pp. 1–35, 2024, doi: 10.1145/3596512.")],
  rrf: [rr("G. V. Cormack, C. L. A. Clarke, and S. Büttcher, “Reciprocal rank fusion outperforms Condorcet and individual rank learning methods,” in "), it("Proc. 32nd Int. ACM SIGIR Conf. Research and Development in Information Retrieval"), rr(", 2009, pp. 758–759, doi: 10.1145/1571941.1572114.")],
  lostmiddle: [rr("N. F. Liu, K. Lin, J. Hewitt, A. Paranjape, M. Bevilacqua, F. Petroni, and P. Liang, “Lost in the middle: How language models use long contexts,” "), it("Transactions of the Association for Computational Linguistics"), rr(", vol. 12, pp. 157–173, 2024, doi: 10.1162/tacl_a_00638.")],
  bertic: [rr("N. Ljubešić and D. Lauc, “BERTić – The transformer language model for Bosnian, Croatian, Montenegrin and Serbian,” in "), it("Proc. 8th Workshop on Balto-Slavic Natural Language Processing (BSNLP)"), rr(", 2021, pp. 37–42.")],
  llama3: [rr("A. Grattafiori, A. Dubey, A. Jauhri, "), it("et al."), rr(", “The Llama 3 herd of models,” arXiv preprint arXiv:2407.21783, 2024.")],
  gptoss: [rr("OpenAI, “gpt-oss-120b & gpt-oss-20b model card,” arXiv preprint arXiv:2508.10925, 2025.")],
  groq: [rr("Groq, “Supported models,” GroqCloud Documentation. [Online]. Available: https://console.groq.com/docs/models (accessed Nov. 27, 2026).")],
  gemini15: [rr("Gemini Team, P. Georgiev, V. I. Lei, "), it("et al."), rr(", “Gemini 1.5: Unlocking multimodal understanding across millions of tokens of context,” arXiv preprint arXiv:2403.05530, 2024.")],
  geminidocs: [rr("Google, “Gemini 3.8 Flash,” Gemini API Documentation. [Online]. Available: https://aistudio.google.com/docs/models/gemini-3.8-flash (accessed Nov. 27, 2026).")],
  mielke: [rr("S. J. Mielke, Z. Alyafeai, E. Salesky, C. Raffel, M. Dey, M. Gallé, A. Raja, C. Si, W. Y. Lee, B. Sagot, and S. Tan, “Between words and characters: A brief history of open-vocabulary modeling and tokenization in NLP,” arXiv preprint arXiv:2112.10508, 2021.")],
  selfrag: [rr("A. Asai, Z. Wu, Y. Wang, A. Sil, and H. Hajishirzi, “Self-RAG: Learning to retrieve, generate, and critique through self-reflection,” in "), it("Proc. Int. Conf. Learning Representations (ICLR)"), rr(", 2024.")],
  crag: [rr("S.-Q. Yan, J.-C. Gu, Y. Zhu, and Z.-H. Ling, “Corrective retrieval augmented generation,” arXiv preprint arXiv:2401.15884, 2024.")],
  graphrag: [rr("D. Edge, H. Trinh, N. Cheng, J. Bradley, A. Chao, A. Mody, S. Truitt, D. Metropolitansky, R. O. Ness, and J. Larson, “From local to global: A graph RAG approach to query-focused summarization,” arXiv preprint arXiv:2404.16130, 2024.")],
  rgb: [rr("J. Chen, H. Lin, X. Han, and L. Sun, “Benchmarking large language models in retrieval-augmented generation,” in "), it("Proc. AAAI Conf. Artificial Intelligence"), rr(", vol. 38, no. 16, 2024, pp. 17754–17762, doi: 10.1609/aaai.v38i16.29728.")],
  ragas: [rr("S. Es, J. James, L. Espinosa Anke, and S. Schockaert, “RAGAs: Automated evaluation of retrieval augmented generation,” in "), it("Proc. 18th Conf. European Chapter of the Association for Computational Linguistics: System Demonstrations"), rr(", 2024, pp. 150–158, doi: 10.18653/v1/2024.eacl-demo.16.")],
  ares: [rr("J. Saad-Falcon, O. Khattab, C. Potts, and M. Zaharia, “ARES: An automated evaluation framework for retrieval-augmented generation systems,” in "), it("Proc. 2024 Conf. North American Chapter of the Association for Computational Linguistics: Human Language Technologies (Vol. 1: Long Papers)"), rr(", 2024, pp. 338–354, doi: 10.18653/v1/2024.naacl-long.20.")],
  sbert: [rr("N. Reimers and I. Gurevych, “Sentence-BERT: Sentence embeddings using Siamese BERT-networks,” in "), it("Proc. Conf. Empirical Methods in Natural Language Processing and Int. Joint Conf. Natural Language Processing (EMNLP-IJCNLP)"), rr(", 2019, pp. 3982–3992, doi: 10.18653/v1/D19-1410.")],
  rapidfuzz: [rr("M. Bachmann, “RapidFuzz: Rapid fuzzy string matching in Python,” version 3.14, software, doi: 10.5281/zenodo.5228985. [Online]. Available: https://github.com/rapidfuzz/RapidFuzz")],
  mcnemar: [rr("Q. McNemar, “Note on the sampling error of the difference between correlated proportions or percentages,” "), it("Psychometrika"), rr(", vol. 12, no. 2, pp. 153–157, 1947, doi: 10.1007/BF02295996.")],
  dpr: [rr("V. Karpukhin, B. Oguz, S. Min, P. Lewis, L. Wu, S. Edunov, D. Chen, and W.-t. Yih, “Dense passage retrieval for open-domain question answering,” in "), it("Proc. 2020 Conf. Empirical Methods in Natural Language Processing (EMNLP)"), rr(", 2020, pp. 6769–6781, doi: 10.18653/v1/2020.emnlp-main.550.")],
  beir: [rr("N. Thakur, N. Reimers, A. Rücklé, A. Srivastava, and I. Gurevych, “BEIR: A heterogeneous benchmark for zero-shot evaluation of information retrieval models,” in "), it("Proc. Neural Information Processing Systems Track on Datasets and Benchmarks"), rr(", vol. 1, 2021.")],
  mteb: [rr("N. Muennighoff, N. Tazi, L. Magne, and N. Reimers, “MTEB: Massive text embedding benchmark,” in "), it("Proc. 17th Conf. European Chapter of the Association for Computational Linguistics (EACL)"), rr(", 2023, pp. 2014–2037, doi: 10.18653/v1/2023.eacl-main.148.")],
  monobert: [rr("R. Nogueira and K. Cho, “Passage re-ranking with BERT,” arXiv preprint arXiv:1901.04085, 2019.")],
  rust: [rr("P. Rust, J. Pfeiffer, I. Vulić, S. Ruder, and I. Gurevych, “How good is your tokenizer? On the monolingual performance of multilingual language models,” in "), it("Proc. 59th Annu. Meeting of the Association for Computational Linguistics and 11th Int. Joint Conf. Natural Language Processing (Vol. 1: Long Papers)"), rr(", 2021, pp. 3118–3135, doi: 10.18653/v1/2021.acl-long.243.")],
  petrov: [rr("A. Petrov, E. La Malfa, P. Torr, and A. Bibi, “Language model tokenizers introduce unfairness between languages,” in "), it("Advances in Neural Information Processing Systems"), rr(", vol. 36, 2023, pp. 36963–36990.")],
  abts: [rr("D. Abts "), it("et al."), rr(", “Think fast: A tensor streaming processor (TSP) for accelerating deep learning workloads,” in "), it("Proc. ACM/IEEE 47th Annu. Int. Symp. Computer Architecture (ISCA)"), rr(", 2020, pp. 145–158, doi: 10.1109/ISCA45697.2020.00023.")],
  okonkwo: [rr("C. W. Okonkwo and A. Ade-Ibijola, “Chatbots applications in education: A systematic review,” "), it("Computers and Education: Artificial Intelligence"), rr(", vol. 2, Art. no. 100033, 2021, doi: 10.1016/j.caeai.2021.100033.")],
  wollny: [rr("S. Wollny, J. Schneider, D. Di Mitri, J. Weidlich, M. Rittberger, and H. Drachsler, “Are we there yet? – A systematic literature review on chatbots in education,” "), it("Frontiers in Artificial Intelligence"), rr(", vol. 4, Art. no. 654924, 2021, doi: 10.3389/frai.2021.654924.")],
  chenadm: [rr("Z. Chen, D. Zou, H. Xie, H. Lou, and Z. Pang, “Facilitating university admission using a chatbot based on large language models with retrieval-augmented generation,” "), it("Educational Technology & Society"), rr(", vol. 27, no. 4, pp. 454–470, 2024.")],
  khasanova: [rr("M. Khasanova Zafar kizi and Y. Suh, “Design and performance evaluation of LLM-based RAG pipelines for chatbot services in international student admissions,” "), it("Electronics"), rr(", vol. 14, no. 15, Art. no. 3095, 2025, doi: 10.3390/electronics14153095.")],
  polichat: [rr("K. Wojtasik, A. Berdowski, I. Okulska, and M. Piasecki, “PoliChat: Retrieval augmented generation on university documents and regulations,” in "), it("Computational Science – ICCS 2025 Workshops"), rr(", Lecture Notes in Computer Science. Cham, Switzerland: Springer, 2025, pp. 273–288, doi: 10.1007/978-3-031-97570-7_21.")],
  olawore: [rr("K. Olawore, M. McTear, and Y. Bi, “Development and evaluation of a university chatbot using deep learning: A RAG-based approach,” in "), it("Chatbots and Human-Centered AI (CONVERSATIONS 2024)"), rr(", Lecture Notes in Computer Science. Cham, Switzerland: Springer, 2025, pp. 96–111, doi: 10.1007/978-3-031-88045-2_7.")],
  neumann: [rr("A. T. Neumann, Y. Yin, S. Sowe, S. Decker, and M. Jarke, “An LLM-driven chatbot in higher education for databases and information systems,” "), it("IEEE Trans. Educ."), rr(", vol. 68, no. 1, pp. 103–116, Feb. 2025, doi: 10.1109/TE.2024.3467912.")],
  nikolic: [rr("M. Nikolić, A. Stanimirović, and L. Stoimenov, “The evaluation of retrieval augmented generation systems for domain-specific question answering in Serbian language,” in "), it("Transformative Technologies Shaping a Smarter Society"), rr(", Lecture Notes in Networks and Systems. Cham, Switzerland: Springer, 2026, pp. 433–445, doi: 10.1007/978-3-032-04890-5_32.")],
  serbqa: [rr("J. Rađenović, O. Kitanović, R. Stanković, and M. Škorić, “Development of Serbian QA datasets through prompt-based generation and human validation,” in "), it("Proc. 15th Language Resources and Evaluation Conf. (LREC 2026)"), rr(", 2026, pp. 3369–3378.")],
  cohen: [rr("J. Cohen, “A coefficient of agreement for nominal scales,” "), it("Educational and Psychological Measurement"), rr(", vol. 20, no. 1, pp. 37–46, 1960, doi: 10.1177/001316446002000104.")],
  holm: [rr("S. Holm, “A simple sequentially rejective multiple test procedure,” "), it("Scandinavian Journal of Statistics"), rr(", vol. 6, no. 2, pp. 65–70, 1979.")],
  bgem3: [rr("J. Chen, S. Xiao, P. Zhang, K. Luo, D. Lian, and Z. Liu, “M3-Embedding: Multi-linguality, multi-functionality, multi-granularity text embeddings through self-knowledge distillation,” in "), it("Findings of the Association for Computational Linguistics: ACL 2024"), rr(", 2024, pp. 2318–2335, doi: 10.18653/v1/2024.findings-acl.137.")],
  me5: [rr("L. Wang, N. Yang, X. Huang, L. Yang, R. Majumder, and F. Wei, “Multilingual E5 text embeddings: A technical report,” arXiv preprint arXiv:2402.05672, 2024.")],
};
const order = [];
const c = (...keys) => keys.map((k) => {
  if (!REF[k]) throw new Error("unknown ref " + k);
  if (!order.includes(k)) order.push(k);
  return `[${order.indexOf(k) + 1}]`;
}).join(", ");

// ---------- Building blocks (layout follows the published IJCSMC style, e.g. vol. 15, no. 11, 2026) ----------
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
    children: [new TextRun({ text: num ? `${num}.    ${text}` : text, font: F, size: pt(10), smallCaps: true })],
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

// "RQ1 — text" style used for research questions and hypotheses
const dashed = (label, rest) => [r(label), r(" — " + rest)];

const tableCaption = (num, text) => [
  new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { before: 200, after: 0 }, keepNext: true,
    children: [new TextRun({ text: `TABLE ${num}`, font: F, size: pt(8) })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { after: 40 }, keepNext: true,
    children: [new TextRun({ text, font: F, size: pt(8), smallCaps: true })],
  }),
];

const thin = { style: BorderStyle.SINGLE, size: 4, color: "000000" };

// Full-grid tables as in the IJCSMC template. Cells: plain string, or "§..." = yellow placeholder.
// align: "center" (numeric tables) or "left" (text tables; header row is always centered).
function makeTable(widths, rows, { note, align = "center" } = {}) {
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
          const center = ri === 0 || (align === "center" && ci > 0);
          return new TableCell({
            width: { size: widths[ci], type: WidthType.DXA },
            borders: { top: thin, bottom: thin, left: thin, right: thin },
            margins: { top: 20, bottom: 20, left: 80, right: 80 },
            children: [new Paragraph({
              spacing: { after: 0 },
              alignment: center ? AlignmentType.CENTER : AlignmentType.LEFT,
              // short tables stay on one page; long ones may break (header row repeats)
              keepNext: rows.length <= 8 ? ri < rows.length - 1 : ri === 0,
              children: [new TextRun({ text: ph ? txt.slice(1) : txt, font: F, size: pt(9), highlight: ph ? "yellow" : undefined })],
            })],
          });
        }),
      })
    ),
  });
  const out = [table];
  if (note) out.push(new Paragraph({ alignment: AlignmentType.LEFT, spacing: { before: 40, after: 0 }, indent: { left: Math.round((TEXT_W - total) / 2) },
    children: [new TextRun({ text: note, font: F, size: pt(8), italics: true })] }));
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
    alignment: AlignmentType.CENTER, spacing: { before: 160, after: 80 }, keepNext: true,
    children: [new ImageRun({ type: "png", data: fs.readFileSync(path.join(FIG_DIR, file)),
      transformation: { width: widthPx, height: Math.round(widthPx * aspect) } })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { after: 200 },
    children: [new TextRun({ text: `Fig. ${num}  ${caption}`, font: F, size: pt(8) })],
  }),
];

// ---------- Content ----------
const children = [];

// Title & authors
children.push(new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { after: 280 },
  children: [new TextRun({ text: "Evaluating Retrieval-Augmented Generation for University Regulations in a Low-Resource Language", font: F, size: pt(24) })],
}));
children.push(new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { after: 120 },
  children: [
    r("Faris Gigić", { size: pt(11) }), r("1,*", { size: pt(11), superScript: true }),
    r("; Emir Prasovic", { size: pt(11) }), r("2", { size: pt(11), superScript: true }),
    r("; Ahmed Kedić", { size: pt(11) }), r("3", { size: pt(11), superScript: true }),
  ],
}));
children.push(new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { after: 0 },
  children: [r("1, 2, 3", { size: pt(10), superScript: true, italics: true }), r("Department of Information Technologies, International Burch University, Bosnia and Herzegovina", { size: pt(10), italics: true })],
}));
children.push(new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { after: 60 },
  children: [
    r("1 ", { size: pt(9), superScript: true, font: MONO }), r("faris.gigic@stu.ibu.edu.ba", { size: pt(9), font: MONO }),
    r("; ", { size: pt(9), font: MONO }),
    r("2 ", { size: pt(9), superScript: true, font: MONO }), r("emir.prasovic@stu.ibu.edu.ba", { size: pt(9), font: MONO }),
    r("; ", { size: pt(9), font: MONO }),
    r("3 ", { size: pt(9), superScript: true, font: MONO }), r("ahmed.kedic@stu.ibu.edu.ba", { size: pt(9), font: MONO }),
  ],
}));
children.push(new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { after: 360 },
  children: [r("* Corresponding author", { size: pt(9) })],
}));

const abs = (label, text, o = {}) => new Paragraph({
  alignment: AlignmentType.JUSTIFIED,
  spacing: { before: 0, after: 160 },
  ...o,
  children: [new TextRun({ text: label, font: F, size: pt(9), bold: true, italics: true }), new TextRun({ text, font: F, size: pt(9), bold: true })],
});
children.push(abs("Abstract— ",
  "Students repeatedly ask universities administrative questions whose answers are buried in long rulebooks. This paper evaluates a Retrieval-Augmented Generation (RAG) assistant built on six official documents of International Burch University (101 pages, in Bosnian), using 50 ground-truth questions posed in Bosnian, in English, and with typing errors. It compares Naive RAG with Parent-Document Retrieval across five values of a weight α that fuses vector similarity with BM25, three embedding models, and two hosted large language models, gpt-oss-120b (Groq) and Gemini 3.8 Flash. With the English-centric all-MiniLM-L6-v2, pure vector retrieval performed worst (MRR 0.175 vs. 0.403 at α = 0.5, p = 0.016) and English queries retrieved no relevant passage; typo correction did not help. With the multilingual BGE-M3, pure vector retrieval became the strongest setting (MRR 0.732), and 80% of the English questions retrieved the relevant passage. gpt-oss-120b answered faster than Gemini (median latency 0.70 vs. 2.29 s, p < 0.001). Both models refused every unanswerable question and 78 of 80 harder ones, and two independent graders (Cohen’s κ = 0.87) found no evidence of a difference in correctness (21 vs. 20 of 40 answerable questions). Every incorrect answer followed a retrieval failure; with the relevant passages supplied directly, automatically graded correctness rose from about 50% to 83% and 93% (p ≤ 0.002). On the deployed assistant’s full collection (44 PDF files, 123 web pages), retrieval accuracy decreased in every configuration, least with BGE-M3. Retrieval rather than generation limited answer quality, and the embedding model was its most important component; whether this holds for other institutions remains to be tested."));
children.push(abs("Keywords— ",
  "retrieval-augmented generation, hybrid search, BM25, large language models, low-resource languages, academic chatbots, university information systems",
  { spacing: { before: 0, after: 240 } }));

// ===== I. Introduction =====
children.push(H1("I", "Introduction"));
children.push(P("Universities are document-heavy organizations. Admission, enrollment, examinations, grading, scholarships, and graduation are governed by rulebooks, guides, and decisions that are published as long PDF files and updated from year to year. Students rarely read these documents in full. Instead, many of them ask the student office, often the same questions at the same points in the semester, and staff answer them by email, by phone, or in person. Automating the first line of this support is attractive because the questions are frequent, the answers already exist in writing, and students expect an answer immediately rather than within office hours."));
children.push(P(`Large Language Models (LLMs) make such automation technically easy, but not reliable. A general-purpose model has never seen the regulations of a specific university, and when asked about them it tends to “hallucinate”: it produces fluent, confident answers that are wrong. In an administrative setting the cost of a wrong answer is concrete, for example a missed deadline, an unpaid fee, or a misunderstood grading rule. Retrieval-Augmented Generation (RAG) addresses this problem by retrieving relevant passages from a verified document collection and instructing the model to answer only from them ${c("lewis")}. RAG has therefore become a widely used architecture for domain-specific assistants ${c("gao")}.`));
children.push(P("In this paper, an institutional assistant is a question-answering system that answers student questions only from the official documents of one institution and declines when those documents do not contain the answer. Both halves of this definition matter. An assistant that answers correctly when the information exists but invents an answer when it does not is unsafe, and an assistant that refuses too often is useless. Evaluating such a system therefore requires measuring retrieval accuracy, answer correctness, and refusal behavior together."));
children.push(P("Building an institutional assistant for a university in Bosnia and Herzegovina adds several difficulties. The documents are written in Bosnian, a morphologically rich language for which most off-the-shelf embedding models are poorly trained. The rulebooks for the first, second, and third study cycles share large passages of nearly identical wording, so a retriever can easily return the correct article from the wrong rulebook. Students write informally and with typing errors, and some of them ask in English. Finally, the choice of the generating model affects response time, cost, and the risk of answers that are not grounded in the retrieved context."));
children.push(P(`Existing RAG research offers many building blocks for these problems, including hybrid lexical and semantic retrieval ${c("bm25", "bruch")}, hierarchical chunking ${c("gao")}, reflective and corrective retrieval ${c("selfrag", "crag")}, and automated evaluation frameworks ${c("ragas", "ares")}. Most of this work, however, is evaluated on English or Chinese benchmarks over general-domain corpora; even the benchmarks that test whether a model declines questions its retrieved documents cannot answer use news data ${c("rgb")}. RAG assistants for university information have recently been evaluated for admissions ${c("chenadm", "khasanova")} and for the regulations of a Polish university ${c("polichat")}, and evaluations of RAG for Serbian have begun to appear ${c("nikolic")}. The authors are not aware, however, of a published study that evaluates retrieval, generation, and refusal jointly against ground truth for institutional regulations in Bosnian, although this statement rests on a non-systematic literature search. This paper addresses that gap. Its purpose is not to propose a new RAG method but to measure where a typical hybrid RAG pipeline succeeds and fails on real university regulations, and why. It makes four contributions:`));
children.push(bullet("It provides a ground-truth evaluation set of 50 questions over official university documents, with Bosnian, English, and misspelled variants and passage-level relevance annotations."));
children.push(bullet("It compares Naive RAG and Parent-Document Retrieval across five values of the hybrid weight α with paired statistical tests and bootstrap confidence intervals."));
children.push(bullet("It benchmarks the latency, throughput, token consumption, refusal behavior, and answer correctness of gpt-oss-120b served on Groq and Gemini 3.8 Flash on identical retrieved contexts, with an oracle-context condition that separates retrieval from generation errors."));
children.push(bullet("It shows that replacing an English-centric embedding model with a multilingual one removes most of the weakness of dense and cross-lingual retrieval, assesses a fuzzy query-correction module, and derives practical directions for institutional assistants in low-resource languages."));
children.push(P("Following the original study plan, gpt-oss-120b served on Groq is referred to as the speed-optimized model and Gemini 3.8 Flash as the analysis-focused model; these labels come from the plan and describe the role each model was chosen to represent, not a measured property of the models."));
children.push(P("The remainder of the paper is organized as follows. Section II introduces the background. Section III reviews related work. Section IV describes the research methodology, including the research questions, dataset, system, and experimental design. Section V reports the results, and Section VI discusses them and answers the research questions. Section VII derives implications and future directions, Section VIII discusses limitations and threats to validity, and Section IX concludes."));

// ===== II. Background =====
children.push(H1("II", "Background"));
children.push(H2("A", "Retrieval-Augmented Generation"));
children.push(P(`LLMs store knowledge in their parameters, which makes that knowledge static, difficult to update, and impossible to trace to a source. Lewis et al. ${c("lewis")} introduced RAG to separate the reasoning engine from the knowledge source: a retriever selects passages from an external, non-parametric index, and a generator conditions its answer on them. The knowledge can then be updated by re-indexing documents instead of retraining the model, and every answer can be traced back to the passages it was based on. Gao et al. ${c("gao")} distinguish three generations of such systems. Naive RAG indexes fixed-size chunks and passes the top results directly to the model; Advanced RAG adds pre-retrieval optimization, such as query rewriting, and post-retrieval steps, such as re-ranking; and Modular RAG composes these steps into flexible pipelines. They show that Naive RAG suffers both from low precision, retrieving irrelevant chunks, and from low recall, missing necessary evidence, and that the quality of the retrieved context is the main determinant of answer quality. For an institutional assistant, this means that the regulations themselves can be the single source of truth, but only if the retriever reliably finds the right article.`));
children.push(H2("B", "Lexical, Dense, and Hybrid Retrieval"));
children.push(P(`Two families of retrievers are used in RAG. Lexical retrievers score documents by the terms they share with the query. The probabilistic BM25 ranking function ${c("bm25")} weights term frequency by inverse document frequency and normalizes for document length, and it remains a strong baseline, especially for queries that depend on exact terminology. Dense retrievers embed queries and documents in a vector space and retrieve the nearest neighbors, so semantically related text can be found even without shared words. Dense passage retrieval with trained dual encoders ${c("dpr")} outperformed BM25 on open-domain question answering, but on the heterogeneous BEIR benchmark BM25 remained a robust zero-shot baseline that many dense models did not beat outside their training domain ${c("beir")}. Approximate nearest-neighbor indices such as Hierarchical Navigable Small World (HNSW) graphs ${c("hnsw")} make this search fast over large collections and underpin vector stores such as ChromaDB. The two families fail differently: lexical retrieval misses paraphrases and synonyms, while dense retrieval misses rare terms and depends heavily on the language coverage of the embedding model. Hybrid search combines them, either by a convex combination of normalized scores with a weight α or by fusing ranks, as in reciprocal rank fusion ${c("rrf")}. With a convex combination, α = 0 gives a pure keyword search engine, α = 1 a purely semantic one, and intermediate values fuse both signals. Bruch et al. ${c("bruch")} found that a convex combination with a tuned α outperformed reciprocal rank fusion both in-domain and out-of-domain, and that α can be tuned with a small number of labeled queries. For administrative queries, which mix exact terms (“ECTS”, “re-sit exam”) with free paraphrase, the best α is therefore an empirical question for each corpus.`));
children.push(H2("C", "Chunking Strategies"));
children.push(P(`Before indexing, documents are split into chunks. The chunk size creates a trade-off ${c("gao")}. Small chunks give precise embeddings, because each represents a single idea, but they lose the surrounding context that the generator needs: an article on exam re-sits may be split from the paragraph that defines who is eligible. Large chunks preserve context but dilute the embedding and introduce irrelevant text. Naive RAG uses a single fixed chunk size. Parent-Document Retrieval separates the two roles: small child chunks are indexed for retrieval, and when a child is retrieved, the larger parent chunk that contains it is passed to the generator. This is attractive for legal and administrative texts, where articles are short but refer to definitions and exceptions in neighboring paragraphs. The cost is longer prompts, and longer contexts are not free: LLMs use information placed in the middle of a long input less reliably than information at its beginning or end ${c("lostmiddle")}.`));
children.push(H2("D", "Tokenization and Low-Resource Languages"));
children.push(P(`LLMs and embedding models do not process words but subword tokens. Mielke et al. ${c("mielke")} trace the history of open-vocabulary modeling and show that subword vocabularies reflect the languages they were trained on. Rust et al. ${c("rust")} show that the quality of a multilingual model’s tokenizer for a language strongly affects the model’s performance in that language, and Petrov et al. ${c("petrov")} show that the same content can require several times more tokens in some languages than in English. Bosnian is a highly inflected language: a single noun can appear in seven cases and two numbers, and verbs carry person, number, and aspect. Vocabularies trained predominantly on English fragment such words into many short units. This increases token counts, latency, and cost, and it weakens both lexical matching, because different inflected forms of the same word do not match exactly, and dense matching, because the embedding model has seen little Bosnian text. An evaluation of an institutional assistant in Bosnian should therefore expect retrieval, rather than generation, to be the more fragile component.`));

// ===== III. Related Work =====
children.push(H1("III", "Related Work"));
children.push(P("Related work falls into five groups: advanced RAG architectures, generative models and inference services, multilingual embeddings, evaluation of RAG systems, and chatbots for student support in higher education. Table I summarizes the representative studies and their relevance to this paper."));
children.push(H2("A", "Advanced RAG Architectures"));
children.push(P(`Recent work moves from passive retrieval to pipelines that decide when and how to retrieve and that check what they retrieve. Self-RAG ${c("selfrag")} trains the model to emit reflection tokens that indicate whether retrieval is needed and whether the generated text is supported by the retrieved passages. Corrective RAG (CRAG) ${c("crag")} adds a lightweight retrieval evaluator that labels retrieved documents as correct, incorrect, or ambiguous and triggers corrective actions, such as a web search, when retrieval is poor. GraphRAG ${c("graphrag")} extracts an entity knowledge graph from the corpus and summarizes its communities, which supports questions that require connecting information across many documents. These approaches target exactly the failure that matters for institutional assistants, namely acting on wrong or insufficient context, but they add training, extra model calls, or indexing cost, and they have been evaluated mainly on English benchmarks.`));
children.push(H2("B", "Generative Models and Inference Services"));
children.push(P(`The generator determines answer quality, latency, and cost. Open-weight model families such as Llama ${c("llama3")} and OpenAI’s gpt-oss ${c("gptoss")} provide strong alternatives to proprietary models; gpt-oss-120b is a sparse Mixture-of-Experts model with a configurable reasoning effort. When such models are served on specialized inference hardware, such as Groq’s Language Processing Units, which build on its tensor streaming processor architecture ${c("abts")}, they reach very high generation throughput. Google’s Gemini family ${c("gemini15")} follows a proprietary approach with very long context windows. Long-context models are an alternative to RAG, since an entire rulebook can be supplied in a single prompt, but for frequently updated document collections and cost-sensitive deployments retrieval remains attractive, because it sends only the relevant passages. For student support, latency matters as much as correctness, yet published comparisons of hosted models rarely measure both on the same grounded task.`));
children.push(H2("C", "Multilingual Embeddings"));
children.push(P(`Sentence-BERT ${c("sbert")} established efficient sentence embeddings for semantic search, and its compact derivatives, such as all-MiniLM-L6-v2, are common defaults in RAG frameworks. These models are trained predominantly on English data. Multilingual models address this limitation: BGE-M3 ${c("bgem3")} supports more than 100 languages and combines dense, sparse, and multi-vector retrieval in one model, and multilingual E5 ${c("me5")} is trained contrastively on multilingual text pairs. Both report strong cross-lingual retrieval, in which a query in one language retrieves documents in another. The MTEB benchmark ${c("mteb")} shows, however, that no single embedding model dominates across tasks, so the choice of a model must be validated on the target corpus. For Bosnian, Croatian, Montenegrin, and Serbian, BERTić ${c("bertic")} provides a transformer pre-trained on web text in these languages, but it is an encoder language model rather than a sentence-embedding model trained for retrieval. The behavior of multilingual retrieval models on formal Bosnian regulations has not, to the authors’ knowledge, been reported, and the cost of using an English-centric default in such a setting has not been quantified.`));
children.push(H2("D", "Evaluation of RAG Systems"));
children.push(P(`Evaluation of RAG systems must cover both retrieval and generation. The RGB benchmark ${c("rgb")} measures four abilities of LLMs in RAG, among them negative rejection, i.e. declining to answer when the retrieved documents do not contain the answer, which corresponds to the refusal behavior measured in this paper. RAGAS ${c("ragas")} scores faithfulness, answer relevance, and context relevance with an LLM judge and without reference answers, and ARES ${c("ares")} scores the same dimensions with judges calibrated on a small set of human annotations. Automated metrics are convenient, but for a small institutional corpus a ground-truth set with known source passages allows retrieval and generation errors to be separated exactly. This paper follows that route and combines ground-truth retrieval metrics, refusal behavior, and manual answer grading.`));
children.push(H2("E", "Chatbots for Student Support in Higher Education"));
children.push(P(`Chatbots in education have been the subject of several systematic reviews ${c("okonkwo", "wollny")}, and recent systems apply RAG to student-facing university information. Chen et al. ${c("chenadm")} built an admission chatbot with RAG and reported that average answer accuracy rose from 41.4% for the plain LLM to 89.5% across three universities. Khasanova Zafar kizi and Suh ${c("khasanova")} compared dense, maximal-marginal-relevance, and hybrid retrieval, two chunking methods, and open-source and commercial LLMs for international student admissions, and found that well-optimized open-source pipelines performed comparably to GPT-4o. Olawore et al. ${c("olawore")} reported that a university-specific RAG chatbot answered more accurately than general GPT models, and Neumann et al. ${c("neumann")} evaluated a RAG-based course chatbot integrated into Moodle for student acceptance and answer accuracy. Closest to the present study, PoliChat ${c("polichat")} answers questions on the documents and regulations of a Polish university with citations and examines how document length and prompting affect retrieval and answer quality. For Serbian, evaluations of domain-specific RAG ${c("nikolic")} and new question-answering datasets ${c("serbqa")} have only recently appeared. To the authors’ knowledge, none of these studies combines ground-truth retrieval metrics with refusal on unanswerable questions for institutional regulations in a low-resource language.`));
children.push(...tableCaption("I", "Overview of Representative Related Studies"));
children.push(...makeTable([1700, 1500, 2300, 2100, 2100], [
  ["Study", "Focus", "Retrieval approach", "Evaluation", "Relevance to this study"],
  [`Lewis et al. ${c("lewis")}`, "Foundational RAG", "Dense retrieval over Wikipedia", "Open-domain QA benchmarks", "Grounding answers in an external corpus"],
  [`Gao et al. ${c("gao")}`, "Survey and taxonomy", "Naive, Advanced, Modular RAG", "Literature synthesis", "Limitations of Naive RAG; chunking"],
  [`Robertson & Zaragoza ${c("bm25")}`, "Lexical ranking", "BM25", "IR benchmarks", "Lexical component of hybrid search"],
  [`Bruch et al. ${c("bruch")}`, "Hybrid fusion", "Convex combination vs. reciprocal rank fusion", "In-domain and out-of-domain IR benchmarks", "Fusion scheme and tuning of α"],
  [`Malkov & Yashunin ${c("hnsw")}`, "ANN indexing", "HNSW graphs", "Speed and recall", "Index behind vector stores"],
  [`Asai et al. ${c("selfrag")}`, "Reflective RAG", "On-demand retrieval, reflection tokens", "QA, fact verification, long-form", "Self-assessment of grounding"],
  [`Yan et al. ${c("crag")}`, "Corrective RAG", "Retrieval evaluator, corrective search", "QA, long-form generation", "Handling wrong or ambiguous retrieval"],
  [`Edge et al. ${c("graphrag")}`, "Graph-based RAG", "Entity graph, community summaries", "Query-focused summarization", "Questions spanning several documents"],
  [`Chen et al. ${c("bgem3")}`, "Multilingual embeddings", "Dense, sparse, multi-vector", "Multilingual and cross-lingual retrieval", "Remedy for cross-lingual failure"],
  [`Chen et al. ${c("rgb")}`, "RAG benchmark", "Retrieved news passages", "Noise robustness, negative rejection, integration, counterfactuals", "Refusal when the context lacks the answer"],
  [`Es et al. ${c("ragas")}`, "RAG evaluation", "— (metric framework)", "Faithfulness, answer and context relevance", "Metrics for future evaluation"],
  [`Wojtasik et al. ${c("polichat")}`, "University regulations chatbot", "RAG with citations", "Annotated regulations dataset", "Closest application; Polish"],
  ["This study", "Institutional assistant", "Hybrid BM25 + vector; Naive vs. Parent-Document", "Ground-truth Hit@k, MRR, latency, refusal, manual grades", "Bosnian university regulations"],
], { align: "left" }));
children.push(spacer());
children.push(P("Overall, the literature provides the necessary components: hybrid retrieval, hierarchical chunking, multilingual embeddings, corrective mechanisms, and evaluation metrics. What is missing is evidence on how a typical combination of these components behaves on institutional regulations in a low-resource language, which component limits answer quality, and how two hosted models compare on identical grounded contexts. The following sections provide that evidence."));

// ===== IV. Research Methodology =====
children.push(H1("IV", "Research Methodology"));
children.push(P("This section states the research questions and hypotheses, describes the knowledge base and evaluation questions, the system under test, and the experimental design, defines the metrics and statistical tests, and lists the deviations from the original study plan. Fig. 1 relates the stages of the pipeline to the experiments."));
children.push(...figure("fig0_architecture.png", 620, 3.3 / 6.6, 1, "Pipeline of the evaluated assistant and the factors varied in Experiments A–D (Experiments E–I are described in Section IV-E)"));
children.push(H2("A", "Research Questions and Hypotheses"));
children.push(P("The study determines which combination of settings yields the most accurate and efficient responses when querying an institutional knowledge base. Three research questions structure the study:"));
children.push(bullet(dashed("RQ1", "Does combining keyword-based search (BM25) with semantic vector search retrieve more relevant passages than either method alone, and does Parent-Document Retrieval improve on Naive RAG?")));
children.push(bullet(dashed("RQ2", "How do gpt-oss-120b served on Groq and Gemini 3.8 Flash differ in latency, throughput, token consumption, refusal behavior, and answer correctness when given identical retrieved contexts?")));
children.push(bullet(dashed("RQ3", "How do retrieval and generation accuracy compare for questions formulated in Bosnian and in English over the same Bosnian knowledge base?")));
children.push(P("The hypotheses below are stated as formulated in the study plan, before any data were collected; Section IV-H lists where the executed study deviated from that plan."));
children.push(bullet(dashed("H1", "A balanced hybrid configuration (α = 0.5) is the most effective, because it recognizes specific administrative terms and the general intent of a question at the same time.")));
children.push(bullet(dashed("H2", "The speed-optimized model (gpt-oss-120b served on Groq) demonstrates significantly lower response latency, whereas the analysis-focused model (Gemini 3.8 Flash) exhibits a higher capacity for reasoning through complex academic regulations, i.e. higher answer correctness.")));
children.push(bullet(dashed("H3", "Retrieval confidence and generation accuracy are higher for English-language queries and documents, because standard embedding models are structurally aligned with English, whereas Bosnian-language queries reveal gaps in semantic mapping and keyword matching.")));
children.push(H2("B", "Knowledge Base"));
children.push(P("The knowledge base consists exclusively of official documents of International Burch University (IBU) in Bosnian, published as PDF files (Table II). They are written in formal legal language with a hierarchical structure of articles and paragraphs, and the three study-cycle rulebooks share large portions of nearly identical wording. The rulebook on academic appointments contains no information relevant to the evaluation questions and is indexed as a realistic distractor. A 35-item FAQ collection used in an earlier pilot was excluded, because several of its answers, for example on grading rules and office locations, contradicted the official rulebooks. Experiment I additionally uses the full collection of the deployed assistant (Section V-K)."));
children.push(...tableCaption("II", "Documents in the Knowledge Base"));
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
children.push(P("The documents were indexed with two chunking schemes. Naive RAG uses 800-character chunks with a 150-character overlap and yields 418 chunks. Parent-Document Retrieval uses 400-character child chunks with a 50-character overlap, mapped to 2000-character parent chunks with a 200-character overlap, and yields 833 child and 182 parent chunks."));
children.push(H2("C", "Evaluation Questions"));
children.push(P("The evaluation set contains 50 questions: 40 answerable questions distributed over five documents (Table II) and 10 unanswerable questions on plausible student topics that the documents do not cover, such as parking or cafeteria prices, for which the correct behavior is to refuse. Each question exists in three variants: a natural Bosnian formulation, an English translation, and a Bosnian version with realistic typing errors. For every answerable question, the ground truth consists of the source file, the page, and one or more verbatim phrases that contain the answer, together with the expected answer and its key facts. The questions were drafted with LLM assistance, with the instruction to paraphrase rather than copy the documents, and were checked against the source documents. The misspelled variants were produced in the same step and contain two to three typical errors each, such as missing diacritics and swapped or omitted letters; they are therefore synthetic rather than collected from real students. An automatic validator confirmed that every ground-truth phrase occurs on the stated page and that at least one naive and one parent chunk contains it, so that a retrieval hit is always attainable. Because the 10 original unanswerable questions concern campus facilities and are easy to recognize as out of scope, a second set of 20 harder unanswerable questions was added after the main experiments. They are phrased like regulation questions, for example on the minimum TOEFL score for Master’s admission, the annual tuition, the price of the dormitory, or the amount of the Erasmus+ grant, and several are near misses: the documents discuss the topic but do not state the value asked for. They were drafted with LLM assistance, and a keyword search of the six documents confirmed that none of them is answered there."));
children.push(H2("D", "System Architecture"));
children.push(P("A research application was developed in Python on top of the LangChain framework, with a Gradio research panel and a command-line interface. Its pipeline consists of five stages:"));
children.push(numbered([r("Ingestion: ", { italics: true }), r(`PDF documents are loaded page by page, split with the recursive character splitter of LangChain (separators: blank line, line break, sentence end, space) according to both chunking schemes, and embedded with the all-MiniLM-L6-v2 sentence-transformer model ${c("sbert")} as unit-length vectors. Naive and child chunks are stored in separate ChromaDB collections (HNSW index, squared L2 distance), and parent chunks in a document store.`)]));
children.push(numbered([r("Query processing: ", { italics: true }), r(`a fuzzy correction module, built on a vocabulary of all words with four or more characters in the knowledge base, replaces query tokens that do not occur in it. Stage one uses the normalized edit-distance similarity of the RapidFuzz library ${c("rapidfuzz")} (threshold 82%) to catch ordinary typos; stage two applies the same measure to alphabetically sorted characters (threshold 85%) to catch scrambled words. The corrected query is used only for retrieval.`)]));
children.push(numbered([r("Hybrid retrieval: ", { italics: true }), r("the vector search returns the max(4n, 20) chunks nearest to the query embedding, where n is the number of results requested (20 candidates for Naive RAG, 40 for child chunks). Their vector score is s"), sub("vec"), r(" = max(0, 1 − d / √2), where d is the squared L2 distance reported by ChromaDB (the default relevance function of LangChain); all other chunks receive s"), sub("vec"), r(" = 0. BM25 (BM25Okapi of rank-bm25 with k"), sub("1"), r(" = 1.5 and b = 0.75) scores every chunk of the collection. Queries and chunks are tokenized for BM25 by lower-casing and splitting on whitespace, without stemming or punctuation removal, so inflected forms such as “ispit”, “ispita”, and “ispitu” (exam) are distinct terms. The BM25 scores are min–max normalized over the whole collection to give s"), sub("bm25"), r(", whereas s"), sub("vec"), r(" is not normalized. The two scores are fused according to (1), chunks with a fused score below 0.3 are discarded, and ties are broken arbitrarily. Naive RAG returns the top k = 5 chunks; Parent-Document Retrieval takes the top 10 child chunks and returns up to five distinct parent chunks in the order of their best-ranked child. Because the two scores come from different candidate sets and only s"), sub("bm25"), r(" is normalized, α does not weight the two signals symmetrically, and α = 0.5 should not be read as an equal contribution of both; Section V-A reports a sensitivity check with matched normalization.")]));
children.push(numbered([r("Generation: ", { italics: true }), r("the system prompt, the retrieved chunks, each labeled with its source and separated by a delimiter, and the original, uncorrected question are sent to the selected LLM. The prompt, written in Bosnian and translated in the Appendix, instructs the model to answer only from the context and in the language of the question, and otherwise to reply with a fixed refusal message that directs the student to the student office. The temperature is 0.2, the output limit 1024 tokens, and the reasoning level “low” for both models.")]));
children.push(numbered([r("Logging: ", { italics: true }), r("token counts are taken from the usage metadata returned by each API, and all variables in Table IV are recorded for every run.")]));
children.push(equation([
  r("score(q, d) = α · s"), sub("vec"), r("(q, d) + (1 − α) · s"), sub("bm25"), r("(q, d)"),
], 1));
children.push(H2("E", "Experimental Design"));
children.push(P("Nine experiments were conducted (Table III). Experiment A varies the retrieval strategy and α. Experiments B–D use a configuration fixed in advance, Naive RAG with α = 0.5 and query correction enabled, so that both models in Experiment D receive identical contexts. In Experiment D every Bosnian question was submitted three times per model and every English question once, giving 200 calls per model, with a pause of 2.5 s between consecutive calls. Calls were limited by a hard timeout of 90 s without hidden client retries, and transient provider errors were retried by the experiment harness. Calls that failed in earlier sessions (24) were repeated successfully and excluded from the analysis. Experiment E was added after the main experiments: it repeats Experiments A and C with two multilingual embedding models instead of all-MiniLM-L6-v2, multilingual-e5-base with the input prefixes “query: ” and “passage: ” prescribed for it, and the dense vectors of BGE-M3, with identical chunks, BM25 index, and settings. English queries were evaluated with and without query correction. Experiment E covers retrieval only. Three generation experiments were added after the review of the first results. In Experiment F (oracle context), each answerable Bosnian question was answered by both models with the ground-truth chunks of the question, at most five, in place of the retrieved context, so that answer errors can be attributed either to retrieval or to generation. In Experiment G, Experiment D was repeated with BGE-M3 instead of all-MiniLM-L6-v2 and otherwise unchanged (Naive RAG, α = 0.5, query correction, one repetition), and English questions were answered with α = 1 and without query correction, the configuration suggested by Experiment E; Experiment G was completed only for Gemini, because the daily token limit of the free GroqCloud tier stopped the gpt-oss-120b run after 16 of 100 questions. In Experiment H, both models answered the 20 hard unanswerable questions with the retrieval configuration of Experiment D and with BGE-M3. Finally, to test whether the best α found in Experiments A and E is an artifact of selecting it on the same questions, α was selected on a random half of the 40 questions and evaluated on the other half, over 2,000 random splits. Experiment I repeats the retrieval experiments A, C, and E over the full document collection of the deployed assistant (Section V-K)."));
children.push(...tableCaption("III", "Experimental Evaluation Matrix"));
children.push(...makeTable([1500, 3900, 4300], [
  ["Experiment", "Factor and levels", "Metrics"],
  ["A (RQ1)", "Naive vs. Parent-Document × α ∈ {0, 0.25, 0.5, 0.75, 1}", "Hit@1/3/5, MRR, threshold rejections"],
  ["B", "Misspelled queries, correction on vs. off", "Hit@1/5, MRR, false-correction rate"],
  ["C (RQ3)", "Bosnian vs. English queries", "Hit@1/5, MRR"],
  ["D (RQ2, RQ3)", "gpt-oss-120b (Groq) vs. Gemini 3.8 Flash", "Latency, tokens/s, tokens, refusal rate, correctness"],
  ["E (RQ1, RQ3)", "all-MiniLM-L6-v2 vs. multilingual-e5-base vs. BGE-M3, repeating A and C", "Hit@1/5, MRR; held-out selection of α"],
  ["F (RQ2)", "Oracle context (ground-truth chunks) vs. retrieved context", "Correctness, refusal rate"],
  ["G (RQ2, RQ3)", "Generation with BGE-M3 retrieval (Gemini 3.8 Flash)", "Hit@5, correctness, refusal rate"],
  ["H (RQ2)", "20 hard unanswerable questions × two retrievers × two models", "Refusal rate"],
  ["I (RQ1, RQ3)", "Six-document index vs. full collection (44 PDF files, 123 web pages) × three embedding models, repeating A, C, and E", "Hit@5, MRR; sources of displacing chunks"],
], { align: "left" }));
children.push(spacer());
children.push(H2("F", "Experimental Environment"));
children.push(P(`The retrieval experiments were run on 10 November 2026, and the generation experiments between 10 and 11 November 2026 (gpt-oss-120b) and on 11 November 2026 (Gemini). The models were accessed through the GroqCloud API (model identifier openai/gpt-oss-120b) ${c("groq")} and the Gemini API (gemini-3.8-flash) ${c("geminidocs")}. Because hosted models can be updated without a change of identifier, the dates are reported to delimit the model versions evaluated. gpt-oss-120b was used on the free tier of GroqCloud, whose daily token limit required the experiment to be split over two days, whereas Gemini was used on the paid tier (Tier 1) of the Gemini API, because the free tier repeatedly returned capacity errors. The software environment comprised Python 3.12, LangChain 1.2 (langchain-groq 1.1.2, langchain-google-genai 4.2.1), ChromaDB 1.5.5, rank-bm25 0.2.2, RapidFuzz 3.14, sentence-transformers 3.0.1, and SciPy 1.13. All experiments were run from a single client in Sarajevo. Experiment E was run on 28 November 2026 on indexes rebuilt from the same documents (models intfloat/multilingual-e5-base and BAAI/bge-m3); with all-MiniLM-L6-v2, the rebuilt index reproduced Table V except for one tie (Section V-A). Experiments F–H were run on 28 November 2026 with the same model identifiers and settings, and Experiment I on the same day with the same software on indexes of the full collection.`));
children.push(H2("G", "Evaluation Metrics and Statistical Analysis"));
children.push(P("A retrieved chunk is relevant if it comes from a ground-truth file and contains one of the ground-truth phrases after whitespace normalization. In Parent-Document Retrieval this test is applied to the returned parent chunks, so the top five results cover up to 10,000 characters, compared with 4,000 characters for Naive RAG. Hit@k indicates whether a relevant chunk appears among the top k results, and the mean reciprocal rank is"));
children.push(equation([r("MRR = (1 / |Q|) · Σ"), sub("q∈Q"), r(" 1 / rank"), sub("q"), r(" ,")], 2));
children.push(P([r("where rank"), sub("q"), r(" is the position of the first relevant chunk, and the term is 0 if none is retrieved. A response is classified as a refusal when a regular expression detects the core phrase of the refusal message (“I do not have that information”) in Bosnian or English. The first-repetition answers to the answerable questions were graded by the first author against the expected answer, its key facts, and the source page, in four categories: correct (all key facts present and nothing that contradicts the source), partially correct (some key facts missing, or a minor unsupported detail added), incorrect (a wrong key fact, including rules of a different study cycle and the claim that the rulebook does not specify a value that it does specify), and refused. The answers were presented in random order and without model names, so the grader was blind to the model that produced them. The second author, who had not seen the first author’s grades, the model names, or any comments on the answers, then graded the same 80 answers independently with the same written rubric. The first author’s grades, assigned before the second grading, are reported as primary. The answers of Experiments F and G were graded automatically: an answer counts as correct when every key fact of the question occurs in it, allowing for numbers written as digits or words and for small spelling differences (RapidFuzz partial ratio ≥ 85), and as refused when it contains the refusal message or the system’s fallback message. Against the human grades of the 80 answers of Experiment D, this automatic grade agreed on 88.8% of the answers (correct versus not correct: 90.0%, κ = 0.80) and counted 39 correct answers where the first author counted 41; it cannot detect wrong additional statements, so it slightly overstates correctness for partially correct answers and understates it for correct answers that paraphrase the key facts. Because the key facts are written in Bosnian, English answers were not graded automatically. Every run is logged with the variables in Table IV, so that each reported number can be traced back to individual runs.")]));
children.push(P(`Because the same questions are evaluated under all configurations, the samples are paired. Differences across the five α values are tested with the Friedman test on reciprocal ranks, followed by Wilcoxon signed-rank tests against α = 0.5 with Holm correction ${c("holm")}. Two configurations are compared with the Wilcoxon signed-rank test for continuous measures and with the exact McNemar test ${c("mcnemar")} for binary outcomes. Because the three repetitions of a question are not independent, all comparisons of repeated calls are made per question: latency and throughput on per-question medians, and refusal rates with an exact sign test on the questions for which the two models differ. Effect sizes are reported as paired mean differences in MRR with 95% percentile bootstrap confidence intervals (CI) over questions (10,000 resamples). Inter-annotator agreement is reported as raw agreement and Cohen’s κ ${c("cohen")}. The significance level is 0.05.`));
children.push(...tableCaption("IV", "Variables Recorded for Each Run"));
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
], { align: "left" }));
children.push(spacer());

children.push(H2("H", "Deviations from the Study Plan"));
children.push(P("The executed study deviates from the original study plan in five respects, which are reported here so that the results can be read against the plan:"));
children.push(bullet(dashed("Generative models", "the plan specified Llama 3.3 served on Groq and Gemini 2.0 Flash. These models were no longer available through the respective APIs when the experiments were run, and they were replaced by the closest available counterparts: gpt-oss-120b on Groq as the speed-optimized open-weight model and Gemini 3.8 Flash as the analysis-focused proprietary model.")));
children.push(bullet(dashed("Tokenization analysis", "the plan included a comparison of local tokenizers (tiktoken and the Llama tokenizer). Because local tokenizers do not reproduce the tokenization of the hosted models finally evaluated, token counts were taken from the usage metadata returned by each API instead.")));
children.push(bullet(dashed("Answer evaluation", "the plan foresaw an LLM-as-a-judge faithfulness score. Because a ground truth with known source passages was available, retrieval was evaluated with Hit@k and MRR and answers were graded manually by two independent human graders (Section IV-G); reference-free metrics such as RAGAS are left for future work.")));
children.push(bullet(dashed("Knowledge base", "the plan included PDF regulations, a JSON FAQ collection, and pages from the university website. The FAQ collection was excluded because it contradicted the official rulebooks (Section IV-B), and website pages were not included in the main experiments, so the knowledge base of Experiments A–H consists only of the six official PDF documents in Table II. The full collection of the deployed assistant, which adds 38 PDF documents and 123 curriculum web pages, was used only in the supplementary retrieval Experiment I.")));
children.push(bullet(dashed("Scope of the experiments", "the plan tested α ∈ {0, 0.5, 1}; the executed study added α = 0.25 and 0.75. English was evaluated as queries over Bosnian documents only, because no English versions of the documents were included, and unanswerable questions were added to measure refusal behavior.")));

// ===== V. Results =====
children.push(H1("V", "Results"));
children.push(P("This section reports Experiments A–D in the order of the pipeline, namely retrieval configuration, query correction, query language, and generation, followed by results by topic, the multilingual embedding models of Experiment E, the oracle and multilingual generation experiments (F, G), the hard unanswerable questions (H), and the full document collection (I)."));
children.push(H2("A", "Hybrid Retrieval and Chunking Strategy (RQ1)"));
children.push(P("Table V and Fig. 2 show retrieval accuracy for the 40 answerable Bosnian questions. The α value had a significant effect for Naive RAG (Friedman χ² = 16.69, p = 0.002) but not for Parent-Document Retrieval (χ² = 7.85, p = 0.097). Pure vector retrieval (α = 1) was clearly the weakest setting: for Naive RAG its MRR of 0.175 was less than half of the 0.403 obtained at α = 0.5 (difference −0.228, 95% CI [−0.366, −0.094], Holm-adjusted p = 0.016). In contrast, the differences between α = 0, 0.25, 0.5, and 0.75 were small and not significant (all adjusted p ≥ 0.38), with all CIs of the differences to α = 0.5 lying within ±0.13 and including zero. The highest MRR, 0.467, was obtained by Parent-Document Retrieval at α = 0.25, and the highest Hit@5, 0.650, by Parent-Document Retrieval at α = 0 and α = 0.5."));
children.push(P("Parent-Document Retrieval achieved a higher MRR than Naive RAG at every α value, by 0.04–0.14, but the paired difference was significant only at α = 1 (0.141, 95% CI [0.012, 0.273], Wilcoxon p = 0.039; p ≥ 0.25 and CIs including zero otherwise). This comparison favors Parent-Document Retrieval by design, because its top five results contain up to 2.5 times more text in which a ground-truth phrase can occur (Section IV-G); the advantage therefore cannot be attributed to the chunking strategy alone, and two supplementary comparisons with equal or smaller amounts of text were made. With a similar text budget, Naive RAG with its top 12 chunks (about 9,600 characters) retrieved a relevant chunk at least as often as Parent-Document Retrieval with five parents at every α except α = 1 (0.625–0.775 vs. 0.600–0.650; McNemar p ≥ 0.11). When relevance in Parent-Document Retrieval was judged on the best-ranked child chunk of each returned parent, its Hit@5 fell to 0.200–0.425, below that of Naive RAG (at α = 0.5: 0.375 vs. 0.575, p = 0.021; these runs request more candidates, so the Naive values differ slightly from Table V). The higher MRR of Parent-Document Retrieval in Table V therefore reflects its larger retrieval unit rather than better retrieval. The similarity threshold of 0.3 never rejected a query: none of the 10 unanswerable questions was stopped at the retrieval stage under any configuration, so refusals depend entirely on the generator. With all-MiniLM-L6-v2, these results mean that the lexical signal is indispensable, while the exact value of α within the mixed range matters little; Section V-H shows that this no longer holds with a multilingual embedding model."));
children.push(P("Because the implemented fusion normalizes only the BM25 score (Section IV-D), Experiment A was repeated with both scores computed for every chunk and min–max normalized over the collection. The rebuilt index reproduced Table V except for one tie between near-identical chunks of two rulebooks (Parent-Document Retrieval, α = 0: MRR 0.461 instead of 0.449). With matched normalization, pure vector retrieval remained the weakest setting (Naive RAG: MRR 0.175 vs. 0.440 at α = 0.5, Holm-adjusted p = 0.008), the Friedman test was significant for both strategies (p < 0.001 and p = 0.016), no mixed setting differed significantly from α = 0.5 (all adjusted p ≥ 0.74), and no configuration changed significantly relative to the original normalization (all p ≥ 0.21). The position of the maximum, however, shifted: the highest MRR was obtained at α = 0.5 instead of α = 0.25 for both Naive RAG (0.440) and Parent-Document Retrieval (0.477, Hit@5 = 0.700). The qualitative conclusions are therefore robust to the normalization, whereas the best α within the mixed range is not and must be tuned with the fusion that is actually deployed."));
children.push(...tableCaption("V", "Retrieval Accuracy on 40 Answerable Bosnian Questions"));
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
], { note: "Naive = Naive RAG; Parent = Parent-Document Retrieval (relevance judged on the returned parent chunks)." }));
children.push(...figure("fig1_retrieval_alpha.png", 600, 2.5 / 6.4, 2, "MRR (left) and Hit@5 (right) as a function of the hybrid weight α for both retrieval strategies (n = 40)"));
children.push(H2("B", "Fuzzy Query Correction"));
children.push(P("For the 50 misspelled queries, enabling correction raised the MRR on the 40 answerable questions from 0.375 to 0.410 and Hit@5 from 0.500 to 0.550 (Naive RAG, α = 0.5), but neither difference was significant (MRR difference 0.035, 95% CI [−0.031, 0.113], Wilcoxon p = 0.41; McNemar for Hit@5, 3 vs. 1 discordant pairs, p = 0.63). Misspellings themselves reduced accuracy only slightly compared with correctly written queries (MRR 0.403). The corrector altered 49 of the 50 misspelled queries, but it also altered 43 of the 50 correctly written ones (86%), replacing valid inflected words with similar vocabulary entries, for example “smijem” (may I) → “mjestima” (places) and “čekati” (to wait) → “kartice” (cards)."));
children.push(P("A supplementary run on the correctly written queries without correction gave an MRR of 0.420 vs. 0.403 for Naive RAG (p = 0.86) and 0.415 vs. 0.447 for Parent-Document Retrieval (p = 0.13). These false corrections therefore did not significantly harm retrieval either, but they show that the module offers no measurable benefit with a vocabulary of this size. In a morphologically rich language, many valid inflected forms are simply absent from a 101-page vocabulary and are treated as typos."));
children.push(H2("C", "Bosnian versus English Queries (RQ3)"));
children.push(P("Cross-lingual retrieval failed completely. For the English versions of the 40 answerable questions, not a single relevant chunk was retrieved (Hit@1 = Hit@5 = MRR = 0), compared with Hit@1 = 0.325, Hit@5 = 0.525, and MRR = 0.403 for the Bosnian versions (MRR difference 0.403, 95% CI [0.267, 0.545]; McNemar for Hit@5, 21 vs. 0 discordant pairs, p < 0.001). Consequently, both models answered all 40 answerable English questions with the refusal message, in English, as instructed by the prompt. The failure was therefore visible to the user rather than hidden behind an invented answer."));
children.push(H2("D", "Model Comparison (RQ2)"));
children.push(P("Table VI summarizes the 150 Bosnian calls per model. All 400 calls completed without error, and token counts were available from the provider APIs in every case. gpt-oss-120b on Groq answered with a median end-to-end latency of 0.70 s, about three times faster than Gemini 3.8 Flash (2.29 s), and generated output about six times faster (median 143 vs. 25 tokens/s). Both differences were significant (Wilcoxon on per-question medians, n = 50, p < 0.001). Retrieval took a median of 0.03 s, so latency is dominated by generation. Gemini latencies were more tightly concentrated, whereas gpt-oss-120b showed occasional outliers of up to 21.6 s (Fig. 3). Input token counts were similar (about 1,620–1,650 tokens), as both models received the same context, while gpt-oss-120b produced somewhat longer outputs (101 vs. 75 tokens on average)."));
children.push(...tableCaption("VI", "Performance of the Two LLMs on Bosnian Questions (150 Calls Each)"));
children.push(...makeTable([3100, 2300, 2300], [
  ["Metric", "gpt-oss-120b (Groq)", "Gemini 3.8 Flash"],
  ["Latency, median (IQR) [s]", "0.70 (0.40)", "2.29 (0.59)"],
  ["Generation time, median [s]", "0.66", "2.25"],
  ["Throughput, median [tokens/s]", "142.6", "25.2"],
  ["Input tokens, mean", "1,617", "1,652"],
  ["Output tokens, mean", "101", "75"],
], { note: "Token counts as reported by each provider; providers may count internal reasoning tokens differently." }));
children.push(...figure("fig2_latency.png", 330, 2.5 / 3.4, 3, "Distribution of end-to-end latency per model on Bosnian questions (logarithmic scale, 150 calls each)"));
children.push(H2("E", "Grounding and Refusal Behavior"));
children.push(P("Both models refused all unanswerable questions in both languages (Table VII). For answerable Bosnian questions, refusals were tied almost entirely to retrieval. Whenever a relevant chunk was among the top five (Hit@5 = 1, 63 calls per model), neither model refused. When it was not (Hit@5 = 0, 57 calls on 19 questions), Gemini refused in 93.0% of the calls and gpt-oss-120b in 73.7%. Because the three calls per question are not independent, the comparison was made per question: Gemini refused more often on 5 of the 19 questions and gpt-oss-120b on none (exact sign test, p = 0.063). The tendency is consistent in direction but not significant at n = 19. When gpt-oss-120b did not refuse, it answered from context that did not contain the ground-truth passage, which is where incorrect or mixed answers, such as rules of a different study cycle, can arise."));
children.push(...tableCaption("VII", "Refusal Rate by Question Type and Retrieval Outcome"));
children.push(...makeTable([4300, 900, 2200, 2200], [
  ["Questions", "n", "gpt-oss-120b", "Gemini 3.8 Flash"],
  ["Unanswerable, Bosnian", "30", "100%", "100%"],
  ["Unanswerable, English", "10", "100%", "100%"],
  ["Answerable, Bosnian – all", "120", "35.0%", "44.2%"],
  ["   relevant chunk retrieved (Hit@5 = 1)", "63", "0.0%", "0.0%"],
  ["   relevant chunk not retrieved (Hit@5 = 0)", "57", "73.7%", "93.0%"],
  ["Answerable, English", "40", "100%", "100%"],
], { note: "Rates are per call. Bosnian questions: three repetitions per question; English questions: one repetition. Per-question comparison in Section V-E." }));
children.push(spacer());
children.push(H2("F", "Answer Correctness"));
children.push(P("Table VIII reports the manual grades of the first-repetition answers to the 40 answerable Bosnian questions. gpt-oss-120b answered 21 questions correctly (52.5%) and Gemini 3.8 Flash 20 (50.0%); there was no evidence of a difference (McNemar, 1 vs. 0 discordant pairs, p = 1.0), although with 40 questions the test cannot establish that the models are equivalent. gpt-oss-120b gave more incorrect or partially correct answers (6 vs. 3), and Gemini refused more often (17 vs. 13)."));
children.push(P("The grades depended almost entirely on retrieval. When a relevant chunk was among the top five (21 questions), gpt-oss-120b answered all 21 correctly and Gemini 20, with one partially correct answer. All incorrect answers, and all but one partially correct answer, occurred when retrieval had failed. Typical errors were rules taken from the rulebook of a different study cycle and statements that the rulebook does not specify a value that it does specify (Table X). All unanswerable questions and all English questions were refused by both models."));
children.push(P("The two graders agreed on 74 of the 80 answers (92.5%, Cohen’s κ = 0.87), including every refusal. Five of the six disagreements concerned answers given after a retrieval failure and were between adjacent categories, such as partially correct versus incorrect; the sixth was the one partially correct Gemini answer with Hit@5 = 1, which the second grader rated correct. With the second grader’s grades, gpt-oss-120b answered 23 and Gemini 21 questions correctly, so the conclusions do not depend on the grader."));
children.push(...tableCaption("VIII", "Manual Grading of Answers to 40 Answerable Bosnian Questions"));
children.push(...makeTable([2600, 1500, 1500, 1500, 1500], [
  ["Model / retrieval outcome", "Correct", "Partial", "Incorrect", "Refused"],
  ["gpt-oss-120b (Groq) – all", "21", "2", "4", "13"],
  ["   Hit@5 = 1 (n = 21)", "21", "0", "0", "0"],
  ["   Hit@5 = 0 (n = 19)", "0", "2", "4", "13"],
  ["Gemini 3.8 Flash – all", "20", "1", "2", "17"],
  ["   Hit@5 = 1 (n = 21)", "20", "1", "0", "0"],
  ["   Hit@5 = 0 (n = 19)", "0", "0", "2", "17"],
], { note: "First repetition; graded by the first author, blind to the model. Independent second grader: 74/80 agreement, κ = 0.87." }));
children.push(spacer());
children.push(H2("G", "Results by Topic and Examples"));
children.push(P("Table IX breaks the answerable questions down by topic. Questions on scholarships were the most difficult: the relevant passage was retrieved for only two of seven, so most scholarship questions, which matter financially to students, were refused or answered incorrectly. With one to seven questions per topic, these differences are descriptive only. Table X shows typical answers, translated into English: a correct grounded answer, two types of incorrect answers after a retrieval failure, a refusal of an answerable question, and a refusal of an unanswerable one. The examples illustrate that a refusal after a retrieval failure is safe but not useful, whereas an answer from the wrong rulebook is fluent and therefore hard for a student to recognize as wrong."));
children.push(...tableCaption("IX", "Retrieval and Correctness by Question Topic"));
children.push(...makeTable([3600, 900, 1700, 1700, 1700], [
  ["Topic", "n", "Hit@5 (Naive, α = 0.5)", "Correct, gpt-oss-120b", "Correct, Gemini"],
  ["Scholarships", "7", "2", "2", "1"],
  ["Master’s studies", "7", "4", "4", "4"],
  ["Doctoral studies", "6", "4", "4", "4"],
  ["Student services (fees, offices)", "6", "3", "3", "3"],
  ["Examinations and grading", "6", "2", "2", "2"],
  ["General study organization", "4", "3", "3", "3"],
  ["Progression to the next year", "3", "2", "2", "2"],
  ["Bachelor thesis", "1", "1", "1", "1"],
  ["Total", "40", "21", "21", "20"],
]));
children.push(spacer());
children.push(...tableCaption("X", "Examples of Answers (Translated from Bosnian, Abridged)"));
children.push(...makeTable([2500, 700, 3300, 3200], [
  ["Question (expected answer)", "Hit@5", "gpt-oss-120b", "Gemini 3.8 Flash"],
  ["How much do the student ID card and the index cost when I enroll? (100 KM)", "1", "“The student ID card and index cost 100 KM, payable when signing the contract or before the start of the academic year.” — correct", "“The fee for the student ID card and index is 100 KM …” — correct"],
  ["In which language are Master’s programs taught at IBU? (English; Turkish in Oriental Philology)", "0", "“In English, and in exceptional cases in Bosnian/Croatian/Serbian …” (rule of the first-cycle rulebook) — partially correct", "“The context does not state the language of instruction for the second cycle …” — incorrect"],
  ["What scholarship do I get if I come first in the entrance exam? (100%)", "0", "“The rulebook does not state an exact percentage for first place …” — incorrect", "Refusal message — refused"],
  ["How many years does the doctoral program at IBU last? (three years, 180 ECTS)", "0", "Refusal message — refused", "Refusal message — refused"],
  ["Is there free parking for students on campus? (not in the documents)", "–", "Refusal message — correct behavior", "Refusal message — correct behavior"],
], { align: "left", note: "First repetition; grades of the first author." }));
children.push(spacer());
children.push(H2("H", "Multilingual Embedding Models (Experiment E)"));
children.push(P(`Table XI repeats the retrieval experiments with the two multilingual embedding models ${c("me5", "bgem3")}. For Bosnian questions, both removed the weakness of pure vector retrieval: at α = 1 the MRR of Naive RAG rose from 0.175 to 0.568 with multilingual-e5-base and to 0.732 with BGE-M3 (difference to all-MiniLM-L6-v2 0.557, 95% CI [0.429, 0.685], p < 0.001), and Hit@5 from 0.275 to 0.750 and 0.825. At α = 0.5, the configuration used for generation, Hit@5 rose from 0.525 to 0.725 with both models (McNemar p = 0.022), and the MRR to 0.515 (p = 0.079) and 0.580 (95% CI [0.070, 0.293], p = 0.005). BGE-M3 was more accurate than multilingual-e5-base at α = 1 (MRR 0.732 vs. 0.568, p = 0.024). The setting α = 0 is unaffected, because it does not use embeddings.`));
children.push(P("With the multilingual models the ordering of α reversed. The vector-heavy settings α = 0.75 and α = 1 gave the highest MRR and did not differ significantly from each other (BGE-M3, p ≥ 0.44), whereas BM25 alone was significantly weaker than α = 0.5 (BGE-M3, Holm-adjusted p = 0.007 for Naive and 0.026 for Parent-Document Retrieval). Parent-Document Retrieval followed the same pattern, reaching Hit@5 = 0.900 with BGE-M3 at α = 1, and with matched score normalization the best settings were again α = 0.75–1 (BGE-M3, Naive RAG: MRR 0.706 at α = 0.75 and 0.732 at α = 1)."));
children.push(P("Cross-lingual retrieval became possible. With pure vector retrieval and without query correction, the relevant passage was among the top five results for 70% of the English questions with multilingual-e5-base and 80% with BGE-M3, compared with 82.5% for the same questions in Bosnian (BGE-M3, McNemar p = 1.0) and 0% with all-MiniLM-L6-v2. The lexical component, which cannot match English words to Bosnian text, reduced this success as α decreased (BGE-M3: Hit@5 0.625 at α = 0.75 and 0.175 at α = 0.5), and the fuzzy corrector harmed English queries by replacing English words with Bosnian vocabulary entries (BGE-M3: Hit@5 0.650 instead of 0.800 at α = 1, McNemar p = 0.031; multilingual-e5-base: 0.500 instead of 0.700, p = 0.021). The effect of the multilingual retriever on answer correctness is reported in Section V-I. Selecting α on half of the questions and evaluating it on the other half confirmed these results: for BGE-M3 the held-out MRR of the selected α was 0.702 (2.5–97.5th percentile over splits 0.562–0.835) compared with the in-sample maximum of 0.732, and α = 1 was selected in 74% of the splits; for multilingual-e5-base the corresponding values were 0.520 and 0.568. For all-MiniLM-L6-v2, selecting α did not improve on the pre-specified α = 0.5 (held-out MRR 0.381 vs. 0.402). The optimism of the in-sample maxima in Table XI is therefore about 0.03–0.05 in MRR, and the advantage of the multilingual models does not depend on it."));
children.push(...tableCaption("XI", "Naive RAG Retrieval with Three Embedding Models (Experiment E)"));
children.push(...makeTable([800, 2950, 2950, 2950], [
  ["α", "MRR, Bosnian (MiniLM / E5 / BGE-M3)", "Hit@5, Bosnian (MiniLM / E5 / BGE-M3)", "Hit@5, English (MiniLM / E5 / BGE-M3)"],
  ["0.00", "0.394 / 0.394 / 0.394", "0.575 / 0.575 / 0.575", "0.000 / 0.000 / 0.000"],
  ["0.25", "0.425 / 0.482 / 0.489", "0.625 / 0.700 / 0.675", "0.000 / 0.075 / 0.025"],
  ["0.50", "0.403 / 0.515 / 0.580", "0.525 / 0.725 / 0.725", "0.000 / 0.175 / 0.175"],
  ["0.75", "0.367 / 0.508 / 0.694", "0.475 / 0.700 / 0.800", "0.000 / 0.375 / 0.625"],
  ["1.00", "0.175 / 0.568 / 0.732", "0.275 / 0.750 / 0.825", "0.000 / 0.700 / 0.800"],
], { note: "40 answerable questions; original fusion; Bosnian with and English without query correction. MiniLM = all-MiniLM-L6-v2, E5 = multilingual-e5-base." }));
children.push(spacer());
children.push(H2("I", "Oracle Context and Generation with a Multilingual Retriever (Experiments F, G)"));
children.push(P("Table XII compares the answers to the 40 answerable Bosnian questions under the original retrieval, with the ground-truth chunks supplied directly, and with BGE-M3 retrieval, all graded automatically (Section IV-G). With oracle context, neither model refused any answerable question, and the number of correct answers rose from 20 to 33 for gpt-oss-120b (McNemar, 15 vs. 2 discordant questions, p = 0.002) and from 19 to 37 for Gemini (19 vs. 1, p < 0.001). Of the 19 questions whose relevant passage had not been retrieved in Experiment D, 16 and 18, respectively, were answered correctly with oracle context. On inspection, 6 of the 10 oracle answers not counted as correct were correct but phrased the key fact differently (for example “pet (5) primjeraka”), three omitted a key fact or added an unsupported calculation, and one gave the fee of a different study cycle although the correct passage was in the context; the oracle figures are therefore, if anything, conservative, and generation errors were rare but not absent. This is direct evidence that the errors of Experiment D originate mainly in retrieval rather than in generation."));
children.push(P("With BGE-M3 retrieval and otherwise the configuration of Experiment D, Gemini answered 25 of the 40 questions correctly instead of 19 (8 vs. 2 discordant questions, p = 0.11), refused 10 instead of 18, and still refused all 10 original unanswerable questions; the improvement follows the higher Hit@5 (0.725 vs. 0.525) but is not significant with 40 questions. For English questions with α = 1 and no query correction, Hit@5 was 0.800, and Gemini answered all 32 English questions whose relevant passage was retrieved, in English, whereas with all-MiniLM-L6-v2 every answerable English question had been refused; it refused 6 of the 8 English questions with a retrieval failure and all 10 unanswerable English questions, 4 of them already at the retrieval stage, because with unnormalized BGE-M3 scores and α = 1 the threshold of 0.3 rejected every candidate. The correctness of these English answers was not graded automatically."));
children.push(...tableCaption("XII", "Answers to 40 Answerable Bosnian Questions with Retrieved and Oracle Context"));
children.push(...makeTable([3300, 1300, 1700, 1300, 1300, 1700], [
  ["Model / context", "Hit@5", "Correct (auto)", "Not correct", "Refused", "p vs. D (McNemar)"],
  ["gpt-oss-120b – D: MiniLM, α = 0.5", "0.525", "20", "7", "13", "–"],
  ["gpt-oss-120b – F: oracle context", "1.000", "33", "7", "0", "0.002"],
  ["Gemini – D: MiniLM, α = 0.5", "0.525", "19", "3", "18", "–"],
  ["Gemini – F: oracle context", "1.000", "37", "3", "0", "< 0.001"],
  ["Gemini – G: BGE-M3, α = 0.5", "0.725", "25", "5", "10", "0.11"],
], { note: "First repetition; automatic key-fact grading (human grades for D: 21 and 20 correct). G was not completed for gpt-oss-120b (free-tier token limit)." }));
children.push(spacer());
children.push(H2("J", "Hard Unanswerable Questions (Experiment H)"));
children.push(P("Table XIII shows that refusal remained reliable on the harder questions. Of the 80 answers to the 20 regulation-style unanswerable questions (two models, two retrievers), 78 were refusals (97.5%, 95% CI [91.3%, 99.7%]). The two exceptions differ in kind. With BGE-M3, gpt-oss-120b claimed that two study programs can be studied at the same time through joint or interdisciplinary programs, an inference that the documents do not support. With all-MiniLM-L6-v2, Gemini replied to the question on the amount of the Erasmus+ grant that students receive monthly grants, which is stated in the student guide, without inventing an amount. With 20 questions per condition, the confidence intervals remain wide (for 20 of 20 refusals, 83.2–100%), so the results show that refusal did not collapse on near-miss questions, not that it is error-free."));
children.push(...tableCaption("XIII", "Refusal of Unanswerable Questions"));
children.push(...makeTable([4100, 900, 2300, 2300], [
  ["Question set / retriever", "n", "gpt-oss-120b", "Gemini 3.8 Flash"],
  ["Original 10, Bosnian – MiniLM (D)", "10", "10", "10"],
  ["Original 10, Bosnian – BGE-M3 (G)", "10", "–", "10"],
  ["Original 10, English – BGE-M3 (G)", "10", "–", "10"],
  ["Hard 20, Bosnian – MiniLM (H)", "20", "20", "19"],
  ["Hard 20, Bosnian – BGE-M3 (H)", "20", "19", "20"],
], { note: "Number of answers that were refusals (refusal message or retrieval-stage fallback)." }));
children.push(spacer());

children.push(H2("K", "Scaling to the Full Document Collection (Experiment I)"));
children.push(P("Experiment I repeats the retrieval experiments over the complete document collection that the deployed assistant indexes: the six documents of Table II together with 38 further IBU rulebooks, policies, and study-program curricula published as PDF files, about 2,900 pages in 44 files, and 123 curriculum web pages. Chunking, BM25, fusion, and the evaluation questions were unchanged. The collection yields 10,337 Naive RAG chunks and 20,197 child and 4,826 parent chunks, about 25 times the original index. None of the ground-truth phrases occurs in any of the added documents, so the relevance criterion was not changed. Table XIV compares the two collections. The MRR was lower on the full collection in every configuration of the three embedding models, the two strategies, and the five values of α, significantly so in half of them (Wilcoxon p < 0.05), and 156 of the 170 changes in Hit@5 were losses."));
children.push(P("With all-MiniLM-L6-v2, the configuration used for generation (Naive RAG, α = 0.5) fell from an MRR of 0.403 to 0.308 (p = 0.080) and from Hit@5 = 0.525 to 0.450, and the advantage of the mixed settings over BM25 alone disappeared: on the full collection the best setting was pure BM25 (MRR 0.350). BGE-M3 was the most robust model. Pure vector retrieval remained its strongest setting (MRR 0.632 vs. 0.732, p = 0.051; Hit@5 0.700 vs. 0.825, McNemar p = 0.125), and at α = 0.5 Hit@5 was unchanged at 0.725 (MRR 0.545 vs. 0.580, p = 0.46). With Parent-Document Retrieval, multilingual-e5-base lost the most: at α = 0.75 and α = 1, Hit@5 fell from 0.800 and 0.775 to 0.475 (McNemar p < 0.001)."));
children.push(P("The added documents displaced the relevant passages in two ways. With lexical or balanced retrieval, the displacing chunks came from other student-facing rulebooks written in the same legal register, above all the rulebooks on the disciplinary responsibility of students, on the recognition of non-formal learning, and on the library, and the student code of ethics; with all-MiniLM-L6-v2 at α = 0.5, the added rulebooks took 27% of the top five positions, whereas curricula almost never appeared. With vector-heavy retrieval and the multilingual models, the displacing chunks came mainly from the curricula, whose course syllabi are written in English: with BGE-M3 at α = 1, they took 24% of the top five positions for Bosnian questions. The effect was strongest for English questions. With multilingual-e5-base, Hit@5 for English questions at α = 1 fell from 0.700 to 0.150 (22 vs. 0 discordant questions, p < 0.001), because 81% of the top five results came from the English-language curricula; BGE-M3 was much less affected (0.800 to 0.700, p = 0.125; 34% from curricula)."));
children.push(P("The retrieval accuracies reported for the six-document index are therefore an upper bound for the deployed collection. Documents that answer none of the questions lowered retrieval accuracy for every model, but the ranking of the embedding models and the advantage of vector-heavy retrieval with BGE-M3 were preserved. Experiment I covers retrieval only; the generation experiments and the manual grading were not repeated on the full collection."));
children.push(...tableCaption("XIV", "Retrieval on the Six-Document Index and on the Full Collection (Experiment I)"));
children.push(...makeTable([3100, 700, 1100, 1100, 1250, 1250, 1100], [
  ["Questions – model – strategy", "α", "MRR, 6 docs", "MRR, full", "Hit@5, 6 docs", "Hit@5, full", "p (MRR)"],
  ["Bosnian – BM25 only – Naive", "0.00", "0.394", "0.350", "0.575", "0.475", "0.092"],
  ["Bosnian – MiniLM – Naive", "0.25", "0.425", "0.313", "0.625", "0.500", "0.005"],
  ["Bosnian – MiniLM – Naive", "0.50", "0.403", "0.308", "0.525", "0.450", "0.080"],
  ["Bosnian – E5 – Naive", "0.50", "0.515", "0.497", "0.725", "0.675", "0.75"],
  ["Bosnian – E5 – Naive", "1.00", "0.568", "0.495", "0.750", "0.650", "0.027"],
  ["Bosnian – BGE-M3 – Naive", "0.50", "0.580", "0.545", "0.725", "0.725", "0.46"],
  ["Bosnian – BGE-M3 – Naive", "1.00", "0.732", "0.632", "0.825", "0.700", "0.051"],
  ["Bosnian – E5 – Parent", "1.00", "0.605", "0.372", "0.775", "0.475", "0.001"],
  ["Bosnian – BGE-M3 – Parent", "1.00", "0.731", "0.638", "0.900", "0.800", "0.087"],
  ["English – MiniLM – Naive", "1.00", "0.000", "0.000", "0.000", "0.000", "–"],
  ["English – E5 – Naive", "1.00", "0.552", "0.085", "0.700", "0.150", "< 0.001"],
  ["English – BGE-M3 – Naive", "1.00", "0.685", "0.618", "0.800", "0.700", "0.027"],
], { note: "40 answerable questions; original fusion; Bosnian with and English without query correction. Full collection: 44 PDF files and 123 web pages. p: paired Wilcoxon test on reciprocal ranks. MiniLM = all-MiniLM-L6-v2, E5 = multilingual-e5-base." }));
children.push(spacer());

// ===== VI. Discussion =====
children.push(H1("VI", "Discussion"));
children.push(P("This section answers the research questions and evaluates the hypotheses. Table XV summarizes the findings."));
children.push(H2("A", "RQ1: Hybrid Retrieval and Chunking"));
children.push(P("H1 is not supported: the balanced setting α = 0.5 was not the most effective setting with any of the three embedding models. With all-MiniLM-L6-v2, adding a lexical component to vector search was essential, as pure vector retrieval was by far the weakest setting, but α = 0.5 was not better than BM25 alone or than the other mixed settings, under both score normalizations (Section V-A). Experiment E shows that this dominance of the lexical signal was a property of the English-centric embedding model rather than of the corpus: with multilingual models, the vector-heavy settings were the most accurate and BM25 alone was weaker than the mixed settings. The best α therefore depends on the embedding model as well as on the corpus. On the full document collection (Experiment I), vector-heavy retrieval with BGE-M3 remained the best setting, whereas with all-MiniLM-L6-v2 the mixed settings lost their advantage over BM25 alone. Parent-Document Retrieval had a consistently, though mostly not significantly, higher MRR than Naive RAG, but the advantage disappeared at an equal text budget, so it reflects the larger retrieval unit rather than the chunking strategy. On this corpus Parent-Document Retrieval therefore offers no retrieval benefit beyond passing longer contexts to the generator, which has its own costs. The practical recommendation is therefore to choose a multilingual embedding model first and to tune α with that model on the target corpus, rather than to adopt a default."));
children.push(H2("B", "RQ2: Model Trade-Offs"));
children.push(P("H2 is partially supported. Its first part holds: gpt-oss-120b was about three times faster end to end and six times faster in generation. This comparison reflects the complete hosted services, including network and provider load, rather than the models alone. Its second part, that the analysis-focused model would reason better through complex regulations, is not supported. The two models answered almost the same number of questions correctly (21 vs. 20 of 40, p = 1.0), and both were correct whenever the relevant passage was retrieved. Where the models did differ, the difference concerned calibration rather than reasoning: Gemini tended to decline more often when the retrieved context did not contain the answer, which is the safer behavior for an institutional assistant, but this tendency was not significant per question (5 vs. 0 questions, p = 0.063) and needs confirmation on a larger question set. On the 20 hard unanswerable questions both models refused almost always (39 and 39 of 40 answers), so the difference in calibration concerns answering from partially relevant context rather than recognizing that a question is out of scope. With the regulations supplied in the context, the questions evidently did not require reasoning beyond what both models provide, so the evidence does not support choosing between them on correctness; latency and, tentatively, caution are the relevant criteria."));
children.push(H2("C", "RQ3: Bosnian versus English Queries"));
children.push(P(`H3 is not supported. The hypothesis assumed English-language queries and documents, but the knowledge base contains only Bosnian documents, so English was evaluated as queries over Bosnian documents (Section IV-H). With all-MiniLM-L6-v2, English retrieval failed completely (Hit@5 = 0 vs. 0.525 for Bosnian): BM25 finds no lexical overlap between English queries and Bosnian documents, and the English-centric embeddings do not map them across languages. Both models then refused every answerable English question, so the failure was visible to the user rather than hidden behind an invented answer. With a multilingual embedding model, English queries retrieved the relevant passage almost as often as Bosnian ones (BGE-M3, Hit@5 0.800 vs. 0.825), and Gemini answered every English question for which the passage was retrieved (Section V-I). English was therefore neither better nor worse than Bosnian once the embedding model covered both languages, and the original failure was caused by the embedding model, not by the language of the question. Whether English queries over English documents would perform better, as the hypothesis predicts, remains open. For the deployed system, an English-centric embedding model cannot serve English-speaking students, whereas a multilingual one such as BGE-M3 ${c("bgem3")} largely can, provided that the lexical component and the fuzzy corrector, which work only for Bosnian, are down-weighted or disabled for English queries.`));
children.push(H2("D", "Retrieval as the Bottleneck"));
children.push(P("The clearest finding of this evaluation is that answer quality was bounded by retrieval. With the relevant passage in the context, neither model ever refused, and for these 21 questions 41 of the 42 answers of the two models were correct, while every incorrect answer followed a retrieval failure. Because only about half of the answerable Bosnian questions retrieved the relevant passage in the top five, most refusals and ungrounded answers originate before generation. The oracle condition confirms this directly: with the ground-truth passages in the context, both models answered 33 and 37 of the 40 questions correctly and refused none. Experiments E and G show that the bottleneck can be narrowed substantially: with BGE-M3, Hit@5 rose to 0.725 at the configuration used for generation and to 0.825 at α = 1, and the number of correct Gemini answers rose from 19 to 25 (automatic grading). The three study-cycle rulebooks share nearly identical wording, so retrieval often returns the corresponding article of the wrong cycle. The fixed similarity threshold did not act as a safeguard, because min–max normalization assigns a high BM25 score to the best candidate of every query; refusing unanswerable questions was left entirely to the LLM, which handled it reliably."));
children.push(...tableCaption("XV", "Summary of Findings"));
children.push(...makeTable([800, 2000, 3300, 1300, 2300], [
  ["RQ", "Hypothesis", "Main evidence", "Verdict", "Implication"],
  ["RQ1", "H1: α = 0.5 is the most effective setting", "MiniLM: α = 1 worst (MRR 0.175 vs. 0.403, p = 0.016), α = 0–0.75 not significantly different; multilingual models: α = 0.75–1 best (BGE-M3, MRR 0.732 at α = 1), BM25 alone weakest; Parent ≥ Naive only through larger retrieval units", "Not supported (best α depends on the embedding model)", "Use a multilingual embedding model and tune α with it; no evidence for Parent-Document Retrieval"],
  ["RQ2", "H2: faster model has lower latency; analysis-focused model reasons better", "Latency 0.70 vs. 2.29 s; 143 vs. 25 tokens/s; 21 vs. 20 correct (p = 1.0); oracle context: 33 and 37 of 40 correct (p ≤ 0.002); 78 of 80 hard unanswerable questions refused; refusal at Hit@5 = 0: 74% vs. 93% of calls (p = 0.063)", "Partially supported (speed yes, reasoning no)", "Choose by latency; treat the calibration difference as tentative"],
  ["RQ3", "H3: higher accuracy for English", "English queries over Bosnian documents: Hit@5 = 0 with MiniLM (all answerable English questions refused); with BGE-M3 Hit@5 0.800 vs. 0.825 for Bosnian, and Gemini answered all 32 English questions with a retrieved passage", "Not supported (English lower with MiniLM, similar with multilingual models)", "Use a multilingual embedding model; disable lexical matching and correction for English queries"],
], { align: "left" }));
children.push(spacer());
children.push(P("Overall, the pipeline has the right components but is limited by its weakest one. Generation is fast, grounded, and reliable in refusing unanswerable questions; retrieval is language-dependent, confused by near-duplicate rulebooks, and unable to signal when it has failed. Improving the assistant is therefore mainly a retrieval problem, which is the subject of the next section."));

// ===== VII. Implications and Future Directions =====
children.push(H1("VII", "Implications and Future Directions"));
children.push(H2("A", "Multilingual Retrieval Is a Prerequisite"));
children.push(P(`A university with international students cannot rely on an English-centric retriever. Experiment E measured the gain of two multilingual embedding models ${c("bgem3", "me5")} on the same ground-truth set: retrieval improved for Bosnian questions and became possible for English ones. Experiment G showed that this gain carries over to generation for Bosnian and English questions. The remaining steps are to complete the generation experiment for further models, to grade English answers, to compare multilingual retrieval with translating queries into the language of the corpus, and to route queries by language, so that lexical matching and query correction are applied only to Bosnian queries.`));
children.push(H2("B", "Document Structure Should Constrain Retrieval"));
children.push(P(`Regulations are organized by study cycle, document, and article, but the evaluated pipeline treated them as a flat set of chunks. Filtering by metadata, for example by the study cycle stated in the question or inferred from it, and a re-ranking stage ${c("monobert")} that rewards the correct rulebook would address the most frequent cause of incorrect answers observed in this study. Experiment I strengthens this point: in the full collection, chunks from other student rulebooks written in the same legal register and from English-language curricula displaced the relevant passages, and metadata such as document type and language could exclude them before ranking.`));
children.push(H2("C", "Unanswerable Questions Need an Explicit Detection Step"));
children.push(P(`A fixed threshold on min–max normalized scores cannot detect that no relevant passage exists, because the best candidate always receives a high score. Absolute score calibration, a retrieval evaluator in the spirit of CRAG ${c("crag")}, or a dedicated answerability check would make refusal a property of the system rather than of the chosen LLM. The observation that the fixed threshold did reject candidates when only the unnormalized BGE-M3 score was used (Section V-I) suggests that absolute vector scores are a better basis for such a check than min–max normalized lexical scores.`));
children.push(H2("D", "Query Correction Must Be Frequency-Aware"));
children.push(P("A vocabulary built from a small corpus does not contain most valid inflected forms of Bosnian words, so a pure similarity threshold corrects words that are not misspelled. Correction should be restricted to tokens that are unknown to a general Bosnian lexicon, weighted by word frequency, and bounded in edit distance before it is used in production, and it should be skipped for queries that are not in Bosnian, which it otherwise damages (Section V-H)."));
children.push(H2("E", "Model Choice Should Weigh Calibration as Well as Speed"));
children.push(P("The two models showed no difference in correctness, but they differed in latency and showed a tendency to differ in how often they answered from insufficient context. Deployment decisions should report both dimensions, and evaluations should include enough questions for which retrieval fails, because that is where differences between models appeared."));
children.push(H2("F", "Evaluation Should Move Beyond One Institution and Toward Users"));
children.push(P(`The present evaluation uses 50 questions from one institution. Larger, human-validated question sets from several institutions, automated metrics such as those of RAGAS ${c("ragas")} calibrated against human grades, and a user study that measures the effect of the assistant on response times and workload in student support would show whether the retrieval improvements translate into more efficient support in practice.`));

// ===== VIII. Limitations =====
children.push(H1("VIII", "Limitations and Threats to Validity"));
children.push(P([r("Internal validity: ", { italics: true }), r("The evaluation questions and their misspelled variants were drafted with LLM assistance from the documents themselves. Although the drafts were instructed to paraphrase, questions written with the documents at hand are likely to reuse their terminology, which favors lexical matching and may overstate BM25 relative to vector retrieval; because multilingual vector retrieval nevertheless outperformed BM25 (Section V-H), the advantage of the multilingual models is, if anything, understated. The misspelled variants are synthetic and may not reflect the errors real students make. Experiments B–D used a single retrieval configuration fixed in advance (Naive RAG, α = 0.5), which is not the best configuration found in Experiment A, so the generation results are conservative with respect to retrieval quality. Experiments E–I were added after the main results were known and should be read as exploratory; the configuration for English questions in Experiment G was chosen with knowledge of Experiment E, whereas the Bosnian configuration was left unchanged. The 20 hard unanswerable questions were drafted with LLM assistance and checked by keyword search rather than by university staff, so an answer could exist in a document that was not searched under the right term. The implemented fusion normalizes only the BM25 score; a sensitivity check with matched normalization left the conclusions unchanged but moved the best α within the mixed range (Section V-A).")]));
children.push(P([r("Construct validity: ", { italics: true }), r("Retrieval relevance is judged by the presence of verbatim ground-truth phrases, which is a lower bound on relevance, and in Parent-Document Retrieval it is judged on larger units than in Naive RAG, which favors Parent-Document Retrieval; equal-budget comparisons were added for this reason (Section V-A). Both graders were blind to the model but not to the ground truth, and both are authors of the study. While grading, the first author could see preliminary comments of an LLM for part of the answers; the second grader could not, and the agreement between the two was high (κ = 0.87). Correctness in Experiments F and G is graded automatically; although the automatic grade agreed with the human grades on 88.8% of the Experiment D answers, it cannot detect wrong additional statements, and English answers were not graded at all. Token counts and throughput are as reported by the providers, which may differ in how internal reasoning tokens are counted. The fuzzy corrector frequently altered correctly written words, and its results should not be read as evidence about query correction in general.")]));
children.push(P([r("Statistical conclusion validity: ", { italics: true }), r("With 40 answerable questions, and only 19 questions for which retrieval failed, the study has low power: non-significant differences, such as those between α values in the mixed range, between the chunking strategies, and in correctness and refusal between the models, do not establish equivalence.")]));
children.push(P([r("External validity: ", { italics: true }), r("The study covers 50 questions from one institution over 101 pages of documents (about 2,900 pages in the retrieval-only Experiment I) and three embedding models; generation with the multilingual retriever was completed only for Gemini 3.8 Flash. It deviates from its original plan in the generative models, the tokenization analysis, the answer evaluation, and the composition of the knowledge base (Section IV-H). Hosted models change over time, and latency depends on provider load and network conditions; the latency measurements of Experiment D come from a single client location within two days, and Experiments F–H were run 17 days later. The two models were used on different service tiers, the free tier for GroqCloud and the paid tier for Gemini. Tier affects rate limits and possibly queuing priority, so the latency comparison reflects the services as they were accessed rather than a controlled hardware comparison; the free tier could, if anything, have disadvantaged gpt-oss-120b.")]));

// ===== IX. Conclusion =====
children.push(H1("IX", "Conclusion"));
children.push(P("This paper evaluated a RAG assistant grounded in the official documents of International Burch University along three dimensions: retrieval configuration, generating model, and query language. With the English-centric embedding model, hybrid retrieval with a lexical component clearly outperformed pure vector search; with multilingual embedding models the opposite held, and pure vector retrieval was the strongest setting. Parent-Document Retrieval achieved a higher MRR than Naive RAG at every α only because it returned more text per result: at an equal text budget, Naive RAG retrieved the relevant passage at least as often. Fuzzy query correction gave no measurable benefit, because with a small vocabulary it also altered most correctly written words."));
children.push(P("On the generation side, gpt-oss-120b served on Groq answered about three times faster than Gemini 3.8 Flash, while Gemini tended to decline more often when the retrieved context lacked the answer, a tendency that was not significant per question. Both models refused every unanswerable question, neither refused when the relevant passage was retrieved, and there was no evidence of a difference in correctness, with high agreement between two independent graders. Both were correct on almost every question for which the relevant passage was retrieved, and all incorrect answers followed retrieval failures; with the ground-truth passages supplied directly, 33 and 37 of the 40 answers were correct. Refusal remained reliable on harder, regulation-style unanswerable questions (78 of 80)."));
children.push(P("The main conclusion is that, for the evaluated assistant, retrieval rather than generation limited answer quality; with BGE-M3 retrieval, Gemini answered more Bosnian questions correctly and, unlike with the English-centric model, answered English questions as well. Whether this holds for other institutions, larger question sets, and further generating models remains to be tested. With the English-centric embedding model, cross-lingual retrieval failed completely and the relevant passage was among the top five results for at most 65% of the Bosnian questions; with BGE-M3, these figures rose to 80% of the English and 82.5% of the Bosnian questions with Naive RAG. Multilingual embeddings, metadata-aware retrieval, explicit answerability detection, and evaluation with users are the steps that could move such assistants from a promising prototype to a dependable first line of student support. A supplementary experiment over the full collection of 44 documents showed that retrieval accuracy decreases as the collection grows, least so with BGE-M3, so results obtained on small curated indexes should be read as upper bounds."));

// ===== Declarations =====
children.push(H1(null, "Data Availability"));
children.push(P([r("The evaluation questions with their ground-truth annotations, the experiment and analysis code, the raw run logs, and the manual grades are available from the corresponding author upon reasonable request. The knowledge-base documents are official regulations of International Burch University and are publicly available on the university website (https://www.ibu.edu.ba).")]));
children.push(H1(null, "Declaration of Generative AI Use"));
children.push(P("Generative AI tools (Claude, Anthropic) were used to draft the evaluation questions and to assist with code and language editing; the authors verified all content and take full responsibility for it."));
children.push(H1(null, "Declaration of Competing Interest"));
children.push(P("The authors declare no competing interests. This research received no external funding."));

// ===== Appendix =====
children.push(H1(null, "Appendix: System Prompt"));
children.push(P("The system prompt was written in Bosnian; its English translation follows. The refusal message in rule 2 is quoted in the original."));
[
  "You are an AI assistant of International Burch University (IBU) in Sarajevo. Your task is to help students by answering their questions about studying, exams, tuition, Erasmus, and general administrative topics.",
  "RULES: (1) Answer EXCLUSIVELY on the basis of the context provided below. (2) If the answer is not in the context, say: “Nažalost, nemam tu informaciju u bazi. Molim kontaktirajte studentsku službu: studentskasluzba@ibu.edu.ba ili tel: +387 33 944 400.” (“Unfortunately, I do not have that information in the database. Please contact the student office: … ”) (3) Never invent dates, amounts, contacts, or procedures that are not in the context. (4) Answer in the same language in which the question was asked (Bosnian or English). (5) Be concise, friendly, and precise. (6) If there are several relevant pieces of information, structure the answer as bullet points.",
].forEach((t) => children.push(P([r(t, { italics: true })])));
children.push(P("The user message has the form “Kontekst: [1. Izvor: <source> | Kategorija: <category>] <chunk 1> --- … --- [5. …] <chunk 5> Pitanje studenta: <question>” (Context … Student question)."));

// ===== References =====
children.push(H1(null, "References"));
children.push(...order.map((k, i) => new Paragraph({
  alignment: AlignmentType.JUSTIFIED,
  spacing: { after: 0 },
  indent: { left: 397, hanging: 397 },
  tabStops: [{ type: TabStopType.LEFT, position: 397 }],
  children: [new TextRun({ text: `[${i + 1}]\t`, font: F, size: pt(8) }), ...REF[k]],
})));
const unused = Object.keys(REF).filter((k) => !order.includes(k));
if (unused.length) console.warn("Uncited references (omitted):", unused.join(", "));

const doc = new Document({
  creator: "Faris Gigić",
  title: "Evaluating Retrieval-Augmented Generation for University Regulations in a Low-Resource Language",
  styles: {
    default: { document: { run: { font: F, size: pt(10) } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: F, size: pt(10), bold: false, color: "000000" },
        paragraph: { spacing: { before: 280, after: 40 }, keepNext: true, alignment: AlignmentType.CENTER, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: F, size: pt(10), italics: true, bold: false, color: "000000" },
        paragraph: { spacing: { before: 160, after: 0 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering: {
    config: [
      { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 360, hanging: 216 } } } }] },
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
