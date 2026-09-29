"""Centralized application configuration using Pydantic BaseSettings."""

import json
from functools import lru_cache
from typing import List, Union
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
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 150
    ALLOWED_FILE_EXTENSIONS: Union[List[str], str] = [
        "pdf",
        "docx",
        "txt",
        "md",
        "csv",
    ]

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
    LLM_PROVIDER: str = "mock"  # "mock", "groq", "openai", "ollama", "custom"
    LLM_MODEL: str = "llama-3.1-8b-instant"
    LLM_API_KEY: Union[str, None] = None
    LLM_BASE_URL: Union[str, None] = None
    LLM_TEMPERATURE: float = 0.0
    LLM_MAX_TOKENS: int = 1024
    LLM_TIMEOUT_SECONDS: int = 30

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
    SUMMARY_CHUNK_LIMIT: int = 20
    SUMMARY_MAX_CONTEXT_CHARS: int = 12000
    COMPARISON_MAX_CHUNKS_PER_DOC: int = 10

    # Phase 9 — Authentication & Security
    JWT_SECRET_KEY: str = "documind-jwt-secret-key-change-in-production-2026"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    PASSWORD_MIN_LENGTH: int = 8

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
    REQUEST_TIMEOUT_SECONDS: int = 60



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
        """Enforce strict cryptographic security standards in production environment."""
        if self.ENVIRONMENT == "production":
            insecure_defaults = {
                "documind-jwt-secret-key-change-in-production-2026",
                "documind-production-secret-key-2026-change-me",
                "secret",
                "changeme",
            }
            if not self.JWT_SECRET_KEY or self.JWT_SECRET_KEY in insecure_defaults or len(self.JWT_SECRET_KEY) < 32:
                raise ValueError(
                    "CRITICAL SECURITY CONFIGURATION ERROR: In production environment, "
                    "JWT_SECRET_KEY must be explicitly configured with a high-entropy secret of at least 32 characters."
                )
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
