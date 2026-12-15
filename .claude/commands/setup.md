Zdravo Claude. Ispred tebe je Python kod za IBU RAG Chatbot. Trebam da izvršiš kompletan refaktoring ovog projekta kako bi on postao validna Master Teza fokusirana na evaluaciju i optimizaciju.

Glavni Cilj: Implementacija hibridne pretrage, poređenje dva LLM modela (Groq vs Gemini) i poređenje dvije RAG strategije (Naive vs Parent-Document).

Zadaci za refaktoring:

WEAVIATE (Embedded):

Zamijeni langchain_chroma sa langchain_weaviate.

Koristi Embedded Weaviate (bez Dockera) sa lokalnom putanjom za perzistenciju podataka ./weaviate_data.

Implementiraj Hybrid Search (Vector + BM25). Dodaj parametar alpha (slider od 0 do 1) u RAGEngine i UI.

DVA MODELA (Groq vs Gemini):

Ažuriraj _get_llm metodu. Ako je odabran Groq, koristi ChatGroq(model="llama-3.1-70b-versatile").

Ako je odabran Gemini, koristi ChatGoogleGenerativeAI(model="gemini-1.5-flash").

Oba modela moraju biti besplatni (Free API Tier).

DVIJE RAG STRATEGIJE:

Naive RAG: Standardna pretraga chunkova.

Parent Document Retrieval: Implementiraj ParentDocumentRetriever koji pretražuje male 'child' chunkove, ali LLM-u šalje 'parent' dokumente radi očuvanja konteksta.

TOKENIZACIJA I ANALIZA (IT Fokus):

Implementiraj modul za brojanje tokena. Koristi tiktoken za Gemini analizu i transformers (Llama tokenizer) za Groq analizu.

Ovo je ključno za analizu efikasnosti kodiranja (IT keywords) u mom istraživanju.

GRADIO UI (app.py) UPDATE:

Dodaj Research Panel sa lijeve strane interfejsa sa sljedećim kontrolama:

LLM Model: [Groq Llama 3.1, Gemini 1.5 Flash]

RAG Strategy: [Naive, Parent Document]

Hybrid Alpha: Slider (0.0 - 1.0)

Prikaži rezultate tokenizacije (Input/Output tokens) i brzinu (Tokens/Sec) ispod svakog odgovora.

DATA COLLECTION (thesis_data.csv):

Svaki upit mora automatski biti snimljen u CSV fajl sa kolonama: Timestamp, Question, Model, RAG_Type, Alpha, Input_Tokens, Output_Tokens, Latency, Similarity_Score.

Pravila:

Koristi Python 3.12 i virtualno okruženje.

Koristi langchain-huggingface za lokalne embeddinge.

Zadrži postojeći InteractionLogger ali ga integriši sa novim CSV sistemom.

Kod mora biti čist, modularan i spreman za naučnu evaluaciju.
Nakon sto sve zavrsis, vrati se i provjeri jos jednom da li to radi.