"""Centralized application configuration using Pydantic BaseSettings."""

import json
import math
import secrets
from functools import lru_cache
from typing import List, Optional, Union
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application runtime settings loaded from environment variables."""

    # Application Identity
    APP_NAME: str = "DocuMind AI"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # Logging
    LOG_LEVEL: str = "INFO"

    # Cross-Origin Resource Sharing (CORS)
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]

    # Document Ingestion & Chunking
    MAX_UPLOAD_SIZE_MB: int = 20
    MAX_CONCURRENT_UPLOADS: int = 2
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 150
    ALLOWED_FILE_EXTENSIONS: Union[List[str], str] = [
        "pdf",
        "docx",
        "txt",
        "md",
        "csv",
        "xlsx", "pptx", "png", "jpg", "jpeg", "tif", "tiff",
    ]
    OCR_ENABLED: bool = False
    OCR_TESSERACT_LANG: str = "eng"
    OCR_TESSERACT_PSM: int = 3
    OCR_TIMEOUT_SECONDS: int = 30

    # Embeddings & Vector Store
    EMBEDDING_MODEL_NAME: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DEVICE: str = "cpu"
    FAISS_INDEX_DIR: str = "./data/faiss"
    DEFAULT_TOP_K: int = 5
    MAX_TOP_K: int = 20

    # Phase 4 — RAG & LLM Generation
    RAG_TOP_K: int = 5
    MAX_CONTEXT_CHARS: int = 12000
    MIN_RETRIEVAL_SCORE: float = 0.0
    LLM_PROVIDER: str = "none"  # "none", "groq", "openai", "ollama", "custom"; mock is test-only
    LLM_MODEL: str = "openai/gpt-oss-120b"
    LLM_API_KEY: Union[str, None] = None
    LLM_BASE_URL: Union[str, None] = None
    LLM_TEMPERATURE: float = 0.0
    LLM_MAX_TOKENS: int = 1024
    LLM_TIMEOUT_SECONDS: int = 30
    LLM_MAX_RETRIES: int = 2
    LLM_RETRY_BACKOFF_SECONDS: float = 0.5
    LLM_MAX_CONTEXT_TOKENS: int = 6000
    LLM_EXTRACTIVE_FALLBACK_ENABLED: bool = True
    MAX_INTELLIGENCE_INPUT_CHARS: int = 250000
    MAX_COMPARISON_DOCUMENTS: int = 5

    # Phase 5 — Hybrid Retrieval & Reranking
    SEMANTIC_CANDIDATE_K: int = 10
    KEYWORD_CANDIDATE_K: int = 10
    FINAL_TOP_K: int = 5
    SEMANTIC_WEIGHT: float = 0.6
    KEYWORD_WEIGHT: float = 0.4
    FUSION_METHOD: str = "weighted"  # "weighted" or "rrf"
    RERANKER_ENABLED: bool = True
    RERANKER_MODEL_NAME: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    RERANKER_DEVICE: str = "cpu"

    # Phase 6 — LangGraph Agentic Workflow
    MAX_GRAPH_RETRIES: int = 2
    CONTEXT_EVALUATION_ENABLED: bool = True
    GROUNDEDNESS_CHECK_ENABLED: bool = True
    MIN_CONTEXT_EVAL_SCORE: float = 0.25

    # Phase 7 — Conversational Memory & Multi-Turn Chat
    MAX_CONVERSATION_MESSAGES: int = 10
    MAX_CONVERSATION_CHARS: int = 8000
    CONVERSATION_MEMORY_ENABLED: bool = True

    # Phase 8 — Summarization & Comparison
    SUMMARY_MAX_CONTEXT_CHARS: int = 12000

    # Phase 9 — Authentication & Security
    JWT_SECRET_KEY: Optional[str] = None
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    PASSWORD_MIN_LENGTH: int = 8
    DEMO_ACCOUNT_ENABLED: bool = False

    # Phase 11 — RAG Evaluation & Benchmarking
    EVALUATION_DATASET_PATH: str = "./evaluation/datasets/rag_eval_dataset.json"
    EVALUATION_REPORTS_DIR: str = "./evaluation/reports"
    EVALUATION_TOP_K: int = 5

    # Phase 12 — Redis Caching & Performance Optimization
    REDIS_ENABLED: bool = False
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_TTL_SECONDS: int = 300
    REDIS_CONNECT_TIMEOUT_SECONDS: float = 2.0

    # Phase 13 — Production Hardening & Observability
    DATABASE_URL: Union[str, None] = None
    DATABASE_POOL_SIZE: int = 5
    DATABASE_MAX_OVERFLOW: int = 5
    DATABASE_POOL_TIMEOUT_SECONDS: int = 10
    DATABASE_CONNECT_TIMEOUT_SECONDS: int = 5
    UPLOAD_STORAGE_DIR: str = "./data/uploads"
    REQUEST_TIMEOUT_SECONDS: int = 60
    RATE_LIMIT_ENABLED: bool = True
    METRICS_ENABLED: bool = False
    METRICS_TOKEN: Optional[str] = None



    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @field_validator("ENVIRONMENT")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        """Validate environment string value."""
        allowed = {"development", "testing", "staging", "production"}
        normalized = v.strip().lower()
        if normalized not in allowed:
            raise ValueError(f"ENVIRONMENT must be one of {allowed}, got '{v}'")
        return normalized

    @field_validator("LOG_LEVEL")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level string."""
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        normalized = v.strip().upper()
        if normalized not in allowed:
            raise ValueError(f"LOG_LEVEL must be one of {allowed}, got '{v}'")
        return normalized

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        """Parse CORS_ORIGINS from JSON string, comma-separated string, or list."""
        if isinstance(v, str):
            v_stripped = v.strip()
            if v_stripped.startswith("[") and v_stripped.endswith("]"):
                try:
                    parsed = json.loads(v_stripped)
                    if isinstance(parsed, list):
                        return [str(origin).strip() for origin in parsed if str(origin).strip()]
                except json.JSONDecodeError:
                    pass
            # Fallback to comma-separated parsing
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        elif isinstance(v, list):
            return [str(origin).strip() for origin in v if str(origin).strip()]
        return []

    @field_validator("ALLOWED_FILE_EXTENSIONS", mode="before")
    @classmethod
    def parse_allowed_extensions(cls, v: Union[str, List[str]]) -> List[str]:
        """Parse and normalize allowed extensions list to lowercase without leading dots."""
        raw_list: List[str] = []
        if isinstance(v, str):
            v_stripped = v.strip()
            if v_stripped.startswith("[") and v_stripped.endswith("]"):
                try:
                    parsed = json.loads(v_stripped)
                    if isinstance(parsed, list):
                        raw_list = [str(ext).strip() for ext in parsed]
                except json.JSONDecodeError:
                    pass
            if not raw_list:
                raw_list = [ext.strip() for ext in v.split(",") if ext.strip()]
        elif isinstance(v, list):
            raw_list = [str(ext).strip() for ext in v]

        return [ext.lstrip(".").lower() for ext in raw_list if ext]

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        """Require strong shared secrets outside local development/testing."""
        secret = (self.JWT_SECRET_KEY or "").strip()
        entropy_per_character = 0.0
        if secret:
            for character in set(secret):
                probability = secret.count(character) / len(secret)
                entropy_per_character -= probability * math.log2(probability)
        insecure_values = {
            "secret", "changeme", "password", "your-secret-key",
            "documind-jwt-secret-key-change-in-production-2026",
        }
        if self.ENVIRONMENT in {"production", "staging"}:
            if (
                len(secret) < 43
                or len(set(secret)) < 12
                or entropy_per_character < 4.5
                or secret.lower() in insecure_values
            ):
                raise ValueError(
                    "JWT_SECRET_KEY must be configured with at least 43 characters and high entropy "
                    "for staging/production. Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\"."
                )
        elif not secret:
            # Local tokens are intentionally ephemeral when no secret is configured.
            self.JWT_SECRET_KEY = secrets.token_urlsafe(48)
        elif len(secret) < 32 or len(set(secret)) < 12 or secret.lower() in insecure_values:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters and have high entropy.")

        if self.DEMO_ACCOUNT_ENABLED and self.ENVIRONMENT != "development":
            raise ValueError("DEMO_ACCOUNT_ENABLED is allowed only when ENVIRONMENT=development.")
        if self.ENVIRONMENT in {"staging", "production"} and self.DEBUG:
            raise ValueError("DEBUG must be false in staging and production.")
        if self.ENVIRONMENT in {"staging", "production"} and any(
            "localhost" in origin or "127.0.0.1" in origin for origin in self.CORS_ORIGINS
        ):
            raise ValueError("Production CORS_ORIGINS must not contain localhost origins.")
        if "*" in self.CORS_ORIGINS:
            raise ValueError("CORS_ORIGINS cannot contain a wildcard when credentials are enabled.")

        if self.MAX_CONCURRENT_UPLOADS < 1:
            raise ValueError("MAX_CONCURRENT_UPLOADS must be at least 1.")
        if self.MAX_UPLOAD_SIZE_MB < 1:
            raise ValueError("MAX_UPLOAD_SIZE_MB must be at least 1.")
        if self.OCR_TIMEOUT_SECONDS < 1 or self.OCR_TESSERACT_PSM not in range(0, 14):
            raise ValueError("OCR timeout must be positive and Tesseract PSM must be between 0 and 13.")
        if self.DATABASE_POOL_SIZE < 1 or self.DATABASE_MAX_OVERFLOW < 0:
            raise ValueError("Database pool size must be positive and maximum overflow cannot be negative.")
        if min(self.DATABASE_POOL_TIMEOUT_SECONDS, self.DATABASE_CONNECT_TIMEOUT_SECONDS) < 1:
            raise ValueError("Database connection and pool timeouts must be positive.")
        if self.METRICS_ENABLED and len((self.METRICS_TOKEN or "").strip()) < 32:
            raise ValueError("METRICS_TOKEN must contain at least 32 characters when METRICS_ENABLED=true.")
        self.LLM_PROVIDER = self.LLM_PROVIDER.strip().lower()
        if self.LLM_API_KEY is not None:
            self.LLM_API_KEY = self.LLM_API_KEY.strip() or None
        if self.LLM_BASE_URL is not None:
            self.LLM_BASE_URL = self.LLM_BASE_URL.strip() or None
        if self.LLM_PROVIDER not in {"none", "mock", "openai", "groq", "ollama", "custom"}:
            raise ValueError("LLM_PROVIDER must be none, openai, groq, ollama, custom, or mock (tests only).")
        if self.LLM_PROVIDER == "custom" and not self.LLM_BASE_URL:
            raise ValueError("LLM_BASE_URL is required when LLM_PROVIDER=custom.")
        if self.ENVIRONMENT in {"production", "staging"} and self.LLM_PROVIDER in {"none", "mock"}:
            raise ValueError("Staging/production requires a real LLM_PROVIDER; mock and none are not allowed.")
        if self.ENVIRONMENT in {"production", "staging"} and self.LLM_PROVIDER not in {"ollama"} and not self.LLM_API_KEY:
            raise ValueError("LLM_API_KEY is required for the configured staging/production LLM provider.")
        if not 0 <= self.LLM_MAX_RETRIES <= 5:
            raise ValueError("LLM_MAX_RETRIES must be between 0 and 5.")
        if self.LLM_MAX_TOKENS < 1:
            raise ValueError("LLM_MAX_TOKENS must be positive.")
        if self.LLM_TIMEOUT_SECONDS < 1 or self.LLM_MAX_CONTEXT_TOKENS < 128:
            raise ValueError("LLM timeout must be positive and context token budget at least 128.")
        if not self.GROUNDEDNESS_CHECK_ENABLED:
            raise ValueError("Citation and groundedness checks are mandatory and cannot be disabled.")
        if self.MAX_INTELLIGENCE_INPUT_CHARS < self.SUMMARY_MAX_CONTEXT_CHARS or self.MAX_COMPARISON_DOCUMENTS < 2:
            raise ValueError("Intelligence input/document limits are too small.")
        return self

    @property
    def max_upload_size_bytes(self) -> int:
        """Maximum upload size in bytes."""
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def is_development(self) -> bool:
        """Check if currently running in development environment."""
        return self.ENVIRONMENT == "development"

    @property
    def is_testing(self) -> bool:
        """Check if currently running in test environment."""
        return self.ENVIRONMENT == "testing"

    @property
    def is_production(self) -> bool:
        """Check if currently running in production environment."""
        return self.ENVIRONMENT == "production"


@lru_cache()
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()


settings: Settings = get_settings()
