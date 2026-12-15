FROM python:3.11-slim AS builder

ENV VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/* \
    && python -m venv "$VIRTUAL_ENV"
WORKDIR /build
COPY requirements.txt constraints-py311-linux.txt ./
RUN pip install --no-cache-dir --upgrade pip==26.3.1 \
    && pip install --no-cache-dir --no-deps --index-url https://download.pytorch.org/whl/cpu 'torch==2.15.0+cpu' \
    && pip install --no-cache-dir -c constraints-py311-linux.txt -r requirements.txt

FROM python:3.11-slim AS runner

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PATH="/opt/venv/bin:$PATH" \
    HF_HOME=/app/data/models \
    DEBIAN_FRONTEND=noninteractive

# Runtime libraries only: curl is used by health checks, libgomp by numerical wheels,
# and Tesseract is needed only when the optional OCR setting is enabled.
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl libgomp1 tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --uid 1000 --create-home --home-dir /home/documind documind \
    && mkdir -p /app/data/faiss /app/data/uploads /app/data/models \
    && chown -R documind:documind /app /home/documind

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY --chown=documind:documind app/ ./app/
COPY --chown=documind:documind alembic.ini ./alembic.ini
COPY --chown=documind:documind alembic/ ./alembic/

USER 1000:1000
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -fsS http://localhost:8000/api/v1/health/live || exit 1

# FAISS and BM25 locks are process-local; keep one API worker until shared coordination exists.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--timeout-graceful-shutdown", "30"]
