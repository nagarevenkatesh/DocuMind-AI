"""LLM service abstractions and OpenAI-compatible client implementation."""

from abc import ABC, abstractmethod
from typing import Any, Callable, Dict, Optional
import asyncio
import httpx

from app.core.config import get_settings
from app.core.exceptions import (
    LLMConfigurationException,
    LLMException,
    LLMProviderUnavailableException,
    LLMRateLimitException,
    LLMTimeoutException,
)
from app.core.logging import get_logger

logger = get_logger("llm_service")

# Known provider default base URLs
PROVIDER_BASE_URLS = {
    "groq": "https://api.groq.com/openai/v1",
    "openai": "https://api.openai.com/v1",
    "ollama": "http://localhost:11434/v1",
}


class BaseLLMService(ABC):
    """Abstract base class for all LLM providers in DocuMind AI."""

    @abstractmethod
    async def generate(self, system_prompt: str, user_prompt: str) -> str:
        """
        Generate a text response given a system prompt and user prompt.

        Args:
            system_prompt: High-priority system instructions.
            user_prompt: User question with embedded document context.

        Returns:
            Clean generated answer text string.
        """
        pass


class OpenAICompatibleLLMService(BaseLLMService):
    """
    Standard OpenAI-compatible Chat Completions client supporting Groq, OpenAI, Ollama,
    vLLM, Together AI, and custom endpoints via HTTP REST.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        provider: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        timeout_seconds: Optional[int] = None,
        max_retries: Optional[int] = None,
    ) -> None:
        settings = get_settings()
        self.provider = (provider or settings.LLM_PROVIDER).lower()
        self.api_key = api_key or settings.LLM_API_KEY
        self.model = model or settings.LLM_MODEL
        self.temperature = temperature if temperature is not None else settings.LLM_TEMPERATURE
        self.max_tokens = max_tokens if max_tokens is not None else settings.LLM_MAX_TOKENS
        self.timeout_seconds = (
            timeout_seconds if timeout_seconds is not None else settings.LLM_TIMEOUT_SECONDS
        )
        self.max_retries = max_retries if max_retries is not None else settings.LLM_MAX_RETRIES
        self.retry_backoff_seconds = settings.LLM_RETRY_BACKOFF_SECONDS

        # Resolve Base URL
        configured_url = base_url or settings.LLM_BASE_URL
        if configured_url:
            self.base_url = configured_url.rstrip("/")
        else:
            self.base_url = PROVIDER_BASE_URLS.get(self.provider, "https://api.openai.com/v1")

        self.endpoint = f"{self.base_url}/chat/completions"

    def _validate_configuration(self) -> None:
        """Validate that credentials and model configurations are properly set."""
        # Ollama does not require an API key; remote commercial providers do
        if self.provider == "none":
            raise LLMConfigurationException("No LLM provider is configured. Set LLM_PROVIDER and its credentials.")
        if self.provider not in {"ollama", "mock"} and not self.api_key:
            raise LLMConfigurationException(
                f"LLM API key is required for provider '{self.provider}'. "
                "Please set LLM_API_KEY in your environment variables or .env file."
            )

        if not self.model:
            raise LLMConfigurationException("LLM model name is not configured.")

    async def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Send chat completion request to the configured OpenAI-compatible endpoint."""
        self._validate_configuration()

        headers: Dict[str, str] = {
            "Content-Type": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }

        logger.info(
            f"Sending LLM request to provider='{self.provider}', model='{self.model}' "
            f"(temp={self.temperature}, max_tokens={self.max_tokens})"
        )

        for attempt in range(self.max_retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                    response = await client.post(self.endpoint, headers=headers, json=payload)
                if response.status_code == 200:
                    try:
                        data = response.json()
                        choices = data.get("choices", [])
                        content = choices[0].get("message", {}).get("content") if choices else None
                    except (ValueError, TypeError, AttributeError, IndexError) as exc:
                        raise LLMException("LLM provider returned an invalid response shape.") from exc
                    if not isinstance(content, str) or not content.strip():
                        raise LLMException("LLM provider returned an empty or invalid response.")
                    logger.info("LLM generation successful (length=%s chars)", len(content))
                    return content.strip()
                if response.status_code == 401:
                    raise LLMConfigurationException("Invalid LLM API key or unauthorized access.")
                if response.status_code == 429:
                    failure = LLMRateLimitException("LLM provider rate limit exceeded.")
                elif response.status_code >= 500:
                    failure = LLMProviderUnavailableException(
                        f"LLM provider returned server error ({response.status_code})."
                    )
                else:
                    raise LLMException(f"LLM request failed with status {response.status_code}.")
                if attempt >= self.max_retries:
                    raise failure
            except httpx.TimeoutException as exc:
                logger.warning("LLM request timed out (attempt %s/%s).", attempt + 1, self.max_retries + 1)
                if attempt >= self.max_retries:
                    raise LLMTimeoutException(f"LLM generation timed out after {self.timeout_seconds} seconds.") from exc
            except httpx.RequestError as exc:
                logger.warning("LLM connection failed (attempt %s/%s).", attempt + 1, self.max_retries + 1)
                if attempt >= self.max_retries:
                    raise LLMProviderUnavailableException("Could not connect to the configured LLM provider.") from exc
            except (LLMRateLimitException, LLMProviderUnavailableException):
                if attempt >= self.max_retries:
                    raise
            if attempt < self.max_retries:
                await asyncio.sleep(min(self.retry_backoff_seconds * (2 ** attempt), 4.0))


class MockLLMService(BaseLLMService):
    """
    Deterministic Mock LLM service for unit tests and local development without API keys.
    """

    def __init__(
        self,
        default_response: Optional[str] = None,
        custom_generator: Optional[Callable[[str, str], str]] = None,
        exception_to_raise: Optional[Exception] = None,
    ) -> None:
        self.default_response = default_response
        self.custom_generator = custom_generator
        self.exception_to_raise = exception_to_raise

    async def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Return deterministic simulated LLM response."""
        if self.exception_to_raise:
            raise self.exception_to_raise

        if self.custom_generator:
            return self.custom_generator(system_prompt, user_prompt)

        if self.default_response:
            return self.default_response

        # Default synthetic answer extraction from context
        if "--- BEGIN DOCUMENT CONTEXT ---" in user_prompt:
            context_part = user_prompt.split("--- BEGIN DOCUMENT CONTEXT ---")[1].split(
                "--- END DOCUMENT CONTEXT ---"
            )[0].strip()
            if context_part:
                # Find first non-empty line that isn't a source header
                content_lines = [
                    line.strip()
                    for line in context_part.split("\n")
                    if line.strip() and not line.strip().startswith("[Source:")
                ]
                if content_lines:
                    return f"Based on the provided documents: {content_lines[0]}"
                return f"Based on the provided documents: {context_part[:150]}"

        return "I could not find sufficient information in the provided documents to answer this question."


def get_llm_service(provider: Optional[str] = None) -> BaseLLMService:
    """
    Factory creating the configured LLM service instance.
    """
    settings = get_settings()
    active_provider = (provider or settings.LLM_PROVIDER).lower()

    if active_provider == "mock":
        if settings.ENVIRONMENT in {"production", "staging"}:
            raise LLMConfigurationException("Mock LLM provider is not allowed in staging or production.")
        return MockLLMService()

    return OpenAICompatibleLLMService(provider=active_provider)
