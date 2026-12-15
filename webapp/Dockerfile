# Build from the project root:  docker build -f webapp/Dockerfile -t ibu-rag-pilot .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    # hybrid_search() orders tied scores by set iteration order; a fixed seed keeps retrieval reproducible
    PYTHONHASHSEED=0 \
    HF_HOME=/app/.cache/huggingface \
    APP_ENV=production \
    # the web app was built and tested on the paper's pipeline (MiniLM index, no reranker);
    # chatbot/.env is not in the image, and the chatbot's own defaults are now bge-m3 + reranker
    RAG_PROFILE=paper \
    EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2

WORKDIR /app

RUN pip install --no-cache-dir torch==2.11.0 --index-url https://download.pytorch.org/whl/cpu
COPY webapp/requirements.txt webapp/requirements.txt
RUN pip install --no-cache-dir -r webapp/requirements.txt

# Chatbot code and the prebuilt knowledge-base indexes (read-only at runtime).
# Rebuild the indexes with `cd chatbot && python ingest.py` before building the image.
COPY chatbot/rag_engine.py chatbot/query_processor.py chatbot/tokenizer.py \
     chatbot/embeddings.py chatbot/settings.py chatbot/text_utils.py chatbot/
COPY chatbot/chroma_db chatbot/chroma_db
COPY chatbot/parent_docs_store chatbot/parent_docs_store
COPY chatbot/data/eval_questions.json chatbot/data/eval_questions.json
COPY webapp webapp

# Download the embedding model at build time so the container never fetches it at runtime
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"

RUN useradd --create-home --uid 10001 app && chown -R app /app
USER app

EXPOSE 8000
# PORT is set by platforms such as Railway; 8000 otherwise. One worker ≈ 0.9 GB RAM.
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s CMD python -c "import os,urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:%s/healthz' % os.environ.get('PORT', '8000')).status == 200 else 1)"
CMD ["sh", "-c", "alembic -c webapp/alembic.ini upgrade head && uvicorn webapp.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers ${WEB_WORKERS:-1} --proxy-headers --forwarded-allow-ips='*'"]
