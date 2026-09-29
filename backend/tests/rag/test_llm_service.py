"""Unit tests for LLM services and OpenAICompatible client error handling."""

import httpx
import pytest

from app.core.exceptions import (
    LLMConfigurationException,
    LLMException,
    LLMProviderUnavailableException,
    LLMRateLimitException,
    LLMTimeoutException,
)
from app.rag.llm_service import (
    MockLLMService,
    OpenAICompatibleLLMService,
    get_llm_service,
)


@pytest.mark.asyncio
async def test_mock_llm_service_default_response():
    mock = MockLLMService(default_response="Mocked answer")
    ans = await mock.generate(system_prompt="sys", user_prompt="usr")
    assert ans == "Mocked answer"


@pytest.mark.asyncio
async def test_mock_llm_service_custom_generator():
    mock = MockLLMService(custom_generator=lambda s, u: f"Echo: {u}")
    ans = await mock.generate(system_prompt="sys", user_prompt="hello")
    assert ans == "Echo: hello"


@pytest.mark.asyncio
async def test_mock_llm_service_exception_raising():
    mock = MockLLMService(exception_to_raise=LLMTimeoutException("Simulated timeout"))
    with pytest.raises(LLMTimeoutException):
        await mock.generate(system_prompt="sys", user_prompt="usr")


@pytest.mark.asyncio
async def test_get_llm_service_factory(monkeypatch):
    svc = get_llm_service("mock")
    assert isinstance(svc, MockLLMService)


@pytest.mark.asyncio
async def test_openai_compatible_missing_api_key():
    service = OpenAICompatibleLLMService(
        provider="groq",
        api_key="",  # Missing
        model="llama-3.1-8b-instant",
    )
    with pytest.raises(LLMConfigurationException) as exc_info:
        await service.generate(system_prompt="sys", user_prompt="usr")
    assert "LLM API key is required" in str(exc_info.value.message)


@pytest.mark.asyncio
async def test_openai_compatible_successful_response(monkeypatch):
    service = OpenAICompatibleLLMService(
        provider="openai",
        api_key="test-key",
        model="gpt-4o-mini",
    )

    async def fake_post(self, url, headers=None, json=None):
        return httpx.Response(
            status_code=200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "The company was founded in 2024.",
                        }
                    }
                ]
            },
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    response = await service.generate(system_prompt="System", user_prompt="When was it founded?")
    assert response == "The company was founded in 2024."


@pytest.mark.asyncio
async def test_openai_compatible_rate_limit(monkeypatch):
    service = OpenAICompatibleLLMService(
        provider="openai",
        api_key="test-key",
        model="gpt-4o-mini",
    )

    async def fake_post(self, url, headers=None, json=None):
        return httpx.Response(
            status_code=429,
            json={"error": {"message": "Rate limit reached"}},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    with pytest.raises(LLMRateLimitException):
        await service.generate(system_prompt="System", user_prompt="Question")


@pytest.mark.asyncio
async def test_openai_compatible_server_error(monkeypatch):
    service = OpenAICompatibleLLMService(
        provider="groq",
        api_key="test-key",
        model="llama-3.1-8b-instant",
    )

    async def fake_post(self, url, headers=None, json=None):
        return httpx.Response(
            status_code=503,
            text="Service Unavailable",
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    with pytest.raises(LLMProviderUnavailableException):
        await service.generate(system_prompt="System", user_prompt="Question")
