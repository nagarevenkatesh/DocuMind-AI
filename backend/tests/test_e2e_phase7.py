"""End-to-end integration tests for Phase 7 Conversational Memory & Multi-Turn Document Chat."""

import io
import re
from contextlib import asynccontextmanager
from uuid import uuid4
import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app
from app.vectorstore.manager import vector_store_manager
from app.rag.llm_service import MockLLMService
from app.rag.rag_service import rag_service


@pytest.fixture(autouse=True)
def grounded_test_generation(monkeypatch):
    """Use the first retrieved passage as deterministic, cited test output."""
    def generate(_system, prompt):
        match = re.search(r"\[(S\d+)\] document_id=.*?\n<untrusted_document_text>\n(.*?)\n</untrusted_document_text>", prompt, re.S)
        if not match:
            return "Insufficient evidence."
        sentences = re.split(r"(?<=[.!?])\s+", match.group(2).strip())
        return " ".join(f"{sentence.rstrip('.!?')} [{match.group(1)}]." for sentence in sentences if sentence)

    monkeypatch.setattr(rag_service, "llm_service", MockLLMService(custom_generator=generate))


@asynccontextmanager
async def _test_client():
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client


@pytest.fixture(autouse=True)
def clean_state():
    vector_store_manager.clear()
    yield
    vector_store_manager.clear()


@pytest.mark.asyncio
async def test_phase7_multi_turn_conversational_workflow():
    async with _test_client() as client:
        registration = await client.post("/api/v1/auth/register", json={"email": f"phase7-{uuid4().hex}@example.com", "password": "SecureTestPassword123!"})
        assert registration.status_code == 201
        client.headers["Authorization"] = f"Bearer {registration.json()['data']['access_token']}"
        # 1. Ingest Security and HR Policies
        security_text = (
            "Access control policy POL-SEC-998 requires all engineering staff to utilize hardware "
            "multi-factor authentication (MFA) tokens when accessing production VPC clusters. "
            "Failure to use hardware MFA will result in immediate revocation of production access credentials."
        )
        hr_text = (
            "Under HR policy HR-LEAVE-2026, all full-time employees are entitled to 18 days of paid annual leave "
            "and 10 days of medical leave each calendar year. Unused annual leave up to 5 days may be carried over."
        )

        # Upload Security Policy
        res_sec = await client.post(
            "/api/v1/documents/upload",
            files={"file": ("security_policy.txt", io.BytesIO(security_text.encode("utf-8")), "text/plain")},
        )
        assert res_sec.status_code == 201

        # Upload HR Policy
        res_hr = await client.post(
            "/api/v1/documents/upload",
            files={"file": ("hr_policy.txt", io.BytesIO(hr_text.encode("utf-8")), "text/plain")},
        )
        assert res_hr.status_code == 201

        # 2. Create a conversation session
        conv_res = await client.post(
            "/api/v1/conversations",
            json={"title": "Policy Consultation Chat"},
        )
        assert conv_res.status_code == 201
        conv_id = conv_res.json()["data"]["conversation_id"]

        # 3. Turn 1 — First Question
        turn1_res = await client.post(
            "/api/v1/chat/query",
            json={
                "query": "What are the requirements under access control policy POL-SEC-998?",
                "conversation_id": conv_id,
            },
        )
        assert turn1_res.status_code == 200
        data1 = turn1_res.json()["data"]
        assert data1["conversation_id"] == conv_id
        assert len(data1["sources"]) > 0
        assert data1["is_fallback"] is False

        # 4. Turn 2 — Follow-Up with Pronoun ("it")
        turn2_res = await client.post(
            "/api/v1/chat/query",
            json={
                "query": "What hardware is required for it?",
                "conversation_id": conv_id,
            },
        )
        assert turn2_res.status_code == 200
        data2 = turn2_res.json()["data"]
        assert data2["conversation_id"] == conv_id
        assert data2["resolved_query"] is not None
        assert "mfa" in data2["answer"].lower() or "tokens" in data2["answer"].lower() or "hardware" in data2["answer"].lower()
        assert len(data2["sources"]) > 0

        # 5. Turn 3 — Topic Change to HR Leave
        turn3_res = await client.post(
            "/api/v1/chat/query",
            json={
                "query": "How many days of paid annual leave do employees receive?",
                "conversation_id": conv_id,
            },
        )
        assert turn3_res.status_code == 200
        data3 = turn3_res.json()["data"]
        assert "18" in data3["answer"] or len(data3["sources"]) > 0

        # 6. Turn 4 — Unsupported Question -> Controlled Fallback
        turn4_res = await client.post(
            "/api/v1/chat/query",
            json={
                "query": "What is the CEO's personal home address and phone number?",
                "conversation_id": conv_id,
            },
        )
        assert turn4_res.status_code == 200
        data4 = turn4_res.json()["data"]
        assert "could not find" in data4["answer"].lower() or "couldn't find" in data4["answer"].lower() or "unable" in data4["answer"].lower()

        # 7. Verify Conversation Message History Stored
        conv_check = await client.get(f"/api/v1/conversations/{conv_id}")
        assert conv_check.status_code == 200
        messages = conv_check.json()["data"]["messages"]
        # 4 user turns + 4 assistant responses = 8 messages
        assert len(messages) == 8


@pytest.mark.asyncio
async def test_single_turn_backward_compatibility_without_conversation_id():
    async with _test_client() as client:
        registration = await client.post("/api/v1/auth/register", json={"email": f"phase7-{uuid4().hex}@example.com", "password": "SecureTestPassword123!"})
        assert registration.status_code == 201
        client.headers["Authorization"] = f"Bearer {registration.json()['data']['access_token']}"
        # Ingest document
        doc_text = "DocuMind AI provides hybrid search combining BM25 and FAISS."
        await client.post(
            "/api/v1/documents/upload",
            files={"file": ("tech.txt", io.BytesIO(doc_text.encode("utf-8")), "text/plain")},
        )

        # Query without conversation_id
        res = await client.post(
            "/api/v1/chat/query",
            json={"query": "What does DocuMind AI combine?"},
        )
        assert res.status_code == 200
        data = res.json()["data"]
        assert data["conversation_id"] is None
        assert data["is_fallback"] is False
