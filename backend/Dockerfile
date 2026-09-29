# ==============================================================================
# DocuMind AI — Backend FastAPI Production Dockerfile
# ==============================================================================

FROM python:3.11-slim AS runner

# Set environment variables for Python runtime performance and output flushing
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    DEBIAN_FRONTEND=noninteractive

# Install required system dependencies and curl for container healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Set container working directory
WORKDIR /app

# Copy dependency definition file first to leverage Docker layer caching
COPY requirements.txt .

# Install Python packages
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY app/ ./app/

# Create persistent directories for data, FAISS indices, and metadata storage
RUN mkdir -p /app/data/faiss

# Create a non-privileged user and adjust permissions
RUN useradd -m -u 1000 documind && \
    chown -R documind:documind /app

# Switch to non-root user for security hardening
USER documind

# Expose FastAPI HTTP server port
EXPOSE 8000

# Container liveness health check probe
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -f http://localhost:8000/api/v1/health/live || exit 1

# Production server execution command
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
